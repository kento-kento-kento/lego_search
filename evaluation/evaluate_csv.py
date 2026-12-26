"""Summarize trial-level CSV data exported from the experiment log.

Expected columns:
trial_id,method,ranked_pile_indices,target_pile_indices,predicted_area_mm2,total_area_mm2
The two index columns use semicolon-separated integer values, e.g. 2;4.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

from evaluation.metrics import (
    area_reduction_ratio,
    reciprocal_rank,
    target_pile_recall_at_k,
)


def parse_indices(value: str) -> list[int]:
    return [int(item) for item in value.split(";") if item.strip()]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("csv_path", type=Path)
    parser.add_argument("--k", type=int, default=3)
    args = parser.parse_args()

    rows = []
    with args.csv_path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            ranked = parse_indices(row["ranked_pile_indices"])
            targets = set(parse_indices(row["target_pile_indices"]))
            rows.append({
                "method": row["method"],
                "recall_at_k": target_pile_recall_at_k(ranked, targets, args.k),
                "reciprocal_rank": reciprocal_rank(ranked, targets),
                "area_reduction": area_reduction_ratio(
                    float(row["predicted_area_mm2"]), float(row["total_area_mm2"])
                ),
            })

    methods = sorted({row["method"] for row in rows})
    print(f"Trials: {len(rows)} | K={args.k}")
    for method in methods:
        subset = [row for row in rows if row["method"] == method]
        count = len(subset)
        print(f"\n[{method}] n={count}")
        for key in ("recall_at_k", "reciprocal_rank", "area_reduction"):
            mean = sum(row[key] for row in subset) / max(1, count)
            print(f"{key}: {mean:.3f}")


if __name__ == "__main__":
    main()
