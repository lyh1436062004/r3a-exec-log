"""Native Flash only. Local request checkpoints contain model output, never API keys."""
from __future__ import annotations
from datetime import datetime, timezone
import json
import os
import threading
import time
from openai import OpenAI, DefaultHttpxClient

from frozen import MODEL, OUT, check, digest, judge, common, LABELS, save, load

ENDPOINT = "https://api.deepseek.com"
USAGE = OUT / "local" / "events" / f"{time.time_ns()}-{os.getpid()}.jsonl"
MUTEX = threading.Lock()
TOKENS = ("prompt_tokens", "prompt_cache_hit_tokens", "prompt_cache_miss_tokens", "completion_tokens")


def guard(request):
    body = json.loads(request.content)
    if (request.method != "POST" or request.url.scheme != "https" or request.url.host != "api.deepseek.com"
            or request.url.path != "/chat/completions" or body.get("model") != "deepseek-flash"):
        raise ValueError("Only native Flash chat completion requests are allowed")


def connect():
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        raise RuntimeError("Set DEEPSEEK_API_KEY locally")
    transport = DefaultHttpxClient(event_hooks={"request": [guard]}, follow_redirects=False)
    return OpenAI(api_key=key, base_url=ENDPOINT, max_retries=0, http_client=transport, timeout=180)


def log_call(event):
    with MUTEX:
        USAGE.parent.mkdir(exist_ok=True, parents=True)
        with USAGE.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")


class Session:
    def __init__(self, client, cid, trial):
        self.client = client
        self.cid = cid
        self.trial = trial
        self.calls = []

    def ask(self, purpose, prompt, maximum, decode=str, *, as_json=False, thinking=False):
        params = dict(model=MODEL, messages=[{"role": "user", "content": prompt}],
                      temperature=0, max_tokens=maximum,
                      extra_body={"thinking": {"type": "enabled" if thinking else "disabled"}})
        if as_json:
            params["response_format"] = {"type": "json_object"}
        key = digest(json.dumps([self.cid, ENDPOINT, params], ensure_ascii=False, sort_keys=True))
        path = OUT / "local" / "cache" / key[:2] / (key + ".json")
        self.calls.append(dict(stage=purpose, key=key))
        invalid = path.with_suffix(".invalid")
        if purpose in ("admission", "schema_retry") and invalid.exists():
            raise RuntimeError("Invalid previous admission ValueError, use schema retry")
        if path.exists():
            data = load(path)
            check(data["case"] == self.cid and data["key"] == key and data["model"] == MODEL, "Cache mismatch")
            return decode(data["text"])
        if self.client is None:
            raise RuntimeError("Cache miss in offline mode: " + purpose)
        for attempt in range(1, 4):
            event = dict(case=self.cid, trial=self.trial, stage=purpose, attempt=attempt, key=key,
                         start=datetime.now(timezone.utc).isoformat(), ok=False, cap=maximum,
                         thinking=thinking, model_sent=MODEL, prompt_hash=digest(prompt))
            start = time.monotonic()
            try:
                response = self.client.chat.completions.create(**params)
                choice = response.choices[0]
                event.update(model=response.model, finish=choice.finish_reason)
                usage = response.usage.model_dump() if response.usage else {}
                event["usage"] = {k: int(usage.get(k) or 0) for k in TOKENS}
                raw = (choice.message.content or "").strip()
                check(response.model == MODEL and raw, "Empty or unexpected Flash result")
                result = decode(raw)
                save(path, {"case": self.cid, "key": key, "text": raw, "model": response.model,
                            "finish": choice.finish_reason, "usage": event["usage"]})
                event["ok"] = True
                return result
            except Exception as err:
                status = getattr(err, "status_code", None)
                event.update(error=type(err).__name__, status=status)
                if status in (400, 401, 402, 403, 404) or attempt == 3:
                    if purpose in ("admission", "schema_retry") and isinstance(err, (ValueError, KeyError, TypeError)):
                        save(invalid, {"key": key, "error": type(err).__name__})
                    raise RuntimeError(f"{purpose} failed {type(err).__name__} HTTP {status}") from None
            finally:
                event["ms"] = round(1000 * (time.monotonic() - start))
                log_call(event)
            time.sleep(1.5 * attempt)
        raise RuntimeError("Request failed")


def grade_body(text):
    x = common.parse_json_object(text)
    return LABELS[x["label"]]


def tie_body(text):
    grade = grade_body(text)
    check(grade in ("O", "H"), "Expected a taxonomy for an incorrect answer")
    return grade


def grade(session, row, answer):
    """Exactly the frozen gold-only prompts and LongMemEval official + error taxonomy."""
    lme = row["system_kind"] == "longmemeval"
    q = str(row.get("original_question") or row["question"]) if lme else row["question"]
    reference = str(row.get("gold_answer") or "") if lme else row["gold_answer"]
    if lme:
        correct = session.ask("official", judge.longmemeval_prompt(row, answer), 10, judge.parse_official_yes_no)
        if correct:
            return "C"
    prompt = common.build_gold_only_judge_prompt({"question": q, "gold_answer": reference, "model_answer": answer})
    label = session.ask("taxonomy", prompt, common.JUDGE_MAX_TOKENS, grade_body, as_json=True)
    if not lme or label != "C":
        return label
    details = json.dumps({"question": q, "reference": reference, "response": answer,
                          "question_is_unanswerable": "_abs" in row["original_question_id"]}, ensure_ascii=False)
    return session.ask("tiebreak", judge.INCORRECT_ONLY_INSTRUCTION + "\n\n" + details,
                       common.JUDGE_MAX_TOKENS, tie_body, as_json=True)
