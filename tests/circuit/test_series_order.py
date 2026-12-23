import json
import unittest
from itertools import permutations

from plugins.circuit.evaluation import evaluate


PORTS = [
    {"id": "A", "kind": "terminal", "fixed": True},
    {"id": "B", "kind": "terminal", "fixed": True},
]
PARTS = {
    "R": {"id": "R", "kind": "resistor", "value": 1000, "label": "R1"},
    "L": {"id": "L", "kind": "inductor", "value": 0.01, "label": "L1"},
    "C": {"id": "C", "kind": "capacitor", "value": 0.000001, "label": "C1"},
    "S": {"id": "S", "kind": "resistor", "value": 2000, "label": "R2"},
    "M": {"id": "M", "kind": "inductor", "value": 0.02, "label": "L2"},
    "K": {"id": "K", "kind": "capacitor", "value": 0.000002, "label": "C2"},
    "D": {"id": "D", "kind": "diode", "label": "D1"},
    "E": {"id": "E", "kind": "diode", "label": "D2"},
}


def chain(order, *, probe=None, reversed_diodes="", return_to_a=False):
    components = PORTS + [dict(PARTS[part]) for part in order]
    wires = []

    def connect(start, end):
        wires.append({"id": f"w{len(wires)}",
                      "start": {"id": start[0], "port": start[1]},
                      "end": {"id": end[0], "port": end[1]}})

    previous = ("A", "a")
    for index, part in enumerate(order):
        a, b = ("b", "a") if part in reversed_diodes else ("a", "b")
        connect(previous, (part, a))
        if probe is not None and index == 1:
            components.append({"id": "tap", "kind": probe,
                               "label": "Vout" if probe != "ground" else "GND"})
            connect(previous, ("tap", "a"))
        previous = (part, b)
    connect(previous, ("A" if return_to_a else "B", "a"))
    return {"version": 1, "topology": {"components": components, "wires": wires}}


class SeriesOrderTest(unittest.TestCase):
    def score(self, reference, submission, *, labels=2, values=3):
        config = {
            "version": 1,
            "public": {"starter": {"topology": {"components": PORTS}}},
            "solution": reference,
            "rules": {"weights": {"labels": labels, "values": values}},
        }
        return evaluate(json.dumps(submission), json.dumps(config), 12)

    def test_all_permutations_between_fixed_terminals(self):
        for order in permutations("RLC"):
            with self.subTest(order=order):
                self.assertEqual(self.score(chain("RLC"), chain(order)).punkteIst, 12)

    def test_values_and_labels_remain_checked(self):
        answer = chain("LRS")
        self.assertEqual(self.score(chain("RSL"), answer).punkteIst, 12)
        # Keeping values and labels paired per device matters, even with repeated kinds.
        r, s = answer["topology"]["components"][-2:]
        r["value"], s["value"] = s["value"], r["value"]
        self.assertEqual(self.score(chain("RSL"), answer).punkteIst, 10)
        r["value"] = 3000
        self.assertEqual(self.score(chain("RSL"), answer).punkteIst, 9)

    def test_probe_and_ground_bound_series_groups(self):
        for probe in ("terminal", "ground"):
            with self.subTest(probe=probe):
                expected = chain("RLC", probe=probe)
                self.assertEqual(self.score(expected, chain("RCL", probe=probe)).punkteIst, 12)
                self.assertEqual(self.score(expected, chain("LRC", probe=probe)).punkteIst, 2)

    def test_diode_can_move_but_not_flip_between_fixed_terminals(self):
        expected = chain("RD")
        self.assertEqual(self.score(expected, chain("RD")).punkteIst, 12)
        self.assertEqual(self.score(expected, chain("DR")).punkteIst, 12)
        self.assertEqual(self.score(expected, chain("DR", reversed_diodes="D")).punkteIst, 2)
        self.assertEqual(self.score(expected, chain("RD", reversed_diodes="D")).punkteIst, 2)

    def test_opposing_diodes_keep_their_own_orientations(self):
        expected = chain("DRE", reversed_diodes="E")
        for order in permutations("DRE"):
            with self.subTest(order=order):
                self.assertEqual(self.score(expected, chain(order, reversed_diodes="E")).punkteIst, 12)
        self.assertEqual(self.score(expected, chain("EDR")).punkteIst, 2)
        # Reversing both preserves the orientation counts, but swaps the two labels.
        self.assertEqual(self.score(expected, chain("EDR", reversed_diodes="D")).punkteIst, 10)

    def test_diode_cannot_move_across_probe(self):
        expected = chain("DRL", probe="terminal")
        self.assertEqual(self.score(expected, chain("DLR", probe="terminal")).punkteIst, 12)
        self.assertEqual(self.score(expected, chain("RDL", probe="terminal")).punkteIst, 2)

    def test_part_count_and_distinct_boundary_nodes_are_preserved(self):
        expected = chain("RLC")
        self.assertEqual(self.score(expected, chain("RC")).punkteIst, 0)
        self.assertEqual(self.score(expected, chain("RLC", return_to_a=True)).punkteIst, 2)

    def test_equivalent_resistors_inductors_and_capacitors_in_both_directions(self):
        for order, replacement_value in (("RS", 3000), ("LM", 0.03), ("CK", 2e-6 / 3)):
            with self.subTest(order=order):
                pair = chain(order)
                single = chain(order[0])
                single["topology"]["components"][-1]["value"] = replacement_value
                self.assertEqual(self.score(pair, single, labels=0).status, "OK")
                self.assertEqual(self.score(single, pair, labels=0).status, "OK")
                single["topology"]["components"][-1]["value"] *= 1.2
                self.assertEqual(self.score(pair, single, labels=0).status, "FALSCH")

    def test_equivalent_value_is_checked_even_if_value_weight_is_zero(self):
        pair = chain("RS")
        single = chain("R")
        self.assertEqual(self.score(pair, single, labels=0, values=0).status, "FALSCH")
        single["topology"]["components"][-1]["value"] = 3000
        self.assertEqual(self.score(pair, single, labels=0, values=0).status, "OK")

    def test_replacement_retains_diode_orientation_and_other_kinds(self):
        expected = chain("RCDS")
        answer = chain("DCR")
        answer["topology"]["components"][-1]["value"] = 3000
        self.assertEqual(self.score(expected, answer, labels=0).status, "OK")
        for wire in answer["topology"]["wires"]:
            for port in (wire["start"], wire["end"]):
                if port["id"] == "D":
                    port["port"] = "b" if port["port"] == "a" else "a"
        self.assertEqual(self.score(expected, answer, labels=0).status, "FALSCH")

    def test_abgriff_prevents_combining_and_labels_remain_a_separate_criterion(self):
        single = chain("R")
        single["topology"]["components"][-1]["value"] = 3000
        self.assertEqual(self.score(chain("RS", probe="ground"), single, labels=0).status, "FALSCH")
        self.assertEqual(self.score(chain("RS"), single).punkteIst, 10)
        self.assertEqual(self.score(chain("RS"), chain("SR")).punkteIst, 12)

    def test_parallel_parts_are_not_combined(self):
        expected = chain("RS")
        expected["topology"]["wires"] = [
            {"id": f"w{i}", "start": {"id": end, "port": "a"},
             "end": {"id": part, "port": port}}
            for i, (end, part, port) in enumerate(
                (("A", "R", "a"), ("A", "S", "a"), ("B", "R", "b"), ("B", "S", "b")))
        ]
        single = chain("R")
        single["topology"]["components"][-1]["value"] = 2000 / 3
        self.assertEqual(self.score(expected, single, labels=0).status, "FALSCH")

    def test_check_reports_unexpected_ground_connection(self):
        actual = chain("RL")
        actual["topology"]["components"].append({"id": "gnd", "kind": "ground"})
        actual["topology"]["wires"].append(
            {"id": "gnd_wire", "start": {"id": "B", "port": "a"},
             "end": {"id": "gnd", "port": "a"}}
        )
        self.assertIn("Hinweis: Ein vorgegebener Anschluss liegt direkt an Masse.",
                      self.score(chain("RL"), actual).feedback)
        self.assertNotIn("Hinweis:", self.score(actual, actual).feedback)

    def test_check_reports_disconnected_fixed_terminal(self):
        actual = chain("RL")
        actual["topology"]["wires"].pop()
        result = self.score(chain("RL"), actual)
        self.assertEqual(result.punkteIst, 2)
        self.assertIn("Hinweis: Ein vorgegebener Anschluss ist nicht verdrahtet.", result.feedback)

    def test_check_reports_unexpected_connection_between_fixed_terminals(self):
        actual = chain("RL", return_to_a=True)
        actual["topology"]["wires"].append(
            {"id": "bridge", "start": {"id": "A", "port": "a"},
             "end": {"id": "B", "port": "a"}}
        )
        self.assertIn("Hinweis: Zwei vorgegebene Anschlüsse sind direkt verbunden",
                      self.score(chain("RL"), actual).feedback)

    def test_check_reports_only_confirmed_polarity_error(self):
        result = self.score(chain("RD"), chain("DR", reversed_diodes="D"))
        self.assertEqual(result.punkteIst, 2)
        self.assertIn("Hinweis: Die Diode ist verpolt.", result.feedback)
        self.assertNotIn("Hinweis:", self.score(chain("RD"), chain("DR")).feedback)
        # Reversing the diode alone would not restore the misplaced probe.
        ambiguous = self.score(chain("DR", probe="terminal"),
                               chain("RD", probe="terminal", reversed_diodes="D"))
        self.assertIn("Die Verschaltung weicht ab.", ambiguous.feedback)
        self.assertNotIn("Hinweis:", ambiguous.feedback)
