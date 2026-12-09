"""Run the offline review and score it against the pre-labeled fixture."""
import argparse
import csv
import json
import sys
from pathlib import Path
from tempfile import mkdtemp

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from dqi import Config, inspect, load_dataset
from dqi.__main__ import export
from dqi.audit import add_audit


REASONS = {
    ("duplicate", "exact_prompt_response"): "duplicate_pair",
    ("conflicting_rating", "same_pair_different_ratings"): "conflicting_rating",
    ("data_error", "range"): "out_of_range",
}


def read_rows(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def indexed_ids(rows):
    ids = [row["evaluation_id"] for row in rows]
    if any(not value for value in ids) or len(set(ids)) != len(ids):
        raise ValueError("Every evaluation_id must be nonempty and unique.")
    return ids


def compare(expected, observed):
    return {
        "true_positive": len(expected & observed),
        "false_positive": len(observed - expected),
        "false_negative": len(expected - observed),
        "unexpected": sorted(observed - expected),
        "missed": sorted(expected - observed),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, help="Write reports to a new or empty directory.")
    args = parser.parse_args()
    directory = args.output_dir or Path(mkdtemp(prefix="dqi-reviewer-audit-"))
    if directory.exists() and (not directory.is_dir() or any(directory.iterdir())):
        parser.error("Choose a new or empty output directory.")
    source = HERE / "benchmark.csv"
    dataset = load_dataset(source)
    audited = add_audit(dataset, inspect(dataset, Config.from_dict({"rating_range": [1, 5]})), {
        "prompt_field": "prompt", "response_field": "response", "duplicates": True,
        "conflicts": True, "review_thresholds": {},
    })
    export(audited, directory, source)

    ids = set(indexed_ids(read_rows(source)))
    key = read_rows(HERE / "answer_key.csv")
    if not key or set(indexed_ids(key)) != ids:
        raise ValueError("Answer key and dataset must cover the same nonempty set of IDs.")
    classes = set(REASONS.values())
    expected = {row["evaluation_id"]: set(filter(None, row["expected_labels"].split("|"))) for row in key}
    if any(labels - classes for labels in expected.values()):
        raise ValueError("Unrecognized label in the answer key.")
    observed = {}
    for record in audited.audit["review_queue"]:
        record_id = record["evaluation_id"]
        if record_id not in ids or record_id in observed:
            raise ValueError(f"Unexpected or repeated queue ID: {record_id}")
        labels = set()
        for reason in record["reasons"]:
            kind, rule = reason["kind"], reason["rule"]
            labels.add(REASONS.get((kind, rule), f"unexpected:{kind}/{rule}"))
        observed[record_id] = labels

    expected_ids = {k for k, labels in expected.items() if labels}
    queued = compare(expected_ids, set(observed))
    queued["true_negative"] = len(ids - expected_ids - set(observed))
    classes.update(label for labels in observed.values() for label in labels)
    reasons = {label: compare(
        {k for k, labels in expected.items() if label in labels},
        {k for k, labels in observed.items() if label in labels},
    ) for label in sorted(classes)}
    match = all(not x["unexpected"] and not x["missed"] for x in [queued, *reasons.values()])
    score = {"records": len(ids), "queued_records": queued, "reasons_by_record": reasons, "exact_match": match}
    (directory / "scorecard.json").write_text(json.dumps(score, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(score, indent=2))
    print(f"Output: {directory.resolve()}")
    return 0 if match else 1


if __name__ == "__main__":
    raise SystemExit(main())
