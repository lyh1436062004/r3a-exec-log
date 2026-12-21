import unittest
from copy import deepcopy
from itertools import permutations

from jsonschema import ValidationError

from replay import kg, query, unique_value, validator
from run_demo import controls, example, flat_oracle, inputs

LEFT = {"side": "左侧", "color": "红色"}
RIGHT = {"side": "右侧", "color": "蓝色"}
UNDETERMINED = {"side": None, "color": None}


class GraphTests(unittest.TestCase):
    def test_owner_swap(self):
        a, b = [query(example(i)) for i in (1, 2)]
        self.assertEqual([a["answer"], b["answer"]], [LEFT, RIGHT])
        self.assertEqual(a["vision"]["bodies"], b["vision"]["bodies"])
        self.assertEqual(
            sorted(p["label"] for p in a["vision"]["plates"]),
            sorted(p["label"] for p in b["vision"]["plates"]),
        )
        self.assertNotEqual(a["bindings"][0]["region"], b["bindings"][0]["region"])

    def test_color_ablation_keeps_identification(self):
        for i, side in [(1, "左侧"), (2, "右侧")]:
            out = query(example(i), use_color=False)
            self.assertEqual(out["answer"], {"side": side, "color": None})
            self.assertEqual(out["conflicts"], [])
            self.assertTrue(out["missing"])
            self.assertEqual(
                out["vision"]["plates"], query(example(i))["vision"]["plates"]
            )

    def test_handoff_keeps_evidence_separate(self):
        import json

        full = query(example())["for_agent"]
        self.assertEqual(set(full["claims"]), {"side", "color"})
        self.assertNotIn("蓝色", json.dumps(full, ensure_ascii=False))
        self.assertEqual(full["claims"]["side"]["proofs"][0]["link"][1], "region/R1")
        partial = query(example(), use_color=False)["for_agent"]
        self.assertEqual(partial["withhold"], ["color"])
        self.assertEqual(set(partial["claims"]), {"side"})
        self.assertFalse(query(example(4))["for_agent"]["claims"])

    def test_blank_plate(self):
        res = query(example(3))
        self.assertEqual(res["answer"], UNDETERMINED)
        self.assertEqual(res["vision"]["plates"], [])
        self.assertEqual(len(res["bindings"][0]["proof"]), 1)

    def test_duplicate_identifier(self):
        res = query(example(4))
        self.assertEqual(res["answer"], UNDETERMINED)
        self.assertEqual([p["label"] for p in res["vision"]["plates"]], ["A17", "A17"])
        self.assertNotIn("depicts", [e["role"] for e in res["graph"]["edges"]])

    def test_local_conflict_has_provenance(self):
        out = query(example())
        self.assertEqual(len(out["conflicts"]), 1)
        c = out["conflicts"][0]
        self.assertEqual(c["key"], "photo_color")
        self.assertEqual(out["observations"][c["accepted_for_photo"]]["value"], "红色")
        self.assertEqual(
            {out["observations"][i]["key"] for i in out["bindings"][0]["proof"]},
            {"mass_kg", "side", "photo_color"},
        )
        self.assertEqual(len({out["observations"][i]["origin"] for i in c["pair"]}), 2)
        self.assertTrue(all(r["selector"] for r in out["observations"].values()))

    def test_disagreement_status_does_not_leak_location(self):
        pairs = list(inputs())[4:8]
        out = [query(r) for _, r in pairs]
        self.assertEqual([y["answer"] for y in out], [LEFT, RIGHT, LEFT, RIGHT])
        self.assertEqual([len(y["conflicts"]) for y in out], [1, 1, 0, 0])

    def test_equivalent_structured_formats(self):
        cases = list(inputs())
        for j in (0, 8, 11, 12):
            self.assertEqual(query(cases[j][1])["answer"], LEFT)
        self.assertEqual(kg("20000 g"), kg("20 千克"))
        with self.assertRaises(ValueError):
            kg("20 kg/m")

    def test_batch_mismatch(self):
        r = example()
        r["items"][1]["scope"]["event"] = "previous"
        self.assertEqual(query(r)["answer"], UNDETERMINED)
        r["items"][1]["scope"]["event"] = None
        self.assertEqual(query(r)["answer"], UNDETERMINED)

    def test_namespace_mismatch(self):
        r = example()
        r["items"][0]["scope"]["namespace"] = "other"
        self.assertEqual(query(r)["answer"], UNDETERMINED)

    def test_no_photo_no_visual_confirmation(self):
        r = example()
        r["items"].pop()
        self.assertEqual(query(r)["answer"], UNDETERMINED)

    def test_different_attributes_are_not_a_conflict(self):
        r = example()
        part = r["items"][0]["parts"][1]
        part["body"] = part["body"].replace("机身主色", "出厂涂装")
        self.assertEqual(query(r)["conflicts"], [])

    def test_other_photo(self):
        r = example()
        r["items"][0]["parts"][1]["scope"]["asset"] = "P2"
        self.assertEqual(query(r)["conflicts"], [])

    def test_repeated_caption_not_a_vote(self):
        r = example()
        for n in range(4):
            r["items"][0]["parts"].append(
                dict(r["items"][0]["parts"][1], id="cap" + str(n), kind="caption")
            )
        out = query(r)
        self.assertEqual(out["answer"], LEFT)
        self.assertEqual(
            [n["id"] for n in out["graph"]["nodes"] if n["id"] == "root/P1"],
            ["root/P1"],
        )

    def test_mass_conflict(self):
        out = query(list(inputs())[13][1])
        self.assertEqual(out["answer"], UNDETERMINED)
        self.assertIn("mass_kg", [c["key"] for c in out["conflicts"]])

    def test_source_removal(self):
        self.assertTrue(all(y == UNDETERMINED for y in controls(example()).values()))

    def test_information_preserving_flat_control(self):
        for i in [1, 2]:
            out = query(example(i))
            self.assertEqual(flat_oracle(out), out["answer"])

    def test_incomplete_and_unavailable_records(self):
        r = example()
        r["items"][0]["parts"][0]["body"].pop()
        self.assertEqual(query(r)["answer"], UNDETERMINED)
        self.assertEqual(query(list(inputs())[-1][1])["answer"], UNDETERMINED)
        r = example()
        r["items"][1]["parts"][0]["ref"] = "../not-an-authorized-image.png"
        self.assertEqual(query(r)["answer"], UNDETERMINED)

    def test_question_controls_target(self):
        r = example()
        r["question"] = r["question"].replace("20 kg", "12 kg")
        self.assertEqual(query(r)["answer"], RIGHT)
        r["question"] = "不支持的开放问题"
        with self.assertRaises(ValueError):
            query(r)

    def test_input_order_and_immutability(self):
        for order in permutations([0, 1]):
            r = example()
            r["items"] = [r["items"][j] for j in order]
            saved = deepcopy(r)
            self.assertEqual(query(r)["answer"], LEFT)
            self.assertEqual(saved, r)

    def test_multiple_bindings(self):
        self.assertEqual(unique_value(["红色", "红色"]), "红色")
        self.assertIsNone(unique_value(["红色", None]))
        self.assertIsNone(unique_value([]))
        r = example()
        r["items"][0]["parts"][0]["body"][1]["mass"] = "20 kg"
        self.assertEqual(query(r)["answer"], UNDETERMINED)

    def test_schema_and_duplicates(self):
        validator.check_schema(validator.schema)
        r = example()
        r["items"].append(deepcopy(r["items"][0]))
        with self.assertRaises(ValueError):
            query(r)
        r = example()
        del r["items"][0]["parts"][0]["roots"]
        with self.assertRaises(ValidationError):
            query(r)


if __name__ == "__main__":
    unittest.main()
