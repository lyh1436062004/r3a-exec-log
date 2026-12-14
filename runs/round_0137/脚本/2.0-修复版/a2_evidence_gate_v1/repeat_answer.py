"""Repeat only the final generation, keeping all pre-answer decisions frozen."""
from __future__ import annotations
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import nullcontext
from frozen import OUT, MODEL, check, load, lock, read_rows, index, digest, features, common, save
from freeze import verify_locked
from scoped import scoped_view
from gate import stage
from controller import UNKNOWN
from flash import Session, grade, connect
from collect import write_csv
from metrics import compare

LOCAL = OUT / "local"
RETEST = LOCAL / "repeat_answer"


def generate(row, ds, client, verify):
    cid = row["case_id"]
    name = cid.split(":")[-1] + ".json"
    base = load(LOCAL / "runs/calibrated" / ds / name)
    path = RETEST / ds / name
    if path.exists() and not verify:
        result = load(path)
        check(result["case"] == cid and result["prompt_hash"] == base["prompt_hash"], "Different prompt")
        return result
    ev = scoped_view(**features(ds, row))
    old = Session(None, cid, "calibrated")
    prompt, decision = stage("calibrated", ev, old)
    check(digest(prompt or "") == base["prompt_hash"] and decision == base["decision"] and
          (prompt is None) == base["withheld"], "Primary decision changed")
    # Caller identity is used only for a fresh local cache, never sent to the model.
    new = Session(client, "fresh-answer-v1/" + cid, "generation_repeat")
    answer = UNKNOWN if prompt is None else new.ask("answer_repeat", prompt, common.GEN_MAX_TOKENS)
    identical = answer == base["answer"]
    label = base["label"] if identical else grade(new, row, answer)
    result = dict(case=cid, label=label, answer=answer, identical=identical, calls=new.calls,
                  prompt_hash=base["prompt_hash"], first=base["label"], withheld=prompt is None)
    lock(path, result)
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--offline", action="store_true")
    p.add_argument("--verify", action="store_true")
    p.add_argument("--workers", type=int, default=14)
    cfg = p.parse_args()
    verify_locked("calibrated", "both")
    check(load(OUT / "generation_protocol.json")["model"] == MODEL, "Unknown repeat")
    summary = {}
    paired = []
    with nullcontext() if cfg.offline else connect() as client:
        for ds in "HL":
            rows = read_rows(ds)
            meta = index(ds, rows)
            def call(row):
                return generate(row, ds, client, cfg.verify)
            data = [call(rows[0])]
            print("generation repeat", ds, "pilot complete", flush=True)
            pending = []
            with ThreadPoolExecutor(max_workers=cfg.workers) as workers:
                jobs = {workers.submit(call, r): r["case_id"] for r in rows[1:]}
                for job in as_completed(jobs):
                    try:
                        data.append(job.result())
                    except Exception as err:
                        print("pending", jobs[job], type(err).__name__, str(err)[:90], flush=True)
                        pending.append(jobs[job])
                        if len(pending) >= 5:
                            for f in jobs:
                                f.cancel()
                            raise RuntimeError("Repeated failures")
                    if len(data) % 250 == 0:
                        print(ds, len(data), flush=True)
            check(not pending and len(data) == len(meta), "Incomplete repeat")
            repeated = []
            for d in sorted(data, key=lambda x: x["case"]):
                ref = meta[d["case"]]
                repeated.append(dict(pool=ds, case=d["case"], cluster=ref["group"], split=ref["split"],
                                     direct=ref["direct"], primary=d["first"], regenerated=d["label"],
                                     withheld=int(d["withheld"]), identical=int(d["identical"])))
            summary[ds] = dict(all=compare(repeated, b="regenerated"),
                               check=compare([r for r in repeated if r["split"] == "check"], b="regenerated"),
                               vs_first=compare(repeated, "primary", "regenerated"),
                               fresh_answers=sum(not r["withheld"] for r in repeated),
                               identical_fresh=sum(r["identical"] and not r["withheld"] for r in repeated),
                               withheld=sum(r["withheld"] for r in repeated))
            paired.extend(repeated)
            print(ds, "all and check", summary[ds]["all"]["relative_reduction_pct"],
                  summary[ds]["check"]["relative_reduction_pct"], Counter(r["regenerated"] for r in repeated),
                  flush=True)
            del rows, data
    save(OUT / "generation_repeat.json", summary)
    write_csv(OUT / "generation_repeat.csv", paired)


if __name__ == "__main__":
    main()
