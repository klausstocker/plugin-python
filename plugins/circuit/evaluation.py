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
SERIES_VALUE_KINDS = {"resistor", "inductor", "capacitor"}
SERIES_KINDS = SERIES_VALUE_KINDS | {"diode"}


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


def unordered_series_graph(graph: nx.Graph, *, combine_values=False) -> nx.Graph:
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
        members = set(devices)
        if combine_values:
            for kind in sorted(SERIES_VALUE_KINDS):
                parts = {device for device in devices if graph.nodes[device]["role"] == kind}
                values = [graph.nodes[device]["value"] for device in parts]
                if len(parts) < 2 or any(value is None for value in values):
                    continue
                if kind == "capacitor":
                    # Scale before taking reciprocals to avoid overflow for tiny values.
                    smallest = min(values)
                    value = smallest / math.fsum(smallest / value for value in values) if smallest else 0
                else:
                    value = math.fsum(values)
                member = ("device", ("series_value", index, kind))
                normalized.remove_nodes_from(parts)
                normalized.add_node(member, role=kind, value=value, series_value=True)
                members.difference_update(parts)
                members.add(member)
        if len(members) == 1:
            # Give a fully reduced branch the same shape as a single two-terminal device.
            member, = members
            for index_end, net in enumerate(boundaries):
                terminal = ("series_terminal", index, index_end)
                normalized.add_node(terminal, role="terminal")
                normalized.add_edge(member, terminal)
                normalized.add_edge(terminal, net)
            continue
        normalized.add_node(branch, role="series")
        normalized.add_edges_from((branch, device) for device in members)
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


def value_matches(value: float | None, target: float | None, rules: Rules) -> bool:
    return value is not None and target is not None and math.isclose(
        value, target, rel_tol=0, abs_tol=max(rules.absolute_tolerance, abs(target) * rules.relative_tolerance),
    )


def equivalent(actual: nx.Graph, expected: nx.Graph, rules: Rules | None = None, *,
               labels=False, series_values_only=False) -> bool:
    def match(a, b):
        if a["role"] != b["role"] or a.get("terminal_id") != b.get("terminal_id"):
            return False
        if labels and a.get("label") != b.get("label"):
            return False
        if rules is None or b["role"] not in VALUE_KINDS:
            return True
        if series_values_only and not (a.get("series_value") or b.get("series_value")):
            return True
        value = a["value"]
        target = b["value"]
        return value_matches(value, target, rules)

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


def fixed_terminal_nets(graph: nx.Graph) -> dict[str, tuple]:
    """Resolve the same teacher-provided terminal IDs in both circuit graphs."""
    result = {}
    for device, attributes in graph.nodes(data=True):
        terminal_id = attributes.get("terminal_id")
        if terminal_id is not None:
            port, = graph[device]
            result[terminal_id] = next(node for node in graph[port] if node[0] == "net")
    return result


def port_net(graph: nx.Graph, port: tuple) -> tuple:
    return next(node for node in graph[port] if node[0] == "net")


def opamp_supply_ports(graph: nx.Graph) -> tuple[tuple, tuple] | None:
    opamps = [device for device, node in graph.nodes(data=True) if node["role"] == "opamp"]
    if len(opamps) != 1:
        return None
    device = opamps[0]
    return (("terminal", (device[1], "v_plus")), ("terminal", (device[1], "v_minus")))


def swap_restores_topology(actual: nx.Graph, expected: nx.Graph, ports: tuple[tuple, tuple]) -> bool:
    a, b = ports
    net_a, net_b = port_net(actual, a), port_net(actual, b)
    if net_a == net_b:
        return False
    corrected = actual.copy()
    corrected.remove_edges_from(((a, net_a), (b, net_b)))
    corrected.add_edges_from(((a, net_b), (b, net_a)))
    try:
        return equivalent(unordered_series_graph(corrected), unordered_series_graph(expected))
    except (MatchBudgetExceeded, RecursionError):
        return False  # A hint must never change scoring or prevent generic feedback.


def opamp_supply_hint(actual: nx.Graph, expected: nx.Graph, *, try_swap: bool) -> str | None:
    ports, reference_ports = opamp_supply_ports(actual), opamp_supply_ports(expected)
    if ports is None or reference_ports is None:
        return None
    nets = tuple(port_net(actual, port) for port in ports)
    references = tuple(port_net(expected, port) for port in reference_ports)
    if nets[0] == nets[1] and references[0] != references[1]:
        return "V+ und V− des OPV liegen am selben Netz."
    missing = [
        name for name, net, reference in zip(("V+", "V−"), nets, references)
        if actual.nodes[net]["role"] != "ground" and actual.degree(net) == 1
        and (expected.degree(reference) > 1 or expected.nodes[reference]["role"] == "ground")
    ]
    if len(missing) == 2:
        return "V+ und V− des OPV sind nicht angeschlossen."
    if missing:
        return f"Der Versorgungsanschluss {missing[0]} des OPV ist nicht angeschlossen."
    if try_swap and swap_restores_topology(actual, expected, ports):
        return "V+ und V− des OPV sind vertauscht."
    return None


def direct_opamp_supply_value(graph: nx.Graph) -> float | None:
    ports = opamp_supply_ports(graph)
    if ports is None:
        return None
    plus, minus = (port_net(graph, port) for port in ports)
    if plus == minus:
        return None
    values = [
        node["value"] for device, node in graph.nodes(data=True)
        if node["role"] == "voltage"
        and port_net(graph, ("terminal", (device[1], "a"))) == plus
        and port_net(graph, ("terminal", (device[1], "b"))) == minus
    ]
    return values[0] if len(values) == 1 else None


def topology_hint(actual: nx.Graph, expected: nx.Graph, *, try_swap: bool) -> str | None:
    """Return one verified observation, not a reconstruction of the answer."""
    supply_hint = opamp_supply_hint(actual, expected, try_swap=try_swap)
    if supply_hint:
        return supply_hint
    actual_nets, expected_nets = fixed_terminal_nets(actual), fixed_terminal_nets(expected)
    shared_ids = actual_nets.keys() & expected_nets.keys()
    for terminal_id in shared_ids:
        submitted, reference = actual_nets[terminal_id], expected_nets[terminal_id]
        if actual.nodes[submitted]["role"] == "ground" and expected.nodes[reference]["role"] != "ground":
            return "Ein vorgegebener Anschluss liegt direkt an Masse."
    for terminal_id in shared_ids:
        submitted, reference = actual_nets[terminal_id], expected_nets[terminal_id]
        if (actual.nodes[submitted]["role"] != "ground" and actual.degree(submitted) == 1
                and (expected.degree(reference) > 1 or expected.nodes[reference]["role"] == "ground")):
            return "Ein vorgegebener Anschluss ist nicht verdrahtet."
    by_net = {}
    for terminal_id in shared_ids:
        submitted, reference = actual_nets[terminal_id], expected_nets[terminal_id]
        if by_net.setdefault(submitted, reference) != reference:
            return "Zwei vorgegebene Anschlüsse sind direkt verbunden, obwohl sie getrennt sein sollen."

    if try_swap:
        diodes = [device for device, node in actual.nodes(data=True) if node["role"] == "diode"]
        if len(diodes) == 1 and swap_restores_topology(actual, expected, tuple(actual[diodes[0]])):
            return "Die Diode ist verpolt."
    return None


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
    rules = settings.rules
    weights = rules.weights

    def points(parts, topology, values, labels):
        return (weights.components * parts + weights.topology * topology
                + weights.values * values + weights.labels * labels)

    try:
        parts_match = inventory(actual) == inventory(expected)
        check_topology = bool(weights.topology or weights.values or weights.labels)
        topology_matches = False
        normalized_actual = normalized_expected = None
        if check_topology and parts_match and not shorted:
            normalized_actual = unordered_series_graph(actual)
            normalized_expected = unordered_series_graph(expected)
            topology_matches = equivalent(normalized_actual, normalized_expected)
        values_match, labels_match = (
            matching_attributes(normalized_actual, normalized_expected, rules)
            if topology_matches else (False, False)
        )
        earned = points(parts_match, topology_matches, values_match, labels_match)

        # A normal match keeps its component/label credit. The replacement path
        # only wins when the measured equivalent values justify more credit.
        if not shorted and earned < points(True, True, True, False):
            reduced_actual = unordered_series_graph(actual, combine_values=True)
            reduced_expected = unordered_series_graph(expected, combine_values=True)
            changed = any(node.get("series_value") for graph in (reduced_actual, reduced_expected)
                          for _, node in graph.nodes(data=True))
            if (changed and inventory(reduced_actual) == inventory(reduced_expected)
                    and equivalent(reduced_actual, reduced_expected, rules, series_values_only=True)):
                reduced_values = bool(weights.values and equivalent(reduced_actual, reduced_expected, rules))
                replacement_earned = points(True, True, reduced_values, False)
                if replacement_earned > earned:
                    parts_match, topology_matches, values_match, labels_match = True, True, reduced_values, False
                    earned = replacement_earned
    except MatchBudgetExceeded:
        score.status = "NichtEntschieden"
        score.feedback = "Die Schaltung konnte innerhalb des Suchlimits nicht bewertet werden."
        return score

    total = weights.components + weights.topology + weights.values + weights.labels
    score.punkteIst = grade * (earned / total)
    score.status = "OK" if earned == total else "TEILWEISE_OK" if earned else "FALSCH"
    feedback = []
    if not parts_match:
        feedback.append("Der Bauteilbestand weicht ab.")
    if check_topology and shorted:
        feedback.append("Mindestens ein Bauteil ist kurzgeschlossen.")
    if check_topology and not topology_matches:
        hint = topology_hint(actual, expected, try_swap=parts_match and not shorted)
        if hint:
            feedback.append(f"Hinweis: {hint}")
        elif parts_match and not shorted:
            feedback.append("Die Verschaltung weicht ab.")
    if weights.values and topology_matches and not values_match:
        supply_value = direct_opamp_supply_value(actual)
        reference_value = direct_opamp_supply_value(expected)
        if (supply_value is not None and reference_value is not None
                and not value_matches(supply_value, reference_value, rules)):
            feedback.append("Hinweis: Die Versorgungsspannung am OPV liegt außerhalb der Toleranz.")
        else:
            feedback.append("Mindestens ein Bauteilwert fehlt oder liegt außerhalb der Toleranz.")
    if weights.labels and topology_matches and not labels_match:
        feedback.append("Mindestens eine Bauteilbezeichnung fehlt oder stimmt nicht mit der Musterlösung überein.")
    score.feedback = " ".join(feedback) or "Die Schaltung erfüllt die gewählten Bewertungskriterien."
    return score
