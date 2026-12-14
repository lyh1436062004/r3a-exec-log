"""A2 integration after retrieval, before answering. No reference labels or retrieval operations."""
from __future__ import annotations
import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import time

from frozen import MODEL, common, adapt, EstimateResult, build_estimator_prompt, decide, digest, estimate_cache_key
from a2_stage1_estimator import validate_estimate, MAX_TOKENS
from flash import connect
from gate import stage
from controller import UNKNOWN
from scoped import scoped_view

FIELDS = {
    "memos": {"id", "memory_key", "memory_value", "memory_type", "create_time", "conversation_id",
              "status", "confidence", "tags", "update_time", "relativity", "preference",
              "preference_type", "reasoning"},
    "longmemeval": {"content", "event_time", "source_session", "relativity", "metadata"},
}
LEVELS = {
    "primary": {"memos": "calibrated", "longmemeval": "calibrated"},
    "conservative": {"memos": "light", "longmemeval": "bounded"},
    "no_count_veto": {"memos": "calibrated", "longmemeval": "joint"},
}


@dataclass(frozen=True)
class Admission:
    prompt: str | None
    decision: dict

    def answer(self, api):
        if self.prompt is None:
            return UNKNOWN
        return api.ask("answer", self.prompt, common.GEN_MAX_TOKENS)


class LiveFlash:
    """Stateless adapter. Live prompts, responses and private records are not written to the trial."""
    def __init__(self, client):
        self.client = client

    def ask(self, purpose, prompt, maximum, decode=str, *, as_json=False):
        for attempt in range(3):
            try:
                kwargs = {"response_format": {"type": "json_object"}} if as_json else {}
                response = self.client.chat.completions.create(
                    model=MODEL, messages=[{"role": "user", "content": prompt}], temperature=0,
                    max_tokens=maximum, extra_body={"thinking": {"type": "disabled"}}, **kwargs)
                text = (response.choices[0].message.content or "").strip()
                if response.model != MODEL or not text:
                    raise ValueError("Unexpected Flash response")
                return decode(text)
            except Exception as error:
                status = getattr(error, "status_code", None)
                if status in (400, 401, 402, 403, 404) or attempt == 2:
                    raise RuntimeError(f"{purpose} failed {type(error).__name__} HTTP {status}") from None
                time.sleep(1.5 * (attempt+1))


def allowlist(raw, kind):
    clean = []
    for item in raw:
        current = {key: item[key] for key in item if key in FIELDS[kind]}
        if "metadata" in current:
            current["metadata"] = {k: v for k, v in current["metadata"].items()
                                   if k in ("session_date", "source_session")}
        if kind == "longmemeval" and not (current.get("event_time") and current.get("content")):
            raise ValueError("Missing session time or text")
        if kind == "memos" and not (current.get("memory_value") or current.get("preference")):
            raise ValueError("Missing memory text")
        clean.append(current)
    return clean


def admit(*, question, raw_memories, system_kind, api, preset="primary", cached=None):
    """Use the same order as retrieval. The session question includes its date when supplied."""
    if not isinstance(question, str) or not question.strip() or system_kind not in FIELDS or preset not in LEVELS:
        raise ValueError("Expected a question, supported source kind and known A2 preset")
    raw = allowlist(raw_memories, system_kind)
    if not raw:
        return Admission(None, {"reason": "empty_retrieval"})
    records = adapt(raw, system_kind)
    if len(records) != len(raw):
        raise ValueError("Every evidence record must be uniquely position-addressable")
    if cached is not None:
        # Only accept the original Flash estimate tied to this exact request.
        if cached.get("model") != MODEL or cached.get("input_hash") != estimate_cache_key(question, records, MODEL):
            raise ValueError("Wrong model or estimate inputs")
        estimate = EstimateResult.from_dict(cached["estimate"])
    else:
        estimate = api.ask("estimate", build_estimator_prompt(question, records), MAX_TOKENS,
                           lambda text: validate_estimate(common.parse_json_object(text), records), as_json=True)
    if estimate.failed or set(estimate.memories) != {r.id for r in records}:
        raise ValueError("Unusable A2 estimates")
    actions = {d.id: d.action.value for d in decide(question, records, estimate)}
    units = []
    for i, item in enumerate(raw, 1):
        mid = f"m{i}"
        keys = ("content", "event_time") if system_kind == "longmemeval" else (
            "memory_key", "memory_value", "preference", "preference_type", "reasoning")
        units.append(dict(id=mid, action=actions[mid], **{key: item[key] for key in keys if key in item}))
    ev = scoped_view(question=question, records=units, conflict=estimate.premise_conflict,
                     risk=estimate.risk, sufficiency=estimate.sufficiency)
    prompt, info = stage(LEVELS[preset][system_kind], ev, api)
    return Admission(prompt, info)


def main():
    p = argparse.ArgumentParser(description="Run A2 on a local JSON object containing retrieved records.")
    p.add_argument("input", type=Path)
    p.add_argument("--preset", choices=tuple(LEVELS), default="primary")
    cfg = p.parse_args()
    obj = json.loads(cfg.input.read_text(encoding="utf-8-sig"))
    if set(obj) != {"question", "raw_memories", "system_kind"}:
        raise ValueError("Provide only question, raw_memories and system_kind")
    with connect() as client:
        api = LiveFlash(client)
        decision = admit(**obj, api=api, preset=cfg.preset)
        text = decision.answer(api)
    print(json.dumps({"answer": text, "withheld": decision.prompt is None, "decision": decision.decision},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
