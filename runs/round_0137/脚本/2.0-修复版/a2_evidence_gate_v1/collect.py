"""Assemble paired labels, no questions, answers or raw retrieval data in outgoing tables."""
from __future__ import annotations
import argparse
import csv
from collections import Counter
from frozen import OUT, MODEL, check, save, load, digest
from freeze import verify_locked, PLAN
from metrics import analyze, compare, stats
from rejudge import RUNS, REPEAT

PRIMARY = "calibrated"
ARMS = {"H": ("calibrated", "no_admission", "light"), "L": ("calibrated", "no_admission", "joint", "bounded")}
DEV_NAMES = ("base", "no_matrix", "scoped", "focus", "joint", "bounded", "light",
             "original_template", "bridge", "synthesis", "calibrated", "no_admission", "style_only")


def write_csv(path, rows):
    check(bool(rows), "No rows to write")
    with path.open("w", encoding="utf8", newline="") as stream:
        w = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def ingest(ds, name, ids, dev_only=False):
    out = {}
    for file in (RUNS / name / ds).glob("*.json"):
        cid = ("memos_medium:" if ds == "H" else "longmemeval:") + file.stem
        if cid not in ids and dev_only:
            continue
        r = load(file)
        check(r["case"] == cid and r["name"] == name and r["model"] == MODEL, "Wrong arm")
        check(r["answer"].strip() and r["label"] in ("C", "H", "O"), "Missing output")
        stages = [v["stage"] for v in r["calls"]]
        check(stages[r["grade_start"]] == ("taxonomy" if ds == "H" else "official"), "Wrong judge")
        check(all(s in ("admission", "schema_retry", "answer") for s in stages[:r["grade_start"]]),
              "Unexpected use of evaluation data")
        check(int(r["withheld"]) + stages.count("answer") == 1, "Missing answer call")
        out[cid] = r
    check(set(out) == set(ids), f"Missing paired outputs {ds}/{name}")
    return out


def paired(repeat=True):
    verify_locked(PRIMARY, "both")
    all_rows = []
    for ds in ARMS:
        idx = load(OUT / f"index_{ds}.json")
        runs = {name: ingest(ds, name, idx) for name in ARMS[ds]}
        registered = load(PLAN)["dev"][ds]
        dev = [r for k, r in runs[PRIMARY].items() if idx[k]["split"] == "dev"]
        check(registered["digest"] == digest("\n".join(sorted(
            r["case"] + r["prompt_hash"] + r["label"] for r in dev))), "Pilot changed")
        for cid, meta in idx.items():
            result = runs[PRIMARY][cid]
            info = result["decision"]
            rev = info.get("review")
            item = dict(pool=ds, case=cid, cluster=meta["group"], split=meta["split"], kind=meta["kind"],
                        complete=int(meta["complete"]), unanswerable=int(meta["unanswerable"]),
                        direct=meta["direct"], old=meta["old"])
            for key in ("calibrated", "no_admission", "light", "joint", "bounded"):
                item[key] = runs[key][cid]["label"] if key in runs else ""
            item.update(route=info["route"], veto=int(result["withheld"]),
                        review=rev["status"] if rev else "not_run",
                        invalid_ids=rev["invalid"] if rev else 0, before_units=info["seen"],
                        after_units=0 if result["withheld"] else info["admitted"])
            if ds == "L" and not result["withheld"]:
                check(runs["joint"][cid]["answer"] == result["answer"] and
                      runs["joint"][cid]["label"] == result["label"], "Nontriggered arm mismatch")
            if repeat:
                second = load(REPEAT / ds / (cid.split(":")[-1] + ".json"))
                check(second["case"] == cid and second["hashes"]["calibrated"] == digest(result["answer"]),
                      "Regraded a different answer")
                item.update(repeat_direct=second["direct"], repeat_calibrated=second["calibrated"])
            all_rows.append(item)
    return all_rows


def dev_table(full):
    table = []
    for ds in ARMS:
        cohort = [r for r in full if r["pool"] == ds and r["split"] == "dev"]
        ids = {r["case"] for r in cohort}
        for arm in ("direct", "old", *DEV_NAMES):
            if arm in ("direct", "old"):
                y = [dict(r, arm=r[arm]) for r in cohort]
            elif (RUNS / arm / ds).is_dir():
                data = ingest(ds, arm, ids, dev_only=True)
                y = [dict(r, arm=data[r["case"]]["label"]) for r in cohort]
            else:
                continue
            result = compare(y, b="arm", ci=False)
            scores = result["after"]
            table.append(dict(pool=ds, arm=arm, n=len(y), C=scores["C"], H=scores["H"], O=scores["O"],
                              reduction_pct=result["relative_reduction_pct"], cost_2H_plus_O=2*scores["H"]+scores["O"]))
    return table


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--before-repeat", action="store_true")
    cfg = p.parse_args()
    table = paired(repeat=not cfg.before_repeat)
    summary = analyze(table)
    if not cfg.before_repeat:
        write_csv(OUT / "paired.csv", table)
        write_csv(OUT / "development.csv", dev_table(table))
        save(OUT / "summary.json", summary)
    for ds, block in summary.items():
        for key in ("all", "check", "complete", "no_admission", "vs_no_admission", "repeat"):
            if key not in block:
                continue
            obj = block[key]
            print(ds, key, [obj["after"][label] for label in "CHO"], obj["relative_reduction_pct"],
                  obj["paired95"]["relative_reduction_pct"], obj["paired95"]["C_diff_pp"])
        print("fallback", block["review_fallbacks"], "veto", block["veto"])


if __name__ == "__main__":
    main()
