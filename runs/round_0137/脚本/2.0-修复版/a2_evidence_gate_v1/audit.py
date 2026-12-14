"""Reconcile API metadata with on-disk responses. Do not export response text or prompts."""
from __future__ import annotations
import json
from collections import Counter, defaultdict
from pathlib import Path
from frozen import OUT, MODEL, load, save, check, filehash
from freeze import PLAN, verify_locked
from metrics import ORDER
from rejudge import RUNS, REPEAT, LOCAL


def usage():
    observed = set()
    damaged, restored, unmetered, failed = 0, 0, 0, 0
    totals = Counter()
    by_trial = defaultdict(Counter)
    trial_records = Counter()
    finish_reasons = Counter()
    errors = Counter()
    def apply(event):
        nonlocal unmetered, failed
        check(event["model_sent"] == MODEL and event.get("model", MODEL) == MODEL, "Non-Flash response")
        if event["ok"]:
            observed.add(event["key"])
        else:
            failed += 1
            errors[event["error"]] += 1
        if "finish" in event:
            finish_reasons[event["finish"]] += 1
        tokens = event.get("usage", {})
        if not tokens.get("prompt_tokens"):
            unmetered += 1
        totals.update(tokens)
        by_trial[event["trial"]].update(tokens)
        trial_records[event["trial"]] += 1
    first = LOCAL / "calls.jsonl"
    for file in (first, *sorted((LOCAL / "events").glob("*.jsonl"))):
        if not file.is_file():
            continue
        for line in file.read_text(encoding="utf-8").splitlines():
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                check(file == first and len(line) < 32, "Unexpected damage to API ledger")
                damaged += 1
                continue
            apply(event)
    cache = {p.stem: p for p in (LOCAL / "cache").glob("*/*.json")}
    check(observed <= set(cache), "Successful API result missing")
    lost = set(cache) - observed
    for key in lost:
        data = load(cache[key])
        check(key == data["key"] and data["model"] == MODEL, "Unmatched checkpoint")
        apply(dict(key=key, model_sent=MODEL, model=data["model"], finish=data["finish"],
                   ok=True, trial="recovered_from_local_cache", usage=data["usage"]))
        restored += 1
    check(len(observed) == len(cache), "Could not reconcile checkpoint ledger")
    check(totals["prompt_cache_miss_tokens"] + totals["prompt_cache_hit_tokens"] == totals["prompt_tokens"],
          "Incomplete cache metering")
    charge = (totals["prompt_cache_miss_tokens"] + .02*totals["prompt_cache_hit_tokens"] +
              4*totals["completion_tokens"])/1e6
    return dict(attempts_accounted=sum(trial_records.values()), failures_or_retries=failed,
                errors=dict(errors), unique_successful_requests=len(cache), unreadable_line_fragments=damaged,
                successes_recovered_from_cache=restored, unmetered_attempts=unmetered,
                tokens=dict(totals), reported_finish_reasons=dict(finish_reasons),
                per_trial={t: {"attempts": trial_records[t], "tokens": dict(v)} for t, v in by_trial.items()},
                estimated_cny_at_project_offpeak_rates=round(charge, 4),
                cost_limitations="Project accounting assumptions, not an invoice. Local concurrent dev logs had "
                "overlapping writes, successful requests were reconciled using response keys. Duplicate attempts "
                "without a surviving event and any unmetered requests cannot be priced.")


def trace():
    details = {}
    collected = set()
    for ds in "HL":
        category = Counter()
        models = Counter()
        closed = Counter()
        repeated = Counter()
        n = 0
        cap = 0
        for p in (RUNS / "calibrated" / ds).glob("*.json"):
            data = load(p)
            n += 1
            item = load(REPEAT / ds / p.name)
            check(item["case"] == data["case"], "Mismatched audit")
            repeated["distinct_answers"] += item["distinct"]
            repeated["calls"] += len(item["calls"])
            for record, flag in ((data, False), (item, True)):
                for call in record["calls"]:
                    key, purpose = call["key"], call["stage"]
                    cp = LOCAL / "cache" / key[:2] / (key + ".json")
                    if purpose in ("admission", "schema_retry") and cp.with_suffix(".invalid").exists():
                        closed["invalid_review_stage"] += 1
                        continue
                    check(cp.exists(), "Missing response used in final metrics")
                    entry = load(cp)
                    wanted = ("fresh-v1/" if flag else "") + data["case"]
                    check(entry["case"] == wanted and entry["key"] == key and entry["model"] == MODEL,
                          "Different case or Flash model")
                    models[entry["model"]] += 1
                    collected.add(key)
                    if not flag:
                        category[purpose] += 1
                    if purpose == "answer":
                        check(entry["text"] == data["answer"], "Answer changed")
                        cap += int(entry["finish"] == "length")
            rev = data["decision"]["review"]
            if rev:
                closed["reviewed"] += 1
                closed["unavailable"] += int(rev["status"] == "unavailable")
                closed["any_unrecognized_id"] += int(rev["invalid"] > 0 and rev["status"] != "unavailable")
            closed["hard_veto"] += int(data["withheld"])
        check(n == (2033 if ds == "H" else 500), "Incomplete cohort")
        check(category["answer"] + closed["hard_veto"] == n, "Unexpected answer count")
        check(category["official" if ds == "L" else "taxonomy"] == n, "Incomplete blind labels")
        details[ds] = dict(n=n, model_counts=dict(models), primary_steps=dict(category), checks=dict(closed),
                           answers_at_cap=cap, repeat=dict(repeated))
    check(sum(sum(x["model_counts"].values()) for x in details.values()) == len(collected),
          "Repeated response key across primary and repeat")
    return details


if __name__ == "__main__":
    verify_locked("calibrated", "both")
    report = dict(model=MODEL, plan_sha256=filehash(PLAN), pairs=trace(), usage=usage())
    save(OUT / "audit.json", report)
    print(report["pairs"])
    print({k: v for k, v in report["usage"].items() if k != "per_trial"})
