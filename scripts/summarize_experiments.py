#!/usr/bin/env python3
"""Flatten completed tokenizer experiment metrics into a decision-ready CSV."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


LANGUAGES = ("en", "hi", "te", "kn")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiments-root", type=Path, default=Path("experiments/full_rendered_wikipedia_10k"))
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    root = args.experiments_root
    out = args.out or root / "full_corpus_experiment_summary.csv"

    rows: list[dict[str, object]] = []
    for metrics_path in sorted(root.glob("*/metrics.json")):
        data = json.loads(metrics_path.read_text(encoding="utf-8"))
        summary = data.get("summary", {})
        method = data.get("method", {})
        diagnostics = data.get("optimizer_diagnostics", {})
        by_code = {record.get("code"): record for record in data.get("per_language", [])}
        row: dict[str, object] = {
            "experiment": metrics_path.parent.name,
            "metrics_path": str(metrics_path),
            "run_log_path": str(metrics_path.parent / "run.log"),
            "comparison_json_path": str(metrics_path.parent / "tokenizer-comparison" / "comparison.json"),
            "corpus_mode": method.get("corpus_mode"),
            "build_mode": data.get("build_mode"),
            "evaluation_mode": data.get("evaluation_mode"),
            "vocab_size": summary.get("actual_vocab_size"),
            "merge_count": summary.get("merge_count"),
            "optimizer_strategy": summary.get("optimization_strategy"),
            "selected_config": summary.get("selected_config"),
            "english_constraint_pass": summary.get("english_constraint_x_le_1_2"),
            "english_x": summary.get("english_x"),
            "max_x": summary.get("max_x"),
            "min_x": summary.get("min_x"),
            "delta_x": summary.get("delta_x"),
            "fairness_score": summary.get("score"),
            "score_display": summary.get("score_display"),
            "optimizer_elapsed_seconds": diagnostics.get("elapsed_seconds"),
        }
        for code in LANGUAGES:
            record = by_code.get(code, {})
            row.update({
                f"{code}_language": record.get("language"),
                f"{code}_word_units": record.get("word_units"),
                f"{code}_bpe_tokens": record.get("bpe_tokens"),
                f"{code}_fertility_x": record.get("fertility_x"),
                f"{code}_unique_word_types": record.get("unique_word_types"),
                f"{code}_unique_bpe_tokens_used": record.get("unique_bpe_tokens_used"),
                f"{code}_corpus_sha256": record.get("corpus_sha256"),
            })
        rows.append(row)

    rows.sort(key=lambda row: (
        not bool(row["english_constraint_pass"]),
        float(row["delta_x"]) if row["delta_x"] is not None else float("inf"),
        float(row["max_x"]) if row["max_x"] is not None else float("inf"),
    ))
    out.parent.mkdir(parents=True, exist_ok=True)
    fields = list(rows[0]) if rows else ["experiment"]
    with out.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {out} ({len(rows)} completed experiments)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
