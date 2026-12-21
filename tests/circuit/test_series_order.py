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
    def score(self, reference, submission):
        config = {
            "version": 1,
            "public": {"starter": {"topology": {"components": PORTS}}},
            "solution": reference,
            "rules": {"weights": {"labels": 2}},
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
