"""Evaluate each answer after all admission decisions. Only grade() sees the answer key."""
from __future__ import annotations
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import nullcontext
from time import monotonic

from frozen import OUT, MODEL, check, digest, read_rows, index, features, load, lock, common
from controller import prepare, UNKNOWN
from gate import stage
from flash import connect, grade, Session


def work(row, name, client, destination, verify):
    cid = row["case_id"]
    path = destination / (cid.split(":")[-1] + ".json")
    if path.exists() and not verify:
        result = load(path)
        check(result["case"] == cid and result["name"] == name and result["label"] in ("C", "H", "O"),
              "Invalid completion")
        return result
    api = Session(client, cid, name)
    inputs = features("L" if row["system_kind"] == "longmemeval" else "H", row)
    if name in ("base", "no_matrix"):
        ev = prepare(**inputs)
    else:
        from scoped import scoped_view
        ev = scoped_view(**inputs)
    if name == "style_only":
        from control import neutral
        prompt, info = neutral(ev, row["context_str_full"])
    else:
        prompt, info = stage(name, ev, api)
    answer = UNKNOWN if prompt is None else api.ask("answer", prompt, common.GEN_MAX_TOKENS)
    grade_start = len(api.calls)
    label = grade(api, row, answer)
    result = dict(case=cid, name=name, model=MODEL, answer=answer, label=label,
                  prompt_hash=digest(prompt or ""), decision=info, withheld=prompt is None,
                  calls=api.calls, grade_start=grade_start)
    lock(path, result)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ds", choices=["H", "L", "both"], default="both")
    parser.add_argument("--split", choices=["dev", "check", "all"], default="dev")
    parser.add_argument("--name", default="base")
    parser.add_argument("--workers", type=int, default=14)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--verify", action="store_true")
    cfg = parser.parse_args()
    check(cfg.name.isidentifier(), "Bad name")
    if cfg.split != "dev" and not cfg.offline:
        from freeze import verify_locked
        verify_locked(cfg.name, cfg.ds)
    t = monotonic()
    with nullcontext() if cfg.offline else connect() as client:
        for ds in ("HL" if cfg.ds == "both" else cfg.ds):
            rows = read_rows(ds)
            meta = index(ds, rows)
            chosen = [r for r in rows if cfg.split == "all" or meta[r["case_id"]]["split"] == cfg.split]
            if cfg.limit:
                chosen = chosen[:cfg.limit]
            dest = OUT / "local/runs" / cfg.name / ds
            dest.mkdir(parents=True, exist_ok=True)
            counts = Counter()
            error = []
            print(cfg.name, ds, cfg.split, len(chosen), "started", flush=True)
            def one(row):
                return work(row, cfg.name, client, dest, cfg.verify)
            pilot = one(chosen[0])
            counts[pilot["label"]] += 1
            print("pilot complete", round(monotonic()-t, 1), flush=True)
            with ThreadPoolExecutor(max_workers=cfg.workers) as pool:
                futures = {pool.submit(one, r): r["case_id"] for r in chosen[1:]}
                for num, future in enumerate(as_completed(futures), 2):
                    try:
                        counts[future.result()["label"]] += 1
                    except Exception as exc:
                        error.append(futures[future])
                        print("pending", futures[future], type(exc).__name__, str(exc)[:110], flush=True)
                        if len(error) >= 6:
                            for pending in futures:
                                pending.cancel()
                            raise RuntimeError("Stopping after repeated errors")
                    if num % 50 == 0 or num == len(chosen):
                        print(cfg.name, ds, num, "complete", sum(counts.values()),
                              dict(counts) if cfg.split == "dev" else "", round(monotonic()-t, 1), flush=True)
            check(not error and sum(counts.values()) == len(chosen), f"Incomplete cohort {error}")
            del rows, chosen


if __name__ == "__main__":
    main()
