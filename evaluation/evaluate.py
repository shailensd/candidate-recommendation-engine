"""Score ranking methods against the labeled dataset.

Usage:  python -m evaluation.evaluate [--method NAME] [--split dev|test|all] [--per-job]
"""
import argparse
import csv
import re
from pathlib import Path

from evaluation.methods import METHODS
from evaluation.metrics import ndcg_at_k, precision_at_k, reciprocal_rank

DATA = Path(__file__).parent / "data"
METRICS = {"P@5": precision_at_k, "MRR": reciprocal_rank, "NDCG@10": ndcg_at_k}


def read_blocks(path):
    """Parse '=== id [split]' delimited text into {id: (split, text)}."""
    parts = re.split(r"^=== *(\S+) *(\S*) *$", path.read_text(), flags=re.M)
    blocks = {}
    for block_id, split, text in zip(parts[1::3], parts[2::3], parts[3::3]):
        if block_id in blocks:
            raise ValueError(f"Duplicate id {block_id} in {path.name}")
        blocks[block_id] = (split, text.strip())
    return blocks


def load_dataset():
    jobs = read_blocks(DATA / "jobs.txt")
    resumes = {k: text for k, (_, text) in read_blocks(DATA / "resumes.txt").items()}
    labels = {job_id: {} for job_id in jobs}
    with open(DATA / "labels.csv", newline="") as f:
        for row in csv.DictReader(f):
            job_id, resume_id, grade = row["job_id"], row["resume_id"], int(row["relevance"])
            if job_id not in jobs or resume_id not in resumes or grade not in (0, 1, 2):
                raise ValueError(f"Bad label row: {row}")
            labels[job_id][resume_id] = grade
    unlabeled = [j for j, grades in labels.items() if not grades]
    if unlabeled:
        raise ValueError(f"Jobs with no labels: {', '.join(unlabeled)}")
    return jobs, resumes, labels


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--method", choices=METHODS, action="append", help="default: all")
    parser.add_argument("--split", choices=["dev", "test", "all"], default="dev")
    parser.add_argument("--per-job", action="store_true", help="show scores and top 5 for each job")
    args = parser.parse_args()

    jobs, resumes, labels = load_dataset()
    selected = {j: text for j, (split, text) in jobs.items() if args.split in (split, "all")}
    if not selected:
        parser.error(f"No jobs in split '{args.split}'")
    ids = list(resumes)

    print(f"Split: {args.split} | {len(selected)} jobs, {len(ids)} resumes\n")
    rows, details = [], []
    for name in args.method or METHODS:
        totals = dict.fromkeys(METRICS, 0.0)
        for job_id, job_text in selected.items():
            scores = METHODS[name](job_text, [resumes[i] for i in ids])
            ranked = [i for _, i in sorted(zip(scores, ids), key=lambda p: -p[0])]
            values = {m: fn(ranked, labels[job_id]) for m, fn in METRICS.items()}
            for m in METRICS:
                totals[m] += values[m]
            top = " ".join(f"{i}({labels[job_id].get(i, 0)})" for i in ranked[:5])
            summary = "  ".join(f"{m}={v:.2f}" for m, v in values.items())
            details.append(f"{name:8} {job_id:14} {summary}\n         top 5: {top}")
        rows.append((name, [totals[m] / len(selected) for m in METRICS]))

    if args.per_job:
        print("\n".join(details), "\n")
    print("| Method | " + " | ".join(METRICS) + " |")
    print("|---" * (len(METRICS) + 1) + "|")
    for name, values in rows:
        print(f"| {name} | " + " | ".join(f"{v:.2f}" for v in values) + " |")


if __name__ == "__main__":
    main()
