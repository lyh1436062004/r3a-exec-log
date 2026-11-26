"""Summarize repeated question groups in the MemOS supported pool (read-only)."""
import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path


def summarize(pool):
    question_groups = defaultdict(list)
    counts = Counter()
    users = set()
    case_ids = set()
    with pool.open(encoding="utf-8-sig") as rows:
        for line in rows:
            row = json.loads(line)
            case_id = row["case_id"]
            if case_id in case_ids:
                raise ValueError(f"Duplicate case ID: {case_id}")
            case_ids.add(case_id)
            dataset = row["dataset"]
            counts[dataset] += 1
            users.add(row["uuid"])
            key = (row["uuid"], row["question"], row["gold_answer"])
            # Mirrors a2_calibrate.calibration_split without loading experiment dependencies.
            split = int(hashlib.sha256(case_id.encode()).hexdigest()[:8], 16) % 2
            question_groups[key].append((dataset, split))
    return {
        "cases": len(case_ids),
        "records_by_length": dict(counts),
        "unique_user_uuids": len(users),
        "exact_uuid_question_gold_groups": len(question_groups),
        "groups_in_both_lengths": sum(
            len({length for length, split in group}) > 1 for group in question_groups.values()
        ),
        "groups_on_both_sides_of_historical_split": sum(
            len({split for length, split in group}) > 1 for group in question_groups.values()
        ),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pool", type=Path)
    print(json.dumps(summarize(parser.parse_args().pool), indent=2))
