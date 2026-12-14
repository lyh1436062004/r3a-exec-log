"""Lock policies before the first evaluation outside the development groups."""
from __future__ import annotations
from datetime import datetime, timezone

from frozen import OUT, HERE, LEGACY, ROOT, POOLS, MODEL, EXPECTED, digest, filehash, load, lock, check, totals

FILES = ("controller.py", "scoped.py", "license.py", "admission.py", "control.py", "gate.py",
         "run_gate.py", "flash.py", "frozen.py", "freeze.py")
DEPS = ("e1_memos_oracle_common.py", "22_judge.py", "a2_stage0_adapter.py", "a2_schema.py",
        "a2_stage1_estimator.py", "a2_stage2_decision.py")
PLAN = OUT / "locked_plan.json"
ALLOWED = {"calibrated": "HL", "no_admission": "HL", "joint": "L", "bounded": "L", "light": "H"}


def configuration():
    return {
        "primary": "calibrated", "allowed": ALLOWED, "model": MODEL,
        "control": "no_admission fixes the question-driven answer style and source view, removes "
                   "priority, review, confidence-based restrictions and veto together",
        "sensitivity": "joint disables the count veto, bounded extends it to all weak open enumerations. "
                       "light on H uses the stricter fact and original application prompts.",
        "selection": "Among candidates passing both development targets without losing net correct, "
                     "prefer low 2H+O, with an error margin below the limit. Count veto only for "
                     "open enumeration, sufficiency < 0.5, strength <= 2, scope missing, <3 sessions. "
                     "For facts, request support review and use stricter instructions when a key "
                     "attribute is missing. No hard veto for MemOS.",
        "labels": {"H": {"direct": [1386, 492, 155], "old": [1427, 426, 180]},
                   "L": {"direct": [375, 83, 42], "old": [353, 63, 84]}},
        "input_sha256": {k: v[1] for k, v in POOLS.items()},
        "code_sha256_lf": {p.name: digest(p.read_text(encoding="utf8")) for p in
                           [*(HERE / n for n in FILES), *(LEGACY / n for n in DEPS),
                            ROOT / "github/HaluMem/eval/prompts.py"]},
        "index_sha256": {d: filehash(OUT / f"index_{d}.json") for d in POOLS},
        "protocol_sha256": filehash(OUT / "PROTOCOL.md"),
    }


def verify_locked(name, ds):
    plan = load(PLAN)
    check(plan["config"] == configuration(), "Policy changes require a separate explicit exploratory run")
    check(name in ALLOWED and set("HL" if ds == "both" else ds) <= set(ALLOWED[name]), "Unregistered arm")


def freeze():
    if PLAN.exists():
        verify_locked("calibrated", "both")
        print("Already locked", load(PLAN)["utc"])
        return
    dev = {}
    for ds in POOLS:
        idx = load(OUT / f"index_{ds}.json")
        for directory in (OUT / "local/runs").glob(f"*/{ds}"):
            for p in directory.glob("*.json"):
                row = load(p)
                check(idx[row["case"]]["split"] == "dev", "Held-out results already exist")
        data = [load(p) for p in (OUT / "local/runs/calibrated" / ds).glob("*.json")]
        check(len(data) == EXPECTED[ds][3] == len(set(r["case"] for r in data)), "Incomplete pilot")
        check(totals(data, "label") == ((376, 52, 46) if ds == "H" else (110, 5, 13)),
              "Development decision changed")
        dev[ds] = {"counts_CHO": list(totals(data, "label")), "n": len(data),
                   "digest": digest("\n".join(sorted(r["case"] + r["prompt_hash"] + r["label"] for r in data)))}
    state = {"config": configuration(), "dev": dev, "utc": datetime.now(timezone.utc).isoformat()}
    lock(PLAN, state)
    verify_locked("calibrated", "both")
    print("Locked", state["utc"], filehash(PLAN))


if __name__ == "__main__":
    freeze()
