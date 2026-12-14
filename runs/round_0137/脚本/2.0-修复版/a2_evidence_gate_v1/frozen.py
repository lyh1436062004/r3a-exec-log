"""Read the two immutable pools. Evaluation-only fields never enter the controller."""
from __future__ import annotations
import csv
import hashlib
import importlib
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "outputs/a2_evidence_gate_flash_v1"
LEGACY = ROOT / "脚本/longmemeval_flash_v1"
sys.path.insert(0, str(LEGACY))
import e1_memos_oracle_common as common
from a2_stage0_adapter import adapt
from a2_stage1_estimator import build_estimator_prompt, estimate_cache_key, _load_cached
from a2_stage2_decision import decide
from a2_schema import EstimateResult

judge = importlib.import_module("22_judge")
MODEL = "deepseek-flash"
HOLD = ROOT / "outputs/halumem_a2_rule_estimator_v1"
LOLD = ROOT / "outputs/longmemeval_full_external_v1"
POOLS = {
    "H": (ROOT / "outputs/a2_mvp_v1/pools/memos_pool.jsonl",
          "d7cee7d676670a3d37e82b9dd82118cc1176a86ccb3e1538079c29adfb43c6c8"),
    "L": (LOLD / "pools/longmemeval_pool.jsonl",
          "e927f1dc52baac2e0653311825afbc35facba571acf73e9f99a6cc26ab4c6e40")
}
SEED = 4624
LABELS = {"correct": "C", "hallucination": "H", "omission": "O"}
EXPECTED = {"H": ((1386, 492, 155), (1427, 426, 180), 20, 474),
            "L": ((375, 83, 42), (353, 63, 84), 471, 128)}
SPLIT = {"H": 5, "L": 118}


def digest(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def filehash(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save(path, obj):
    path.parent.mkdir(exist_ok=True, parents=True)
    temp = path.with_suffix(f".{os.getpid()}.tmp")
    temp.write_text(json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
                    encoding="utf-8")
    temp.replace(path)


def check(test, msg):
    if not test:
        raise ValueError(msg)


def lock(path, obj):
    if path.exists():
        check(load(path) == obj, f"Changed inputs or plan at {path}")
    else:
        save(path, obj)


def group(ds, row):
    return row["uuid"] if ds == "H" else re.sub(r"_abs$", "", row["original_question_id"])


def dev_groups(ds, rows):
    keys = {group(ds, r) for r in rows}
    check(len(keys) == EXPECTED[ds][2], "Unexpected group count")
    return set(sorted(keys, key=lambda k: digest(f"{SEED}/{k}"))[:SPLIT[ds]])


def supported(r):
    # This filter is for the secondary table only.
    refs = r["support_evidence_results"]
    ids = {f"m{i+1}" for i in range(len(r["raw_memories"]))}
    check(len(refs) == len(r["gold_evidence"]), "Support annotations differ in length")
    return bool(refs) and all(item["status"] == "supported" and item["best_memory_ids"]
                              and set(item["best_memory_ids"]) <= ids for item in refs)


def read_rows(ds):
    path, sha = POOLS[ds]
    check(filehash(path) == sha, "Incorrect frozen pool")
    with path.open(encoding="utf-8") as f:
        rows = [r for r in map(json.loads, f) if ds == "L" or r["run_id"] == "memos_medium"]
    check(len({r["case_id"] for r in rows}) == len(rows) == sum(EXPECTED[ds][0]), "Cohort mismatch")
    return rows


def totals(rows, field):
    counts = Counter(r[field] for r in rows)
    return tuple(counts[k] for k in "CHO")


def index(ds, rows):
    dev = dev_groups(ds, rows)
    if ds == "H":
        pairs = load(HOLD / "paired_cases.json")
    else:
        with (LOLD / "analysis/fixed_paired.csv").open(encoding="utf-8-sig") as f:
            pairs = list(csv.DictReader(f))
    frozen = {r["case_id"]: r for r in pairs}
    check(len(pairs) == len(frozen) == len(rows), "Missing or duplicate labels")
    result = {}
    for r in rows:
        cid = r["case_id"]
        old = frozen[cid]
        if ds == "H":
            b, a = old["baseline"], old["flash_A2"]
            all_ref = supported(r)
        else:
            check(r["original_question_id"] == old["question_id"], "Question mismatch")
            check(len(r["raw_memories"]) == 20, "Missing sessions")
            b, a = LABELS[old["B0"]], LABELS[old["A2-nogate"]]
            all_ref = r["all_answer_sessions_retrieved"]
        g = group(ds, r)
        result[cid] = dict(case=cid, pool=ds, group=digest(g)[:16], split="dev" if g in dev else "check",
                           direct=b, old=a, complete=bool(all_ref), kind=r["question_type"],
                           unanswerable=ds == "L" and "_abs" in r["original_question_id"])
    data = list(result.values())
    check((totals(data, "direct"), totals(data, "old")) == EXPECTED[ds][:2], "Reference labels changed")
    check(sum(r["split"] == "dev" for r in data) == EXPECTED[ds][3], "Incorrect split size")
    full = [r for r in data if r["complete"]]
    if ds == "H":
        check(totals(full, "direct") == (1039, 265, 64) and totals(full, "old") == (1060, 229, 79),
              "Unsupported full-evidence subset")
    else:
        check(len(full) == 439 and sum(r["unanswerable"] for r in data) == 30, "Wrong LME cohort")
    lock(OUT / f"index_{ds}.json", result)
    return result


def features(ds, row):
    """Reconstruct original A2 decisions using a verified, aligned Flash cache."""
    cid = row["case_id"]
    raw = row["raw_memories"]
    kind = "memos" if ds == "H" else "longmemeval"
    records = adapt(raw, kind)
    q = row["question"]
    if ds == "H":
        cached = load(HOLD / "estimates" / f"{row['line_no']:04d}.json")
        check(cached["case_id"] == cid and cached["prompt_sha256"] == digest(build_estimator_prompt(q, records)),
              "Wrong MemOS estimate")
        check(any(e.get("model") == MODEL and e.get("ok") for e in cached["events"]), "Missing Flash estimate")
        est = EstimateResult.from_dict(cached["estimate"])
    else:
        path = LOLD / "estimates/longmemeval" / (quote(cid, safe="") + ".json")
        cached = load(path)
        check(cached["case_id"] == cid and cached["model"] == MODEL, "Wrong session estimate")
        est = _load_cached(path, estimate_cache_key(q, records, MODEL), records)
    check(est is not None and not est.failed and len(raw) == len(records) == len(est.memories),
          "Unusable frozen estimate " + cid)
    actions = {d.id: d.action.value for d in decide(q, records, est)}
    clean = []
    for j, m in enumerate(raw, 1):
        mid = f"m{j}"
        keys = ("content", "event_time") if ds == "L" else (
            "memory_key", "memory_value", "preference", "preference_type", "reasoning")
        clean.append(dict(id=mid, action=actions[mid], **{k: m[k] for k in keys if k in m}))
    return dict(question=q, records=clean, conflict=est.premise_conflict,
                sufficiency=est.sufficiency, risk=est.risk)


if __name__ == "__main__":
    for tag in POOLS:
        cohort = read_rows(tag)
        groups = index(tag, cohort)
        print(tag, "index", len(cohort), Counter(x["split"] for x in groups.values()), flush=True)
        stats = Counter()
        for row in cohort:
            inputs = features(tag, row)
            stats.update(m["action"] for m in inputs["records"])
        print(tag, "verified", stats, flush=True)
        del cohort, row
