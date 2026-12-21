import base64
import copy
import html
import json
import logging
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from core.api import create_app
from core.settings import ServiceSettings
from plugins.circuit.diagnostics import log_dataset_transfer, with_request_id
from plugins.circuit.evaluation import evaluate, load_circuit
from plugins.circuit.plugin import PluginCircuit, public_config
from plugins.circuit.variables import add_question_params


def wire(number, a, b):
    return {"id": f"w{number}", "start": {"id": a[0], "port": a[1]}, "end": {"id": b[0], "port": b[1]}}


def circuit():
    return {
        "version": 1,
        "topology": {
            "components": [
                {"id": "source", "kind": "voltage", "value": 5},
                {"id": "reference_resistor", "kind": "resistor", "value": 1000},
                {"id": "ground", "kind": "ground"},
            ],
            "wires": [
                wire(1, ("source", "a"), ("reference_resistor", "a")),
                wire(2, ("source", "b"), ("reference_resistor", "b")),
                wire(3, ("source", "b"), ("ground", "a")),
            ],
        },
    }


def config():
    return {
        "version": 1,
        "public": {"allowed": ["resistor", "voltage", "ground"]},
        "solution": circuit(),
        "rules": {"relative_tolerance": 0.02, "absolute_tolerance": 0.000123456},
    }


def renamed_circuit():
    actual = circuit()
    topology = actual["topology"]
    topology["components"][1] = {"id": "other", "kind": "resistor", "value": 1019}
    topology["junctions"] = ["branch"]
    topology["wires"] = [
        wire(10, ("source", "a"), ("other", "b")),
        wire(11, ("other", "a"), ("branch", None)),
        wire(12, ("ground", "a"), ("branch", None)),
        wire(13, ("source", "b"), ("branch", None)),
    ]
    actual["layout"] = {
        "components": {"other": {"x": 180, "y": 50, "rotation": 90}},
        "junctions": {"branch": {"x": 100, "y": 20}},
        "wires": {"w11": [{"x": 50, "y": 10}]},
    }
    return actual


class EvaluationTest(unittest.TestCase):
    def score(self, answer, teacher=None):
        return evaluate(json.dumps(answer), json.dumps(teacher or config()), 10)

    def test_source_geometry_preserves_polarity_for_both_source_types(self):
        for kind in ("voltage", "current"):
            teacher = config()
            teacher["public"]["allowed"] = [kind, "ground", "resistor"]
            teacher["solution"]["topology"]["components"][0]["kind"] = kind
            for angle in (0, 90, 180, 270):
                for mirrored in (False, True):
                    with self.subTest(kind=kind, angle=angle, mirrored=mirrored):
                        answer = copy.deepcopy(teacher["solution"])
                        answer["layout"] = {"components": {"source": {
                            "x": 30, "y": 40, "rotation": angle, "mirrored": mirrored,
                        }}}
                        saved = load_circuit(json.dumps(answer)).model_dump_json()
                        self.assertEqual(evaluate(saved, json.dumps(teacher), 10).punkteIst, 10)
                        for item in answer["topology"]["wires"]:
                            if item["start"]["id"] == "source":
                                item["start"]["port"] = "b" if item["start"]["port"] == "a" else "a"
                        self.assertEqual(self.score(answer, teacher).punkteIst, 2)

    def test_fixed_and_free_ports_with_optional_labels(self):
        teacher = config()
        teacher["rules"]["weights"] = {"labels": 2, "values": 0}
        ports = [{"id": "p1", "kind": "terminal", "label": "IN", "fixed": True},
                 {"id": "p2", "kind": "terminal", "fixed": True}]
        teacher["public"] = {"allowed": ["terminal", "diode"], "starter": {
            "version": 1, "topology": {"components": ports}}}
        teacher["solution"] = {"version": 1, "topology": {
            "components": ports + [{"id": "d", "kind": "diode", "label": "D1"},
                                   {"id": "probe", "kind": "terminal", "label": "+Ub"}],
            "wires": [wire(1, ("p1", "a"), ("d", "a")), wire(2, ("p2", "a"), ("d", "b")),
                      wire(3, ("probe", "a"), ("p2", "a"))],
        }}
        answer = copy.deepcopy(teacher["solution"])
        parts, wires = answer["topology"]["components"], answer["topology"]["wires"]
        parts[3]["id"] = wires[2]["start"]["id"] = "another"
        answer["layout"] = {"components": {"p1": {"x": 30, "y": 20, "rotation": 270, "mirrored": True}}}
        saved = load_circuit(json.dumps(answer)).model_dump_json()
        self.assertEqual(evaluate(saved, json.dumps(teacher), 10).punkteIst, 10)
        parts[3]["label"] = "OUT"
        self.assertLess(self.score(answer, teacher).punkteIst, 10)
        parts[3]["label"] = "+Ub"
        wires[0]["end"]["port"], wires[1]["end"]["port"] = "b", "a"
        self.assertLess(self.score(answer, teacher).punkteIst, 10)
        parts[0]["fixed"] = False
        self.assertEqual(self.score(answer, teacher).punkteIst, 0)
        parts[0]["fixed"] = True
        wires[0]["start"]["port"] = "b"
        self.assertEqual(self.score(answer, teacher).punkteIst, 0)

    def test_equivalent_layout_ports_and_junctions(self):
        actual = renamed_circuit()
        actual["layout"]["wire_routes"] = {"w10": "normal", "w11": "orthogonal"}
        actual["topology"]["components"].reverse()
        actual["topology"]["wires"].reverse()
        result = self.score(actual)
        self.assertEqual((result.status, result.punkteIst), ("OK", 10))

    def test_wrong_net_and_polarity(self):
        actual = circuit()
        actual["topology"]["wires"].pop()
        self.assertEqual(self.score(actual).punkteIst, 2)
        actual = circuit()
        actual["topology"]["wires"][2]["start"]["port"] = "a"
        self.assertEqual(self.score(actual).punkteIst, 2)

    def test_transistor_and_current_valve_terminals(self):
        types = {"npn": "transistor_npn", "pnp": "transistor_pnp", "valve": "valve",
                 "diode": "diode", "ground": "ground"}
        reference = {"version": 1, "topology": {
            "components": [{"id": key, "kind": kind} for key, kind in types.items()],
            "wires": [
                wire(1, ("npn", "c"), ("ground", "a")),
                wire(2, ("npn", "b"), ("pnp", "b")),
                wire(3, ("npn", "e"), ("valve", "a")),
                wire(4, ("pnp", "c"), ("valve", "b")),
                wire(5, ("pnp", "e"), ("diode", "a")),
                wire(6, ("diode", "b"), ("ground", "a")),
                wire(7, ("valve", "g"), ("npn", "b")),
            ],
        }}
        teacher = config()
        teacher["solution"] = reference
        teacher["public"]["allowed"] = list(types.values())
        actual = copy.deepcopy(reference)
        actual["layout"] = {"components": {"npn": {"x": 40, "y": 80, "rotation": 90, "mirrored": True}}}
        wires = actual["topology"]["wires"]
        self.assertEqual(self.score(actual, teacher).punkteIst, 10)

        for endpoint, port in ((wires[3]["end"], "b"), (wires[6]["start"], "g")):
            with self.subTest(swapped_valve_terminal=port):
                wires[2]["end"]["port"], endpoint["port"] = port, "a"
                self.assertEqual(self.score(actual, teacher).punkteIst, 2)
                wires[2]["end"]["port"], endpoint["port"] = "a", port

        wires[0]["start"]["port"], wires[2]["start"]["port"] = "e", "c"
        self.assertEqual(self.score(actual, teacher).punkteIst, 2)
        wires[0]["start"]["port"] = "a"
        self.assertEqual(self.score(actual, teacher).status, "FALSCH")

    def test_short_and_invalid_reference(self):
        actual = circuit()
        actual["topology"]["wires"].append(wire(4, ("source", "b"), ("source", "a")))
        result = self.score(actual)
        self.assertEqual((result.status, result.punkteIst), ("TEILWEISE_OK", 2))
        self.assertIn("kurzgeschlossen", result.feedback)
        teacher = config()
        teacher["solution"] = actual
        self.assertEqual(self.score(circuit(), teacher).status, "ANGABEFEHLER_EH")

    def test_values_and_weights(self):
        actual = circuit()
        actual["topology"]["components"][1]["value"] = 1021
        self.assertEqual(self.score(actual).punkteIst, 7)
        absolute = config()
        absolute["rules"]["absolute_tolerance"] = 21
        self.assertEqual(self.score(actual, absolute).punkteIst, 10)
        values_disabled = config()
        values_disabled["rules"]["weights"] = {"components": 0, "topology": 1, "values": 0}
        self.assertEqual(self.score(actual, values_disabled).punkteIst, 10)

    def test_labels_and_values_can_be_graded_independently(self):
        teacher = config()
        parts = teacher["solution"]["topology"]["components"]
        for component, label in zip(parts, ["U1", "Rin", "GND1"]):
            component["label"] = label
        teacher["rules"]["weights"] = {"components": 1, "topology": 3, "values": 2, "labels": 4}
        actual = renamed_circuit()
        for component, expected in zip(actual["topology"]["components"], parts):
            component["label"] = expected["label"]
        self.assertEqual(self.score(actual, teacher).punkteIst, 10)
        load = actual["topology"]["components"][1]
        load["label"] = "RIN"
        result = self.score(actual, teacher)
        self.assertEqual(result.punkteIst, 6)
        self.assertIn("Bauteilbezeichnung", result.feedback)
        del load["label"]
        self.assertEqual(self.score(actual, teacher).punkteIst, 6)
        load["label"] = "Rin"
        del load["value"]
        self.assertEqual(self.score(actual, teacher).punkteIst, 8)
        teacher["rules"]["weights"] = {"components": 0, "topology": 0, "values": 0, "labels": 1}
        self.assertEqual(self.score(actual, teacher).punkteIst, 10)
        del parts[1]["label"]
        self.assertEqual(self.score(actual, teacher).status, "ANGABEFEHLER_EH")

    def test_ground_symbols_share_one_net_without_label_grading(self):
        teacher = config()
        parts = teacher["solution"]["topology"]["components"]
        parts[0]["label"], parts[1]["label"] = "U1", "R1"
        teacher["rules"]["weights"] = {"components": 1, "topology": 1, "values": 1, "labels": 1}
        answer = copy.deepcopy(teacher["solution"])
        topology = answer["topology"]
        topology["components"][2]["label"] = "GND"
        topology["components"].append({"id": "ground2", "kind": "ground", "label": "GND"})
        topology["wires"][1] = wire(2, ("reference_resistor", "b"), ("ground2", "a"))
        self.assertEqual(self.score(answer, teacher).punkteIst, 10)
        parts[2]["label"] = "GND1"
        self.assertEqual(self.score(answer, teacher).punkteIst, 10)

        teacher["public"]["starter"] = teacher["solution"]
        topology["components"][3]["label"] = "GND2"
        for labels in (0, 1):
            teacher["rules"]["weights"]["labels"] = labels
            starter = public_config(teacher).starter
            self.assertEqual(starter.topology.components[2].label, "GND")
            result = public_config(teacher, load_circuit(json.dumps(answer))).starter
            self.assertEqual([part.label for part in result.topology.components if part.kind == "ground"],
                             ["GND", "GND"])

    def test_transistor_has_a_label_and_no_numeric_value(self):
        teacher = config()
        teacher["public"]["allowed"] = ["transistor_npn"]
        teacher["solution"] = {"version": 1, "topology": {
            "components": [{"id": "device", "kind": "transistor_npn", "label": "T1"}]}}
        teacher["rules"]["weights"] = {"components": 0, "topology": 0, "values": 0, "labels": 1}
        actual = copy.deepcopy(teacher["solution"])
        self.assertEqual(self.score(actual, teacher).punkteIst, 10)
        part = actual["topology"]["components"][0]
        part["label"] = "T2"
        self.assertEqual(self.score(actual, teacher).punkteIst, 0)
        part.update(label="T1", value=1)
        self.assertEqual(self.score(actual, teacher).punkteIst, 0)

    def test_interchangeable_components_use_one_assignment_for_labels_and_values(self):
        teacher = config()
        teacher["solution"] = {"version": 1, "topology": {"components": [
            {"id": "a", "kind": "resistor", "label": "R1", "value": 100},
            {"id": "b", "kind": "resistor", "label": "R2", "value": 200},
        ]}}
        actual = copy.deepcopy(teacher["solution"])
        a, b = actual["topology"]["components"]
        a["value"], b["value"] = b["value"], a["value"]
        for labels, values in ((4, 6), (7, 3)):
            teacher["rules"]["weights"] = {"components": 0, "topology": 0, "values": values, "labels": labels}
            self.assertEqual(self.score(actual, teacher).punkteIst, max(labels, values))
        a["label"], b["label"] = b["label"], a["label"]
        self.assertEqual(self.score(actual, teacher).punkteIst, 10)

    def test_current_source_value_and_direction(self):
        teacher = config()
        teacher["public"]["allowed"].append("current")
        teacher["solution"]["topology"]["components"][0].update(kind="current", value=0.02)
        actual = copy.deepcopy(teacher["solution"])
        self.assertEqual(self.score(actual, teacher).punkteIst, 10)

        source = actual["topology"]["components"][0]
        source["value"] = 0.03
        self.assertEqual(self.score(actual, teacher).punkteIst, 7)
        source["value"] = 0.02
        for wire_doc in actual["topology"]["wires"]:
            endpoint = wire_doc["start"]
            if endpoint["id"] == "source":
                endpoint["port"] = {"a": "b", "b": "a"}[endpoint["port"]]
        self.assertEqual(self.score(actual, teacher).punkteIst, 2)

    def test_opamp_feedback_and_supply_terminals(self):
        teacher = config()
        teacher["public"]["allowed"] = ["opamp", "voltage", "ground"]
        teacher["solution"] = {"version": 1, "topology": {
            "components": [
                {"id": "amp", "kind": "opamp"},
                {"id": "positive", "kind": "voltage", "value": 12},
                {"id": "negative", "kind": "voltage", "value": 12},
                {"id": "ground", "kind": "ground"},
            ],
            "wires": [
                wire(1, ("amp", "out"), ("amp", "in_minus")),
                wire(2, ("positive", "a"), ("amp", "v_plus")),
                wire(3, ("negative", "b"), ("amp", "v_minus")),
                wire(4, ("positive", "b"), ("ground", "a")),
                wire(5, ("negative", "a"), ("ground", "a")),
            ],
        }}
        actual = copy.deepcopy(teacher["solution"])
        baseline = self.score(actual, teacher)
        self.assertEqual(baseline.punkteIst, 10)
        self.assertNotIn("Hinweis:", baseline.feedback)

        for port in ("v_plus", "v_minus"):
            with self.subTest(port=port):
                disconnected = copy.deepcopy(actual)
                disconnected["topology"]["wires"] = [
                    w for w in disconnected["topology"]["wires"] if w["end"]["port"] != port
                ]
                self.assertIn("ist nicht angeschlossen", self.score(disconnected, teacher).feedback)

        wires = actual["topology"]["wires"]
        wires[0]["end"]["port"] = "in_plus"
        self.assertEqual(self.score(actual, teacher).punkteIst, 2)
        wires[0]["end"]["port"] = "in_minus"
        wires[1]["end"]["port"], wires[2]["end"]["port"] = "v_minus", "v_plus"
        swapped = self.score(actual, teacher)
        self.assertEqual(swapped.punkteIst, 2)
        self.assertIn("V+ und V− des OPV sind vertauscht.", swapped.feedback)
        wires[0]["end"]["port"] = "in_plus"
        self.assertNotIn("sind vertauscht", self.score(actual, teacher).feedback)
        wires[0]["end"]["port"] = "in_minus"
        wires.append(wire(6, ("amp", "v_plus"), ("amp", "v_minus")))
        score = self.score(actual, teacher)
        self.assertIn("kurzgeschlossen", score.feedback)
        self.assertIn("V+ und V− des OPV liegen am selben Netz.", score.feedback)


    def test_single_opamp_supply_value_and_grounded_negative_rail(self):
        teacher = config()
        teacher["solution"] = {"version": 1, "topology": {
            "components": [
                {"id": "amp", "kind": "opamp"},
                {"id": "supply", "kind": "voltage", "value": 12},
                {"id": "gnd", "kind": "ground"},
            ],
            "wires": [
                wire(1, ("supply", "a"), ("amp", "v_plus")),
                wire(2, ("supply", "b"), ("amp", "v_minus")),
                wire(3, ("amp", "v_minus"), ("gnd", "a")),
                wire(4, ("amp", "out"), ("amp", "in_minus")),
            ],
        }}
        teacher["public"]["allowed"] = ["opamp", "voltage", "ground"]
        answer = copy.deepcopy(teacher["solution"])
        answer["topology"]["components"][1]["value"] = 12.1
        score = self.score(answer, teacher)
        self.assertEqual(score.punkteIst, 10)
        self.assertNotIn("Hinweis:", score.feedback)
        answer["topology"]["components"][1]["value"] = 9
        score = self.score(answer, teacher)
        self.assertEqual(score.punkteIst, 7)
        self.assertIn("Die Versorgungsspannung am OPV liegt außerhalb der Toleranz.", score.feedback)

    def test_input_output_identity_and_presence(self):
        terminals = [{"id": name, "kind": "input_output"} for name in ("left", "right")]
        teacher = config()
        teacher["public"] = {"allowed": ["input_output", "resistor", "ground"], "starter": {
            "version": 1, "topology": {"components": terminals},
        }}
        teacher["solution"] = {"version": 1, "topology": {
            "components": terminals + [
                {"id": "load", "kind": "resistor", "value": 1000},
                {"id": "ground", "kind": "ground"},
            ],
            "wires": [
                wire(1, ("left", "a"), ("load", "a")),
                wire(2, ("right", "a"), ("ground", "a")),
                wire(3, ("load", "b"), ("ground", "a")),
            ],
        }}
        actual = copy.deepcopy(teacher["solution"])
        self.assertEqual(self.score(actual, teacher).punkteIst, 10)

        wires = actual["topology"]["wires"]
        wires[0]["start"]["id"], wires[1]["start"]["id"] = "right", "left"
        self.assertEqual(self.score(actual, teacher).punkteIst, 2)

        actual["topology"]["components"].pop(0)
        wires.pop(1)
        self.assertEqual(self.score(actual, teacher).status, "FALSCH")
        teacher["public"]["starter"]["topology"]["components"] = []
        self.assertEqual(self.score(teacher["solution"], teacher).status, "ANGABEFEHLER_EH")

    def test_potentiometer_and_zener_terminals(self):
        teacher = config()
        teacher["public"]["allowed"] = ["potentiometer", "zener", "voltage", "ground"]
        teacher["solution"] = {"version": 1, "topology": {
            "components": [
                {"id": "pot", "kind": "potentiometer", "value": 1000},
                {"id": "zener", "kind": "zener", "value": 5.1},
                {"id": "source", "kind": "voltage", "value": 9},
                {"id": "ground", "kind": "ground"},
            ],
            "wires": [
                wire(1, ("source", "a"), ("pot", "a")),
                wire(2, ("pot", "b"), ("ground", "a")),
                wire(3, ("pot", "w"), ("zener", "b")),
                wire(4, ("zener", "a"), ("ground", "a")),
                wire(5, ("source", "b"), ("ground", "a")),
            ],
        }}
        actual = copy.deepcopy(teacher["solution"])
        wires = actual["topology"]["wires"]
        wires[0]["end"]["port"], wires[1]["start"]["port"] = "b", "a"
        self.assertEqual(self.score(actual, teacher).punkteIst, 10)

        wires[1]["start"]["port"], wires[2]["start"]["port"] = "w", "a"
        self.assertEqual(self.score(actual, teacher).punkteIst, 2)

        actual = copy.deepcopy(teacher["solution"])
        wires = actual["topology"]["wires"]
        wires[2]["end"]["port"], wires[3]["start"]["port"] = "a", "b"
        self.assertEqual(self.score(actual, teacher).punkteIst, 2)

        rheostat = teacher["solution"]
        rheostat["topology"]["wires"].append(wire(6, ("pot", "w"), ("pot", "a")))
        self.assertEqual(self.score(rheostat, teacher).punkteIst, 10)

    def test_values_can_match_a_different_isomorphism(self):
        reference = circuit()
        reference["topology"]["components"].append({"id": "parallel", "kind": "resistor", "value": 2200})
        reference["topology"]["wires"] += [
            wire(4, ("parallel", "a"), ("source", "a")),
            wire(5, ("parallel", "b"), ("source", "b")),
        ]
        actual = copy.deepcopy(reference)
        actual["topology"]["components"][1]["value"] = 2200
        actual["topology"]["components"][3]["value"] = 1000
        teacher = config()
        teacher["solution"] = reference
        self.assertEqual(self.score(actual, teacher).punkteIst, 10)

    def test_invalid_data(self):
        mutations = (
            lambda c: c.update(version=2),
            lambda c: c["topology"]["wires"][0]["end"].update(id="absent"),
            lambda c: c["topology"]["wires"][2]["end"].update(port="b"),
            lambda c: c["topology"]["wires"].append(wire(4, ("reference_resistor", "a"), ("source", "a"))),
            lambda c: c["topology"]["components"][1].update(id="source"),
            lambda c: c["topology"]["components"][1].update(value=float("nan")),
            lambda c: c["topology"]["components"][1].update(kind="inductor"),
            lambda c: c.update(layout={"wires": {"unknown": []}}),
            lambda c: c.update(layout={"wire_routes": {"unknown": "orthogonal"}}),
            lambda c: c.update(layout={"wire_routes": {"w1": "unknown"}}),
        )
        for mutate in mutations:
            with self.subTest(mutation=mutate):
                actual = circuit()
                mutate(actual)
                result = self.score(actual)
                self.assertEqual((result.status, result.punkteIst), ("FALSCH", 0))
        self.assertEqual(evaluate("{", json.dumps(config()), 10).status, "FALSCH")
        self.assertEqual(evaluate(json.dumps(circuit()), "{}", 10).status, "ANGABEFEHLER_EH")

    def test_bounded_search(self):
        with patch("plugins.circuit.evaluation.MATCH_BUDGET", 0):
            self.assertEqual(self.score(circuit()).status, "NichtEntschieden")


class ApiTest(unittest.TestCase):
    def setUp(self):
        resources = Path(__file__).resolve().parents[2] / "plugins/circuit/resources"
        env = patch.dict("os.environ", {"RESOURCE_DIR": str(resources), "PLUGIN_REGISTER_ON_READY": "false"})
        env.start()
        self.addCleanup(env.stop)
        settings = ServiceSettings.from_env("CircuitPlugin", PluginCircuit.VERSION, "/plugincircuit", "test", "MIT")
        self.app = create_app(settings=settings, plugins=[PluginCircuit], logger=logging.getLogger(__name__),
                              add_question_params=add_question_params, log_dataset_transfer=log_dataset_transfer)
        self.app.middleware("http")(with_request_id)
        self.client = TestClient(self.app)
        self.addCleanup(self.client.close)
        self.request = {"typ": "Circuit", "name": "Plugin1", "config": json.dumps(config())}

    def assert_public(self, dto):
        fields = {"allowed", "starter", "version", "edit_labels", "edit_values"}
        self.assertEqual(set(json.loads(base64.b64decode(dto["jsonData"]))), fields)
        if "config" in dto["params"]:
            self.assertEqual(set(json.loads(dto["params"]["config"])), fields)

    @staticmethod
    def variable_request(unit="Ohm", resistance=1000):
        def variable(value, symbol):
            data = {"d": value, "originalEinheitString": symbol}
            return {"calcErgebnisDto": {"json": json.dumps(data)}, "ze": "Ohm,10"}

        teacher = config()
        teacher["public"]["starter"] = circuit()
        teacher["public"]["starter"]["topology"]["components"][0]["value"] = "{supply}"
        teacher["solution"]["topology"]["components"][1]["value"] = "{=target}"
        dataset = {"vars": {"supply": variable(5, "V")}}
        combined = {"vars": {**dataset["vars"], "target": variable(resistance, unit)}}
        return dict(typ="Circuit", name="Plugin1", config=json.dumps(teacher),
                    q={"vars": dataset, "mvars": combined}, varsQuestion=combined,
                    antwort=json.dumps(circuit()), grade=10)

    def test_debug_compares_actual_requests_without_values_or_synthetic_loads(self):
        req = self.variable_request(resistance=987654)
        req["q"].update(id=123, dsNr=0, cvars={"vars": {}}, maxima="private formula")
        req["q"]["mvars"]["vars"]["gain"] = {"calcErgebnisDto": {"json": '{"d":4}'}}
        teacher = dict(req, configurationID="private-id")
        self.client.post("/open/configurationinfo", json=teacher)
        with self.assertLogs("plugin-circuit.variables", level="DEBUG") as logs:
            self.client.post("/open/setconfigurationdata", json=dict(teacher, questionDto=req["q"]))
            dto = self.client.post("/open/loadplugindto", json=req).json()
            score = self.client.post("/open/score", json=dict(req, pluginDto=dto, varsQuestion=req["q"]["vars"]))
        self.assertEqual(score.json()["status"], "ANGABEFEHLER_EH")
        fields = ("questionId=123 dsNr=0 vars=[supply:V] cvars=[] varsMaxima=missing "
                  "mvars=[supply:V, target:Ohm, gain:unitless]")
        messages = [record.getMessage() for record in logs.records]
        self.assertEqual(len(messages), 3)
        for message in messages:
            self.assertRegex(message, r" requestId=[a-f0-9]{12} ")
        self.assertEqual(len({message.split()[1] for message in messages}), 3)
        for secret in ("987654", "private formula", "private-id", "reference_resistor"):
            self.assertNotIn(secret, str(messages))
        self.assertEqual([m.split()[0] + " " + m.split(" ", 2)[2] for m in messages], [
            "/open/setconfigurationdata " + fields,
            "/open/loadplugindto " + fields,
            "/open/score questionId=123 dsNr=- varsQuestion=[supply:V]",
        ])

    def test_diagnostics_handle_absent_fields_and_hide_free_text(self):
        req = self.variable_request()
        req["q"] = {"vars": {"vars": {
            "bad\nname": {"calcErgebnisDto": {"string": "42 secret"}},
            "unknown": {"calcErgebnisDto": {"type": "ERROR", "string": "private"}},
        }}}
        with self.assertLogs("plugin-circuit.variables", level="DEBUG") as logs:
            self.client.post("/open/reloadplugindto", json=req, headers={"X-Request-ID": "test-id"})
            self.client.post("/open/score", json=dict(req, varsQuestion=None, pluginDto={"tagName": "private"}),
                             headers={"X-Request-ID": "private invalid id"})
        messages = [record.getMessage() for record in logs.records]
        self.assertEqual(len(messages), 2)
        self.assertIn("requestId=test-id", messages[0])
        self.assertIn("vars=[<redacted>:other, unknown:unavailable]", messages[0])
        self.assertRegex(messages[1], r"requestId=[a-f0-9]{12} questionId=- dsNr=- varsQuestion=missing")
        self.assertNotIn("private", str(messages))
        with self.assertNoLogs("plugin-circuit.variables", level="INFO"), \
                patch("plugins.circuit.diagnostics.diagnostic_unit") as unit:
            self.client.post("/open/loadplugindto", json=req)
            unit.assert_not_called()

    def test_references_resolve_for_each_request_and_stay_out_of_public_data(self):
        for r, points in ((1000, 10), (2000, 7), (1000, 10)):
            req = self.variable_request(resistance=r)
            for path in ("/open/loadplugindto", "/open/reloadplugindto", "/plugincircuit/api/open/reloadplugindto"):
                dto = self.client.post(path, json=req).json()
                data = base64.b64decode(dto["jsonData"])
                self.assertEqual(json.loads(data)["starter"]["topology"]["components"][0]["value"], 5)
                self.assertNotIn(b"supply", data)
                self.assertNotIn(b"target", data)
                self.assertNotIn("circuitUnits", dto["params"])
            self.assertNotIn("target}", self.client.post("/open/gethtml", json=req).text)
            self.assertEqual(self.client.post("/open/score", json=req).json()["punkteIst"], points)
        req["varsQuestion"] = None
        self.assertEqual(self.client.post("/open/score", json=req).json()["status"], "ANGABEFEHLER_EH")

    def test_missing_unit_is_a_question_error_even_with_target_unit(self):
        for unit, code in ((None, "missing_unit"), ("", "missing_unit"), ("V", "wrong_unit")):
            req = self.variable_request(unit)
            dto = self.client.post("/open/loadplugindto", json=req).json()
            self.assertEqual(json.loads(base64.b64decode(dto["jsonData"]))["value_error"], code)
            self.assertIn(code, self.client.post("/open/gethtml", json=dict(req, pluginDto=dto)).text)
            score = self.client.post("/open/score", json=req).json()
            self.assertEqual(score["status"], "ANGABEFEHLER_EH")
            self.assertIn("Einheit", score["feedback"])
            self.assertNotIn("target", score["feedback"])
            teacher = dict(req, configurationID="units")
            self.client.post("/open/configurationinfo", json=teacher)
            result = self.client.post("/open/setconfigurationdata", json=dict(
                teacher, configuration=req["config"], questionDto=req["q"])).json()
            units = json.loads(result["params"]["circuitUnits"])
            self.assertEqual(units["{=target}"], code if unit != "V" else "V")
            self.assertEqual(units["{supply}"], "V")

    def test_dimensionless_gain_is_valid_until_used_directly_as_a_component_value(self):
        req = self.variable_request()
        gain = {"calcErgebnisDto": {"json": '{"d":4}'}}
        req["q"]["vars"]["vars"]["gain"] = gain
        req["varsQuestion"]["vars"]["gain"] = gain
        dto = self.client.post("/open/loadplugindto", json=req).json()
        self.assertNotIn("value_error", json.loads(base64.b64decode(dto["jsonData"])))
        self.assertEqual(self.client.post("/open/score", json=req).json()["punkteIst"], 10)
        req["config"] = req["config"].replace("{=target}", "{gain}")
        score = self.client.post("/open/score", json=req).json()
        self.assertEqual(score["status"], "ANGABEFEHLER_EH")
        self.assertIn("Einheit", score["feedback"])

    def test_teacher_keeps_references_without_variable_table_or_maxima_results(self):
        req = self.variable_request()
        req["q"]["mvars"] = None
        req["q"]["vars"]["vars"]["empty"] = {"calcErgebnisDto": None}
        teacher = dict(req, configurationID="no-maxima")
        self.client.post("/open/configurationinfo", json=teacher)
        result = self.client.post("/open/setconfigurationdata", json=dict(
            teacher, configuration=req["config"], questionDto=req["q"])).json()
        self.assertEqual(result["config"], req["config"])
        self.assertEqual(json.loads(result["params"]["circuitUnits"]), {"{supply}": "V"})
        for key in ("datasetVariables", "maximaVariables", "dsNr"):
            self.assertNotIn(key, result["params"])
        dto = self.client.post("/open/loadplugindto", json=req).json()
        self.assertEqual(json.loads(base64.b64decode(dto["jsonData"]))["value_error"], "missing_variable")
        req["varsQuestion"] = req["q"]["vars"]
        self.assertEqual(self.client.post("/open/score", json=req).json()["status"], "ANGABEFEHLER_EH")

    def test_prefixed_starter_and_maxima_units_are_converted_once(self):
        req = self.variable_request("kOhm", 1)
        supply = req["q"]["vars"]["vars"]["supply"]["calcErgebnisDto"]
        supply["json"] = json.dumps({"d": 5000, "originalEinheitString": "'mV'"})
        target = req["varsQuestion"]["vars"]["target"]["calcErgebnisDto"]
        for data in ({"d": 1, "originalEinheitString": "kOhm"},
                     {"d": 1000, "originalEinheitString": "kOhm", "grundEinheitString": "Ohm"},
                     {"d": 1000, "originalEinheitString": "kOhm"}):
            target.update(json=json.dumps(data), string="1 'kOhm'")
            dto = self.client.post("/open/loadplugindto", json=req).json()
            starter = json.loads(base64.b64decode(dto["jsonData"]))["starter"]
            self.assertEqual(starter["topology"]["components"][0]["value"], 5)
            self.assertEqual(self.client.post("/open/score", json=req).json()["punkteIst"], 10)
        supply["json"] = '{"d": 5}'
        dto = self.client.post("/open/loadplugindto", json=req).json()
        self.assertEqual(json.loads(base64.b64decode(dto["jsonData"]))["value_error"], "missing_unit")
        self.assertEqual(self.client.post("/open/score", json=req).json()["status"], "ANGABEFEHLER_EH")

    def test_student_fields_follow_weights_in_dto_preview_and_result(self):
        teacher = config()
        teacher["public"]["starter"] = circuit()
        part = teacher["public"]["starter"]["topology"]["components"][1]
        part.update(label="R_hidden", value=87654)
        for labels, values in ((0, 0), (0, 1), (1, 0), (1, 1)):
            with self.subTest(labels=labels, values=values):
                teacher["rules"]["weights"] = {"labels": labels, "values": values}
                req = dict(self.request, config=json.dumps(teacher), antwort=json.dumps(teacher["public"]["starter"]))
                dto = self.client.post("/open/loadplugindto", json=req).json()
                public = json.loads(base64.b64decode(dto["jsonData"]))
                self.assertIs(public["edit_labels"], bool(labels))
                self.assertIs(public["edit_values"], bool(values))
                preview = self.client.post("/open/gethtml", json=dict(req, pluginDto=dto)).text
                result = self.client.post("/open/renderpluginresult", json=req).json()["source"]
                reload = self.client.post("/open/reloadplugindto", json=req).json()
                for content in [json.dumps(public), reload["params"]["config"], preview, result]:
                    self.assertEqual("R_hidden" in content, bool(labels))
                    self.assertEqual("87654" in content, bool(values))

    def test_fixed_port_name_is_public_even_when_free_labels_are_hidden(self):
        teacher = config()
        ports = [{"id": "p", "kind": "terminal", "label": "INPUT_A", "fixed": True},
                 {"id": "q", "kind": "terminal", "label": "HIDDEN_B"}]
        starter = {"version": 1, "topology": {"components": ports}}
        teacher["public"] = {"allowed": ["terminal"], "starter": starter}
        teacher["solution"] = starter
        teacher["rules"]["weights"] = {"labels": 0}
        req = dict(self.request, config=json.dumps(teacher))
        dto = self.client.post("/open/loadplugindto", json=req).json()
        public = json.loads(base64.b64decode(dto["jsonData"]))
        fixed, free = public["starter"]["topology"]["components"]
        self.assertEqual(fixed["label"], "INPUT_A")
        self.assertIsNone(free["label"])
        ports[0]["label"] = "CHANGED"
        result = self.client.post("/open/renderpluginresult", json=dict(req, antwort=json.dumps(starter))).json()
        self.assertIn("INPUT_A", result["source"])
        self.assertNotIn("CHANGED", result["source"])
        self.assertNotIn("HIDDEN_B", result["source"])

    def test_result_preserves_generic_numbers_only_from_the_answer(self):
        teacher = config()
        teacher["public"]["starter"] = circuit()
        teacher["public"]["starter"]["topology"]["components"][1]["label"] = "R42"
        answer = circuit()
        answer["topology"]["components"][1]["label"] = "R8"
        req = dict(self.request, config=json.dumps(teacher), antwort=json.dumps(answer))
        dto = self.client.post("/open/loadplugindto", json=req).json()
        self.assertNotIn(b"R42", base64.b64decode(dto["jsonData"]))
        result = self.client.post("/open/renderpluginresult", json=req).json()["source"]
        self.assertIn("R8", result)
        self.assertNotIn("R42", result)

    def test_public_dtos_and_preview(self):
        request = dict(self.request, q={"id": 42}, nr=3)
        for path in ("/open/loadplugindto", "/open/reloadplugindto", "/plugincircuit/api/open/reloadplugindto"):
            with self.subTest(path=path):
                dto = self.client.post(path, json=request).json()
                self.assertEqual(dto["tagName"], "42_Plugin1_3")
                self.assertEqual(dto["params"]["serviceBase"], "/plugincircuit")
                self.assert_public(dto)
        forged = dict(self.request, pluginDto={"jsonData": base64.b64encode(self.request["config"].encode()).decode()})
        preview = html.unescape(self.client.post("/open/gethtml", json=forged).text)
        self.assertIn("initPluginCircuit", preview)
        self.assertIn("false", preview)
        self.assertNotIn("reference_resistor", preview)
        self.assertNotIn("0.000123456", preview)
        self.assertNotIn("solution", preview)

    def test_maxima_flags_in_registration_and_teacher_dialog(self):
        for prefix in ("/open", "/plugincircuit/api/open"):
            single = self.client.post(prefix + "/generalinfo", json="Circuit").json()
            listed = self.client.get(prefix + "/generalinfolist").json()["pluginInfos"][0]
            for meta in (single, listed):
                self.assertIs(meta["math"], False)
                for flag in ("useVars", "useCVars", "useVarsMaxima", "useMVars"):
                    self.assertIs(meta[flag], True, (prefix, flag))

        for cid in ("", "maxima-dialog"):
            request = dict(self.request, configurationID=cid)
            info = self.client.post("/open/configurationinfo", json=request).json()
            for flag in ("useQuestion", "useVars", "useCVars", "useMaximaVars", "useMVars"):
                self.assertIs(info[flag], True, (cid, flag))
            self.assertFalse(info["calcMaxima"])
            self.assertFalse(info["addDataSet"])
            if cid:
                state = self.app.state.plugin_configurations.get_configuration_state(cid)
                self.assertEqual(state.pluginConfigurationInfoDto.model_dump(mode="json"), info)

    def test_configuration_state_and_stateless_score(self):
        teacher = dict(self.request, configurationID="teacher-dialog")
        info = self.client.post("/open/configurationinfo", json=teacher).json()
        self.assertEqual(info["javaScriptMethode"], "configPluginCircuit")
        result = self.client.post("/open/setconfigurationdata", json=dict(teacher, configuration=teacher["config"])).json()
        self.assertEqual(result["typ"], "Circuit")
        self.assertEqual(result["name"], "Plugin1")
        self.assertEqual(result["config"], teacher["config"])
        self.assert_public(result["pluginDto"])
        self.assertEqual(self.client.post("/open/getconfiguration", json=teacher).text, teacher["config"])
        self.assert_public(self.client.post("/open/reloadplugindto", json=teacher).json())
        self.assert_public(self.client.post("/plugincircuit/api/open/reloadplugindto",
                                          json={"typ": "Circuit", "configurationID": teacher["configurationID"]}).json())

        evaluation = dict(self.request, antwort=json.dumps(renamed_circuit()), grade=7)
        self.assertEqual(self.client.post("/open/score", json=evaluation).json()["punkteIst"], 7)
        other = config()
        other["solution"]["topology"]["components"][1]["value"] = 9999
        self.assertAlmostEqual(self.client.post("/open/score", json=dict(evaluation, config=json.dumps(other))).json()["punkteIst"], 4.9)
        self.assertEqual(self.client.post("/open/score", json=evaluation).json()["punkteIst"], 7)

        # A browser DTO and a configuration ID cannot supply grading configuration.
        evaluation = dict(evaluation, config="", configurationID="teacher-dialog",
                          pluginDto={"jsonData": teacher["config"], "params": {"config": teacher["config"]}})
        score = self.client.post("/open/score", json=evaluation).json()
        self.assertEqual(score["status"], "ANGABEFEHLER_EH")
        for path in ("score", "configurationinfo", "setconfigurationdata", "getconfiguration"):
            self.assertEqual(self.client.post(f"/plugincircuit/api/open/{path}", json=teacher).status_code, 404)

    def test_render_uses_validated_saved_answer(self):
        answer = renamed_circuit()
        answer["layout"]["wire_routes"] = {"w10": "normal", "w11": "orthogonal"}
        req = dict(self.request, antwort=json.dumps(answer))
        preview = html.unescape(self.client.post("/open/renderpluginresult", json=req).json()["source"])
        self.assertIn("1019", preview)
        self.assertIn(json.dumps(answer["layout"]["wire_routes"]), preview.replace(r'\"', '"'))
        self.assertNotIn("reference_resistor", preview)

    def test_static_assets_and_metadata(self):
        self.assertEqual(self.client.get("/open/pluginlist").json(), ["Circuit"])
        meta = self.client.post("/open/generalinfo", json="Circuit").json()
        self.assertEqual(meta["initPluginJS"], "initPluginCircuit")
        scripts = {lib["name"]: lib["js_code"] for lib in meta["javascriptLibrariesLocal"]}
        self.assertEqual(set(scripts), set(PluginCircuit.JSLIBS))
        for name, code in scripts.items():
            self.assertTrue(code and "@ERROR:" not in code, name)
        self.assertNotIn("/images/plugins/Circuit/", scripts["plugins/Circuit/CircuitScript.js"])
        for asset in ("vendor/joint-4.3.5.min.js", "circuit-logo.png", "CircuitScript.js",
                      "CircuitConfigScript.js", "shared/plugintools.js", "shared/editor-theme.js"):
            self.assertEqual(self.client.get(f"/plugincircuit/static/{asset}").status_code, 200, asset)
        image = self.client.post("/open/image", json=self.request).json()
        self.assertTrue(base64.b64decode(image["base64Image"]).startswith(b"\x89PNG"))
        image_url = self.client.post("/open/imageurl", json=self.request).json()
        self.assertEqual(image_url["imageInfoDto"], image["imageInfoDto"])
        self.assertEqual(image_url["imageInfoDto"]["pluginTyp"], "Circuit")
        self.assertTrue(image_url["imageUrl"].startswith("http://testserver/plugincircuit/static/editor-preview.png?v="))
        static = self.client.get(image_url["imageUrl"])
        self.assertEqual(static.status_code, 200)
        self.assertEqual(static.headers["content-type"], "image/png")
        self.assertEqual(static.content, base64.b64decode(image["base64Image"]))
        for endpoint in ("/open/loadplugindto", "/open/reloadplugindto", "/plugincircuit/api/open/reloadplugindto"):
            self.assertEqual(self.client.post(endpoint, json=self.request).json()["imageUrl"], image_url["imageUrl"])
        self.assertEqual(self.client.get("/plugincircuit/dev/config").status_code, 404)

    def test_help_lists_server_dependencies_and_serves_logos_locally(self):
        help_page = self.client.get("/plugincircuit/help")
        self.assertEqual(help_page.status_code, 200)
        self.assertNotIn("tzdata", help_page.text.lower())
        requirements = Path(__file__).resolve().parents[2] / "plugins/circuit/requirements.txt"
        for line in requirements.read_text(encoding="utf-8").splitlines():
            if 'sys_platform == "win32"' in line:
                continue
            pin = line.partition(";")[0].strip()
            if "==" in pin:
                self.assertIn(pin.replace("==", " ").lower(), help_page.text.lower())
        for asset, mime in [("circuit-logo.png", "image/png"), ("logos/jointjs.svg", "image/svg+xml")]:
            url = f"/plugincircuit/static/{asset}"
            self.assertIn(f'src="{url}"', help_page.text)
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["content-type"], mime)
