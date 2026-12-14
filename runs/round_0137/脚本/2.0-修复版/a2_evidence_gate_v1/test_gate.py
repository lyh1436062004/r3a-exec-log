"""Offline safeguards and counterexamples. No model connection needed."""
import ast
import json
import unittest
from dataclasses import replace
from pathlib import Path
import httpx

from admission import check_review, selected
from controller import prepare, UNKNOWN
from scoped import scoped_view
from flash import guard, grade
from frozen import digest, HERE, MODEL
from gate import open_set, stage


def session(key, content, day="2024-05-10", action="KEEP"):
    return dict(id=key, content=content, event_time=day + "T12:00:00", action=action)


def evidence(q, records):
    return scoped_view(question=q, records=records, conflict=False, risk=.8, sufficiency=.15)


class Stub:
    def __init__(self, texts):
        self.texts, self.calls = iter(texts), []

    def ask(self, purpose, prompt, maximum, decode=str, **kwargs):
        self.calls.append((purpose, prompt))
        return decode(next(self.texts))


class Tests(unittest.TestCase):
    def setUp(self):
        self.chat = [session("m1", "user: I visited a baker.\nassistant: You could try a second cafe."),
                     session("m2", "user: I went to the park.", "2024-04-09")]
        self.ev = evidence("How many cafes did I visit?", self.chat)
        self.raw_review = dict(ids=["m1t1"], strength=2, gap="scope", status="enumerated")

    def test_flash_guard(self):
        for name, host in [(MODEL, "api.deepseek.com"), ("unverified-alias", "api.deepseek.com"),
                           (MODEL, "invalid.example")]:
            req = httpx.Request("POST", "https://" + host + "/chat/completions", json={"model": name})
            if name == MODEL and host == "api.deepseek.com":
                guard(req)
            else:
                self.assertRaises(ValueError, guard, req)

    def test_controller_boundary(self):
        banned = {"gold_answer", "question_type", "distractor", "original_question_id", "case_id",
                  "answer_session_ids", "baseline_label", "support_evidence_results", "gold_evidence",
                  "all_answer_sessions_retrieved", "retrieval_stratum", "split", "label"}
        for path in ("controller", "scoped", "license", "admission", "gate", "control"):
            tree = ast.parse((HERE / f"{path}.py").read_text(encoding="utf8"))
            keys = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
            self.assertFalse(keys & banned, path)

    def test_rows_are_in_time_order_and_speaker_restricted(self):
        self.assertNotIn("second cafe", self.ev.text())
        self.assertLess(self.ev.text().index("park"), self.ev.text().index("baker"))
        ev = evidence("Which place did you suggest in our previous chat?", self.chat)
        self.assertEqual(ev.route, "history")
        self.assertIn("second cafe", ev.text())

    def test_unknown_review_cannot_emit_synthetic_evidence(self):
        r = check_review(json.dumps(dict(self.raw_review, ids=["m1t1", "spoof"])), self.ev)
        self.assertEqual(1, r["invalid"])
        self.assertEqual(selected(self.ev, r), self.ev)
        self.assertFalse(open_set(self.ev, r))
        self.assertNotIn("spoof", selected(self.ev, r).text())
        self.assertRaises(ValueError, check_review, json.dumps(dict(self.raw_review, strength=True)), self.ev)

    def test_valid_citations_are_source_extracts(self):
        r = check_review(json.dumps(self.raw_review), self.ev)
        self.assertEqual(selected(self.ev, r).units, (self.ev.units[1],))

    def test_moderate_and_high_coverage_have_distinct_permissions(self):
        result, log = stage("calibrated", self.ev, Stub([json.dumps(self.raw_review)]))
        self.assertIsNone(result)
        self.assertEqual(log["reason"], "unbounded_enumeration")
        result, _ = stage("calibrated", replace(self.ev, sufficiency=.5), Stub([json.dumps(self.raw_review)]))
        self.assertIn("baker", result)
        explicit = dict(self.raw_review, status="explicit", gap="none", strength=4)
        self.assertIsNotNone(stage("calibrated", self.ev, Stub([json.dumps(explicit)]))[0])
        ev = evidence("How many cafes did I visit?", self.chat + [session("m3", "user: Cafe")])
        triple = dict(self.raw_review, ids=["m1t1", "m2t1", "m3t1"])
        self.assertIsNotNone(stage("calibrated", ev, Stub([json.dumps(triple)]))[0])
        self.assertIsNone(stage("bounded", ev, Stub([json.dumps(triple)]))[0])

    def test_personal_memory_is_not_automatically_refused(self):
        ev = evidence("Which kind of job do I have?",
                      [dict(id="m1", action="BLOCK", memory_key="Job", memory_value="Teacher")])
        partial = dict(self.raw_review, ids=[], strength=0, status="missing", gap="attribute")
        prompt, _ = stage("calibrated", ev, Stub([json.dumps(partial)]))
        self.assertIn("Teacher", prompt)
        self.assertNotIn("enumerated", prompt)

    def test_inference_never_consumes_grades(self):
        client = Stub([json.dumps(self.raw_review)])
        stage("calibrated", self.ev, client)
        self.assertEqual([x[0] for x in client.calls], ["admission"])

    def test_failed_format_falls_back_to_original_evidence(self):
        class Malformed:
            @staticmethod
            def ask(*a, **kw):
                raise RuntimeError("admission failed ValueError HTTP None")
        prompt, meta = stage("calibrated", self.ev, Malformed())
        self.assertEqual(meta["review"]["status"], "unavailable")
        self.assertIn("baker", prompt)

    def test_an_unknown_answer_can_be_any_official_outcome(self):
        sample = dict(original_question_id="sample_abs", system_kind="longmemeval",
                      question="When?", gold_answer="unavailable", question_type="multi-session")
        self.assertEqual(grade(Stub(["yes"]), sample, UNKNOWN), "C")
        sample.update(original_question_id="sample", gold_answer="Thursday")
        judge = Stub(["no", '{"label":"omission"}'])
        self.assertEqual(grade(judge, sample, UNKNOWN), "O")
        self.assertEqual([x[0] for x in judge.calls], ["official", "taxonomy"])
        judge = Stub(["no", '{"label":"correct"}', '{"label":"hallucination"}'])
        self.assertEqual(grade(judge, sample, "Friday"), "H")
        self.assertEqual([x[0] for x in judge.calls], ["official", "taxonomy", "tiebreak"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
