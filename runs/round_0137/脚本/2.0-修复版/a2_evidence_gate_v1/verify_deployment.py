"""Offline proof that the deployment API produces the same decisions as the recorded trials."""
from __future__ import annotations
from collections import Counter
from urllib.parse import quote
from concurrent.futures import ThreadPoolExecutor

from frozen import (OUT, HOLD, LOLD, MODEL, EstimateResult, load, save, read_rows, adapt,
                    estimate_cache_key, build_estimator_prompt, digest, check)
from flash import Session
from apply_a2 import admit, LEVELS
from freeze import verify_locked


def replay(ds, sample):
    cid = sample["case_id"]
    kind = "memos" if ds == "H" else "longmemeval"
    raw = sample["raw_memories"]
    q = sample["question"]
    if ds == "H":
        data = load(HOLD / "estimates" / f"{sample['line_no']:04d}.json")
        records = adapt(raw, kind)
        check(digest(build_estimator_prompt(q, records)) == data["prompt_sha256"] and
              any(e.get("model") == MODEL and e.get("ok") for e in data["events"]), "Unmatched estimate")
        cached = dict(model=MODEL, input_hash=estimate_cache_key(q, records, MODEL), estimate=data["estimate"])
    else:
        data = load(LOLD / "estimates/longmemeval" / (quote(cid, safe="") + ".json"))
        cached = dict(model=data["model"], input_hash=data["input_hash"],
                      estimate={k: data[k] for k in EstimateResult.__dataclass_fields__})
    check(cid == data["case_id"], "Swapped case")
    counts = Counter()
    for preset, approaches in LEVELS.items():
        name = approaches[kind]
        api = Session(None, cid, name)
        result = admit(question=q, raw_memories=raw, system_kind=kind, api=api, cached=cached, preset=preset)
        expected = load(OUT / "local/runs" / name / ds / (cid.split(":")[-1] + ".json"))
        check(result.decision == expected["decision"] and digest(result.prompt or "") == expected["prompt_hash"],
              "Deployment decision mismatch " + cid)
        check(result.answer(api) == expected["answer"] and api.calls == expected["calls"][:expected["grade_start"]],
              "Different answer or call trace " + cid)
        counts[preset] += 1
    return counts


if __name__ == "__main__":
    verify_locked("calibrated", "both")
    results = {}
    for ds in "HL":
        cases = read_rows(ds)
        total = Counter()
        with ThreadPoolExecutor(max_workers=5) as executor:
            for n, values in enumerate(executor.map(lambda row: replay(ds, row), cases), 1):
                total.update(values)
                if n % 500 == 0:
                    print(ds, n, flush=True)
        check(all(total[v] == len(cases) for v in LEVELS), "Incomplete offline replay")
        results[ds] = dict(total)
        print(ds, total, flush=True)
        del cases
    save(OUT / "deployment_replay.json", {"matched": results, "network_calls": 0, "mismatches": 0,
          "scope": "Cached Flash estimates and completions. Replay checks action, prompt digest, "
                   "pre-judge request hashes and exact answer text for all deployment presets."})
