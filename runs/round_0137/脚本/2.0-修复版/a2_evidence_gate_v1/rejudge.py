"""Fresh same-time paired grading. Does not change the locked candidate or original analysis."""
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import nullcontext
from collections import Counter
import argparse
import json
from frozen import OUT, HOLD, LOLD, LABELS, MODEL, common, check, digest, read_rows, index, load, lock
from flash import Session, grade, connect
from freeze import verify_locked

LOCAL = OUT / "local"
RUNS = LOCAL / "runs"
REPEAT = LOCAL / "blind_repeat"


def lme_sources():
    output = {}
    for arm in ("B0", "A2-nogate"):
        file = LOLD / "verdicts/longmemeval" / f"{arm}__{MODEL}.jsonl"
        with file.open(encoding="utf8") as stream:
            grades = {r["case_id"]: r for r in map(json.loads, stream)}
        check(len(grades) == 500, "Missing LongMemEval grades")
        output[arm] = grades
    return output


def archived(ds, row, meta, sources):
    """Check the original headlines against the primary per-answer artifacts, before any comparison."""
    cid = row["case_id"]
    if ds == "H":
        data = load(HOLD / "cases" / f"{row['line_no']:04d}.json")
        check(cid == data["case_id"], "Bad cached case")
        check(data["prompt_hashes"]["baseline"] == digest(common.build_answer_prompt(
            row["context_str_full"], row["question"])), "Incorrect direct prompt")
        for key, arm in (("direct", "baseline"), ("old", "flash_A2")):
            text = data["answers"][data["prompt_hashes"][arm]]
            check(meta[key] == data["grades"][text]["label"], "HaluMem old label mismatch")
        return data["answers"][data["prompt_hashes"]["baseline"]]
    for key, arm in (("direct", "B0"), ("old", "A2-nogate")):
        verdict = sources[arm][cid]
        check(verdict["ok"] and verdict["model"] == MODEL and verdict["gold_answer"] == str(row["gold_answer"] or "")
              and verdict["question"] == (row["original_question"] or row["question"])
              and LABELS[verdict["judge_label"]] == meta[key], "LongMemEval old label mismatch")
    return sources["B0"][cid]["model_answer"]


def pair(ds, row, meta, sources, client, verify):
    cid = row["case_id"]
    suffix = cid.split(":")[-1] + ".json"
    path = REPEAT / ds / suffix
    before = archived(ds, row, meta, sources)
    candidate = load(RUNS / "calibrated" / ds / suffix)
    check(candidate["case"] == cid, "Wrong candidate")
    answers = {"direct": before, "calibrated": candidate["answer"]}
    hashes = {k: digest(v) for k, v in answers.items()}
    if path.is_file() and not verify:
        cached = load(path)
        check(cached["hashes"] == hashes, "Answer changed")
        return cached
    # These salted keys influence the local cache namespace and randomized order only.
    session = Session(client, "fresh-v1/" + cid, "blind_repeat")
    order = sorted(set(answers.values()), key=lambda text: digest("4624/" + cid + "/" + text))
    labels = {text: grade(session, row, text) for text in order}
    item = dict(case=cid, hashes=hashes, calls=session.calls, distinct=len(order),
                **{key: labels[text] for key, text in answers.items()})
    lock(path, item)
    return item


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=14)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--verify", action="store_true")
    cfg = parser.parse_args()
    verify_locked("calibrated", "both")
    permit = load(OUT / "repeat_protocol.json")
    check(permit["model"] == MODEL and permit["primary_changed"] is False, "Unknown grading protocol")
    with nullcontext() if cfg.offline else connect() as client:
        for ds in "HL":
            rows = read_rows(ds)
            idx = index(ds, rows)
            sources = lme_sources() if ds == "L" else None
            def call(row):
                return pair(ds, row, idx[row["case_id"]], sources, client, cfg.verify)
            first = call(rows[0])
            done = [first]
            errors = []
            print("blind repeat", ds, "pilot complete", flush=True)
            with ThreadPoolExecutor(max_workers=cfg.workers) as pool:
                pending = {pool.submit(call, row): row["case_id"] for row in rows[1:]}
                for f in as_completed(pending):
                    try:
                        done.append(f.result())
                    except Exception as error:
                        errors.append(pending[f])
                        print("pending", pending[f], type(error).__name__, str(error)[:85], flush=True)
                        if len(errors) > 4:
                            for future in pending:
                                future.cancel()
                            raise RuntimeError("Repeated failures")
                    if len(done) % 250 == 0:
                        print(ds, "complete", len(done), flush=True)
            check(len(done) == len(rows), "Missing pairs " + str(errors))
            print("blind paired", ds, len(done), {k: dict(Counter(r[k] for r in done))
                                                for k in ("direct", "calibrated")}, flush=True)
            del rows, sources


if __name__ == "__main__":
    main()
