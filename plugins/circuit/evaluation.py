"""Compare electrical circuits with a colored graph of devices, terminals and nets."""

import json
import math
from collections import Counter

import networkx as nx
from networkx.algorithms.isomorphism import GraphMatcher
from networkx.utils import UnionFind
from pydantic import ValidationError

from core.dto import PluginScoreInfoDto, VarHashDto
from plugins.circuit.models import POLARIZED, PORTS, VALUE_KINDS, Circuit, Rules, TeacherConfig
from plugins.circuit.variables import ValueReferenceError, resolve_values


MAX_DOCUMENT_LENGTH = 200_000
MATCH_BUDGET = 25_000
SERIES_KINDS = {"resistor", "inductor", "capacitor", "diode"}


def load_circuit(raw: str) -> Circuit:
    if len(raw) > MAX_DOCUMENT_LENGTH:
        raise ValueError("Circuit document too large")
    data = json.loads(raw)
    if not isinstance(data, dict) or data.get("version") != 1 or "topology" not in data:
        raise ValueError("Missing versioned circuit topology")
    return Circuit.model_validate(data)


def electrical_graph(circuit: Circuit) -> tuple[nx.Graph, bool]:
    """Collapse all connected terminals, including the global ground, into nets."""
    ground = ("ground",)
    nets = UnionFind([ground])
    for wire in circuit.topology.wires:
        nets.union(wire.start.key(), wire.end.key())
    for component in circuit.topology.components:
        if component.kind == "ground":
            nets.union(ground, (component.id, "a"))

    graph = nx.Graph()
    # Ground symbols represent the same net regardless of their number or label.
    graph.add_node(("net", nets[ground]), role="ground")
    shorted = False
    for component in circuit.topology.components:
        if component.kind == "ground":
            continue
        device = ("device", component.id)
        graph.add_node(device, role=component.kind, value=component.value, label=component.label)
        if component.is_fixed_terminal:
            graph.nodes[device]["terminal_id"] = component.id
        device_nets = set()
        ports = PORTS[component.kind]
        for port in ports:
            endpoint = (component.id, port)
            net = ("net", nets[endpoint])
            terminal = ("terminal", endpoint)
            if net not in graph:
                graph.add_node(net, role="net")
            distinct = component.kind in POLARIZED or (component.kind == "potentiometer" and port == "w")
            graph.add_node(terminal, role=f"terminal:{port}" if distinct else "terminal")
            graph.add_edge(device, terminal)
            graph.add_edge(terminal, net)
            device_nets.add(net)
        if component.kind == "opamp":
            # The output can share a net with an input for direct feedback.
            shorted |= nets[(component.id, "v_plus")] == nets[(component.id, "v_minus")]
        else:
            # A potentiometer can be wired as a rheostat by joining the wiper to an end.
            minimum_nets = 2 if component.kind == "potentiometer" else len(ports)
            shorted |= len(device_nets) < minimum_nets
    return graph, shorted


def unordered_series_graph(graph: nx.Graph) -> nx.Graph:
    """Compare unbranched series paths without losing diode orientation."""
    terminal_devices = {
        terminal: device
        for device, attributes in graph.nodes(data=True)
        if device[0] == "device" and attributes["role"] in SERIES_KINDS
        for terminal in graph[device]
    }
    groups = nx.Graph()
    internal_nets = set()
    for net, attributes in graph.nodes(data=True):
        # Ground and nets with a third terminal (including a probe) are boundaries.
        if attributes["role"] != "net" or graph.degree(net) != 2:
            continue
        a, b = graph[net]
        left, right = terminal_devices.get(a), terminal_devices.get(b)
        if left is not None and right is not None and left != right:
            groups.add_edge(left, right)
            internal_nets.add(net)

    normalized = graph.copy()
    for index, devices in enumerate(nx.connected_components(groups)):
        terminals = {terminal for device in devices for terminal in graph[device]}
        nets = {
            net for terminal in terminals for net in graph[terminal]
            if net[0] == "net"
        }
        boundaries = nets - internal_nets
        if len(boundaries) != 2:
            # Closed loops and paths with both ends on one net stay strict.
            continue
        branch = ("series", index)
        normalized.remove_nodes_from(terminals | (nets & internal_nets))
        normalized.add_node(branch, role="series")
        normalized.add_edges_from((branch, device) for device in devices)
        diodes = {device for device in devices if graph.nodes[device]["role"] == "diode"}
        if not diodes:
            normalized.add_edges_from((branch, net) for net in boundaries)
            continue

        # Walking from either end tells us which end faces each diode's anode.
        # Identical end roles let the graph matcher swap ends only if the rest
        # of the circuit permits it, and keep each diode attached to its end.
        start, end = boundaries
        sides = (("series_end", index, 0), ("series_end", index, 1))
        for side, net in zip(sides, (start, end)):
            normalized.add_node(side, role="series_end")
            normalized.add_edge(branch, side)
            normalized.add_edge(side, net)

        net, previous = start, None
        while net != end:
            entry = next(port for port in graph[net]
                         if port in terminals and terminal_devices[port] != previous)
            device = terminal_devices[entry]
            if device in diodes:
                # The Circuit model uses port 'a' for anode and 'b' for cathode.
                normalized.add_edge(device, sides[0] if entry[1][1] == "a" else sides[1])
            exit_port = next(port for port in graph[device] if port != entry)
            net = next(neighbor for neighbor in graph[exit_port] if neighbor[0] == "net")
            previous = device

    return normalized


class MatchBudgetExceeded(Exception):
    pass


class CircuitMatcher(GraphMatcher):
    """Bound search on large symmetric graphs."""

    def __init__(self, actual, expected, node_match):
        super().__init__(actual, expected, node_match=node_match)
        self.remaining = MATCH_BUDGET

    def syntactic_feasibility(self, actual, expected):
        self.remaining -= 1
        if self.remaining < 0:
            raise MatchBudgetExceeded
        return super().syntactic_feasibility(actual, expected)


def equivalent(actual: nx.Graph, expected: nx.Graph, rules: Rules | None = None, *, labels=False) -> bool:
    def match(a, b):
        if a["role"] != b["role"] or a.get("terminal_id") != b.get("terminal_id"):
            return False
        if labels and a.get("label") != b.get("label"):
            return False
        if rules is None or b["role"] not in VALUE_KINDS:
            return True
        value = a["value"]
        target = b["value"]
        return value is not None and target is not None and math.isclose(
            value, target, rel_tol=0, abs_tol=max(rules.absolute_tolerance, abs(target) * rules.relative_tolerance),
        )

    return CircuitMatcher(actual, expected, match).is_isomorphic()


def matching_attributes(actual: nx.Graph, expected: nx.Graph, rules: Rules) -> tuple[bool, bool]:
    """Choose the highest-scoring consistent assignment of interchangeable devices."""
    weights = rules.weights
    if weights.values and weights.labels:
        if equivalent(actual, expected, rules, labels=True):
            return True, True
        if weights.labels > weights.values:
            if equivalent(actual, expected, labels=True):
                return False, True
            return equivalent(actual, expected, rules), False
    if weights.values and equivalent(actual, expected, rules):
        return True, False
    return False, bool(weights.labels and equivalent(actual, expected, labels=True))


def inventory(graph: nx.Graph):
    return Counter(node["role"] for key, node in graph.nodes(data=True) if key[0] == "device")


def evaluate(answer: str, config: str, grade: float, variables: VarHashDto | None = None) -> PluginScoreInfoDto:
    grade = grade if math.isfinite(grade) and grade >= 0 else 0
    score = PluginScoreInfoDto(punkteSoll=grade)
    try:
        if len(config) > MAX_DOCUMENT_LENGTH:
            raise ValueError("Configuration document too large")
        raw = json.loads(config)
        if not isinstance(raw, dict):
            raise ValueError("Invalid configuration")
        # LeTTo sends one combined hash for the current attempt at scoring time.
        resolve_values(raw, variables, variables)
        settings = TeacherConfig.model_validate(raw)
        expected, expected_short = electrical_graph(settings.solution)
        if expected_short:
            raise ValueError("Reference is shorted")
    except ValueReferenceError as error:
        score.status = "ANGABEFEHLER_EH"
        score.feedback = {
            "missing_unit": "Bei einem Bauteilwert fehlt die Einheit. Bitte die Definition in LeTTo prüfen.",
            "wrong_unit": "Die Einheit einer LeTTo-Variable passt nicht zum Bauteil.",
            "missing_variable": "Eine LeTTo-Variable für einen Bauteilwert fehlt.",
            "invalid_value": "Ein Bauteilwert aus LeTTo ist ungültig.",
        }[str(error)]
        return score
    except (ValidationError, ValueError, RecursionError):
        score.status = "ANGABEFEHLER_EH"
        score.feedback = "Die Bewertungskonfiguration der Frage ist ungültig."
        return score

    try:
        actual_circuit = load_circuit(answer)
        if actual_circuit.fixed_terminals() != settings.public.starter.fixed_terminals():
            raise ValueError("Fixed terminals must match the starter circuit")
        if any(c.kind not in settings.public.allowed for c in actual_circuit.topology.components):
            raise ValueError("Component outside the palette")
    except (ValueError, RecursionError):
        score.feedback = "Die abgegebene Schaltung ist ungültig."
        return score

    actual, shorted = electrical_graph(actual_circuit)
    weights = settings.rules.weights
    try:
        parts_match = inventory(actual) == inventory(expected)
        check_topology = bool(weights.topology or weights.values or weights.labels)
        topology_matches = False
        if check_topology and parts_match and not shorted:
            actual = unordered_series_graph(actual)
            expected = unordered_series_graph(expected)
            topology_matches = equivalent(actual, expected)
        values_match, labels_match = (matching_attributes(actual, expected, settings.rules)
                                      if topology_matches else (False, False))
    except MatchBudgetExceeded:
        score.status = "NichtEntschieden"
        score.feedback = "Die Schaltung konnte innerhalb des Suchlimits nicht bewertet werden."
        return score

    earned = (weights.components * parts_match + weights.topology * topology_matches
              + weights.values * values_match + weights.labels * labels_match)
    total = weights.components + weights.topology + weights.values + weights.labels
    score.punkteIst = grade * (earned / total)
    score.status = "OK" if earned == total else "TEILWEISE_OK" if earned else "FALSCH"
    feedback = []
    if not parts_match:
        feedback.append("Der Bauteilbestand weicht ab.")
    if check_topology and shorted:
        feedback.append("Mindestens ein Bauteil ist kurzgeschlossen.")
    elif check_topology and parts_match and not topology_matches:
        feedback.append("Die Verschaltung weicht ab.")
    if weights.values and topology_matches and not values_match:
        feedback.append("Mindestens ein Bauteilwert fehlt oder liegt außerhalb der Toleranz.")
    if weights.labels and topology_matches and not labels_match:
        feedback.append("Mindestens eine Bauteilbezeichnung fehlt oder stimmt nicht mit der Musterlösung überein.")
    score.feedback = " ".join(feedback) or "Die Schaltung erfüllt die gewählten Bewertungskriterien."
    return score
