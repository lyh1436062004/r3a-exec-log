"""Reproduce the main results from paired.csv only. Requires Python 3.10+ and NumPy."""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import numpy as np

SEED = 4624
DRAWS = 20_000
ORDER = "CHO"


def percent(n, d):
    return None if not d else round(100 * n / d, 6)


def stats(rows, k):
    if not rows or any(r[k] not in ("C", "H", "O") for r in rows):
        raise ValueError("A complete nonempty cohort is required")
    n = len(rows)
    c, h, o = (sum(r[k] == x for r in rows) for x in ORDER)
    return dict(n=n, C=c, H=h, O=o, correct_pct=percent(c, n), hallucination_pct=percent(h, n),
                omission_pct=percent(o, n), non_omission_pct=percent(c+h, n),
                H_among_non_omissions_pct=percent(h, h+c))


def interval(rows, a, b):
    """Resample whole groups with replacement. Compute H reduction from paired totals in each draw."""
    groups = defaultdict(lambda: [0] * 5)
    for r in rows:
        g = groups[r["cluster"]]
        g[0] += 1
        g[1] += r[a] == "H"
        g[2] += r[b] == "H"
        g[3] += (r[b] == "C") - (r[a] == "C")
        g[4] += (r[b] == "O") - (r[a] == "O")
    data = np.array([groups[k] for k in sorted(groups)], dtype=np.int64)
    rng = np.random.default_rng(SEED)
    # A chunked implementation keeps peak memory bounded on laptops.
    draws = np.vstack([data[rng.integers(0, len(data), (min(500, DRAWS-i), len(data)))].sum(axis=1)
                       for i in range(0, DRAWS, 500)])
    n, x, y, dc, do = draws.T
    def bounds(x):
        return np.round(np.percentile(x, [2.5, 97.5]), 6).tolist() if len(x) else None
    nonzero = x > 0
    return dict(groups=len(data), draws=DRAWS, zero_denominator=int((~nonzero).sum()),
                relative_reduction_pct=bounds(100*(x[nonzero] - y[nonzero])/x[nonzero]),
                H_diff_pp=bounds(100*(y-x)/n), C_diff_pp=bounds(100*dc/n), O_diff_pp=bounds(100*do/n))


def compare(rows, a="direct", b="calibrated", ci=True):
    x, y = stats(rows, a), stats(rows, b)
    if len({r["case"] for r in rows}) != len(rows):
        raise ValueError("Cases must pair one-to-one")
    matrix = Counter(r[a] + r[b] for r in rows)
    diff = {l: y[l]-x[l] for l in ORDER}
    return dict(ref=a, arm=b, before=x, after=y,
                relative_reduction_pct=percent(-diff["H"], x["H"]),
                meets_40=bool(x["H"] and y["H"]*5 <= x["H"]*3), H_max=(x["H"]*3)//5,
                diff=diff, diff_pp={l: percent(n, len(rows)) for l, n in diff.items()},
                transitions={i+j: matrix[i+j] for i in ORDER for j in ORDER},
                paired95=interval(rows, a, b) if ci else None)


def is_true(value):
    return str(value) in ("True", "1")


def analyze(rows):
    result = {}
    for ds, expected, dev, complete in (("H", 2033, 474, 1368), ("L", 500, 128, 439)):
        data = [r for r in rows if r["pool"] == ds]
        subsets = {"all": data, "dev": [r for r in data if r["split"] == "dev"],
                   "check": [r for r in data if r["split"] == "check"],
                   "complete": [r for r in data if is_true(r["complete"])],
                   "incomplete": [r for r in data if not is_true(r["complete"])]}
        if [len(t) for t in subsets.values()] != [expected, dev, expected-dev, complete, expected-complete]:
            raise ValueError("Invalid frozen population")
        if {r["cluster"] for r in subsets["dev"]} & {r["cluster"] for r in subsets["check"]}:
            raise ValueError("Cluster overlap")
        block = {key: compare(value) for key, value in subsets.items()}
        block["old"] = compare(data, b="old")
        block["vs_old"] = compare(data, a="old")
        block["no_admission"] = compare(data, b="no_admission")
        block["vs_no_admission"] = compare(data, a="no_admission")
        block["vs_no_admission_check"] = compare(subsets["check"], a="no_admission")
        block["sensitivity"] = {name: compare(data, b=name)
                                for name in (["light"] if ds == "H" else ["joint", "bounded"])}
        block["by_type"] = {kind: compare([r for r in data if r["kind"] == kind], ci=False)
                            for kind in sorted({r["kind"] for r in data})}
        block["by_route"] = {kind: compare([r for r in data if r["route"] == kind], ci=False)
                             for kind in sorted({r["route"] for r in data})}
        block["veto"] = sum(is_true(r["veto"]) for r in data)
        block["review_fallbacks"] = sum(r["review"] == "unavailable" for r in data)
        if ds == "L":
            for flag in (False, True):
                part = [r for r in data if is_true(r["unanswerable"]) == flag]
                block["unanswerable" if flag else "answerable"] = compare(part, ci=False)
            block["veto_effect"] = compare(data, a="joint")
            block["veto_only"] = compare([r for r in data if is_true(r["veto"])], a="joint", ci=False)
        if all(r.get("repeat_direct") and r.get("repeat_calibrated") for r in data):
            block["repeat"] = compare(data, "repeat_direct", "repeat_calibrated")
            block["repeat_check"] = compare(subsets["check"], "repeat_direct", "repeat_calibrated")
            block["repeat_agreement"] = {name: sum(r[name] == r["repeat_" + name] for r in data)
                                         for name in ("direct", "calibrated")}
        result[ds] = block
    if len(rows) != 2533:
        raise ValueError("Unexpected record count")
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("csv", type=Path)
    p.add_argument("summary", type=Path)
    cfg = p.parse_args()
    with cfg.csv.open(encoding="utf-8-sig", newline="") as f:
        table = list(csv.DictReader(f))
    summary = analyze(table)
    cfg.summary.write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                           encoding="utf8")
    for ds, data in summary.items():
        print(ds, "relative reduction", data["all"]["relative_reduction_pct"], data["all"]["paired95"])


if __name__ == "__main__":
    main()
