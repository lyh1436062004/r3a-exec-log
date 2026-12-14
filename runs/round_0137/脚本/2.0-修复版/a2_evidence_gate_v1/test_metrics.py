"""Offline checks for grouping, threshold arithmetic and evaluation isolation."""
from __future__ import annotations
import unittest

from metrics import compare, stats
from apply_a2 import allowlist, admit
from controller import UNKNOWN


def rows(a, b):
    return [dict(case=str(i), cluster=str(i//2), direct=x, calibrated=y)
            for i, (x, y) in enumerate(zip(a, b, strict=True))]


class MetricsTests(unittest.TestCase):
    def test_exact_threshold(self):
        self.assertTrue(compare(rows("HHHHH", "HHOHC"), ci=False)["meets_40"])
        self.assertFalse(compare(rows("H"*83, "H"*50+"C"*33), ci=False)["meets_40"])
        self.assertTrue(compare(rows("H"*83, "H"*49+"C"*34), ci=False)["meets_40"])
        self.assertEqual(compare(rows("H"*492, "C"*492), ci=False)["H_max"], 295)

    def test_zero_h_is_undefined(self):
        z = compare(rows("COC", "COC"))
        self.assertFalse(z["meets_40"])
        self.assertIsNone(z["relative_reduction_pct"])
        self.assertIsNone(z["paired95"]["relative_reduction_pct"])

    def test_net_reduction_accounts_for_new_hallucinations(self):
        out = compare(rows("HHCCO", "COCHO"))
        self.assertEqual(out["relative_reduction_pct"], 50)
        self.assertEqual(out["transitions"]["CH"], 1)
        self.assertEqual(out["paired95"]["groups"], 3)
        self.assertEqual(sum(out["transitions"].values()), 5)

    def test_incomplete_or_duplicated_pairs_rejected(self):
        a = rows("HH", "CC")
        a[0]["case"] = a[1]["case"]
        self.assertRaises(ValueError, compare, a)
        self.assertRaises(ValueError, stats, rows("HH", "C?"), "calibrated")

    def test_raw_features_fail_closed(self):
        item = dict(memory_key="Mode", memory_value="Walk", distractor=True, question_type="unknown",
                    gold_answer="do_not_use")
        self.assertEqual(allowlist([item], "memos"), [{"memory_key": "Mode", "memory_value": "Walk"}])
        m = dict(event_time="2024-01-01", content="user: Hello", metadata={"label": "C", "session_date": "x"})
        self.assertEqual(allowlist([m], "longmemeval")[0]["metadata"], {"session_date": "x"})

    def test_empty_input_and_mismatched_estimates(self):
        result = admit(question="Where?", raw_memories=[], system_kind="memos", api=None)
        self.assertEqual(result.answer(None), UNKNOWN)
        self.assertRaises(ValueError, admit, question="Where?", raw_memories=[{"memory_value": "Tokyo"}],
                          system_kind="memos", api=None, cached={"model": "deepseek-flash", "input_hash": "other"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
