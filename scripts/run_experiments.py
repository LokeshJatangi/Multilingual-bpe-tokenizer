#!/usr/bin/env python3
"""Run resumable full-corpus 10k tokenizer experiments with per-run logs.

Every run uses the complete rendered Wikipedia corpus already captured in the
seed experiment.  No train/eval split or held-out corpus is created.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import sys
import traceback
from datetime import UTC, datetime
from pathlib import Path

from build_data import build_data
from compare_tokenizers import (
    load_custom_bpe,
    load_huggingface_tokenizer,
    load_tiktoken,
    comparison_rows,
    write_reports,
)


PROJECT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_ROOT = PROJECT_DIR / "experiments" / "full_rendered_wikipedia_10k"
DEFAULT_CORPUS = PROJECT_DIR / "experiments" / "2026-07-10-rendered-article" / "adaptive_minimax" / "corpus"
DEFAULT_LLAMA_TOKENIZER = PROJECT_DIR.parent / "tokenizer_llama.json"
DEFAULT_GEMMA_TOKENIZER = PROJECT_DIR.parent / "tokenizer_gemma_4-e4b.json"

# Names from the original constrained-greedy experiment family.  Each is run
# independently so its tokenizer, metrics, and complete console log are saved.
CONSTRAINED_CONFIGS = [
    "balanced_constraint", "fairness_heavy", "english_constraint_strong",
    "moderate_english_26", "moderate_english_28", "moderate_english_30_fair",
    "fair_first_rescue_4500", "fair_first_rescue_5500", "fair_first_rescue_6500", "fair_first_rescue_7000",
    "targeted_rescue_3000_b60", "targeted_rescue_3200_b70", "targeted_rescue_3500_b70",
    "targeted_rescue_3500_b90", "targeted_rescue_3800_b90", "targeted_rescue_4000_b100",
    "targeted_rescue_4200_b120", "targeted_rescue_4500_b140", "strong_late_rescue_2500_b90",
    "strong_late_rescue_3000_b110", "strong_late_rescue_3500_b130",
]
SENTENCE_STAGE_CONFIGS = {
    # Preserve the strongest prefix of the prior balanced word-BPE model, then
    # replace its tail with sentence-internal (cross-whitespace) merges.
    "balanced_sentence_stage_6000": {"seed_experiment": "balanced_constraint", "retained_stage1_merges": 6000},
}


def now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def run_one(root: Path, corpus_dir: Path, experiment: str, overwrite: bool, score_metric: str = "whitespace_word") -> dict[str, object]:
    stage1_tokenizer = None
    retained_stage1_merges = 6_000
    if experiment == "adaptive_minimax":
        optimizer, names = "adaptive_minimax", None
    elif experiment in SENTENCE_STAGE_CONFIGS:
        optimizer, names = "sentence_stage", None
        config = SENTENCE_STAGE_CONFIGS[experiment]
        stage1_tokenizer = root / str(config["seed_experiment"]) / "tokenizer.json"
        retained_stage1_merges = int(config["retained_stage1_merges"])
        if not stage1_tokenizer.is_file():
            raise RuntimeError(f"Sentence-stage seed tokenizer is missing: {stage1_tokenizer}")
    elif experiment in CONSTRAINED_CONFIGS:
        optimizer, names = "constrained_greedy", [experiment]
    else:
        raise ValueError(f"Unknown experiment: {experiment}")

    out = root / experiment
    log_path = out / "run.log"
    metrics_path = out / "metrics.json"
    if metrics_path.exists() and not overwrite:
        return {"experiment": experiment, "status": "skipped_existing", "output_dir": str(out)}

    out.mkdir(parents=True, exist_ok=True)
    with log_path.open("w", encoding="utf-8") as log, contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
        print(f"started_at_utc={now()}")
        print("corpus=complete rendered Wikipedia article corpus; no held-out split")
        print(f"optimizer={optimizer}")
        print(f"score_metric={score_metric}")
        print(f"constrained_configs={names}")
        if stage1_tokenizer is not None:
            print(f"stage1_tokenizer={stage1_tokenizer}")
            print(f"retained_stage1_merges={retained_stage1_merges}")
        try:
            metrics = build_data(
                out,
                vocab_size=10_000,
                optimizer=optimizer,
                reuse_corpus_dir=corpus_dir,
                corpus_mode="rendered_article",
                constrained_config_names=names,
                stage1_tokenizer=stage1_tokenizer,
                retained_stage1_merges=retained_stage1_merges,
                score_metric=score_metric,
            )
            adapters = [
                load_custom_bpe(out / "tokenizer.json"),
                load_huggingface_tokenizer("llama", DEFAULT_LLAMA_TOKENIZER),
                load_huggingface_tokenizer("gemma", DEFAULT_GEMMA_TOKENIZER),
                load_tiktoken(),
            ]
            rows = comparison_rows(out / "corpus", adapters)
            write_reports(
                out / "tokenizer-comparison",
                rows,
                {
                    "corpus_dir": out / "corpus",
                    "custom_tokenizer": out / "tokenizer.json",
                    "llama_tokenizer": DEFAULT_LLAMA_TOKENIZER,
                    "gemma_tokenizer": DEFAULT_GEMMA_TOKENIZER,
                    "tiktoken_encoding": Path("o200k_base"),
                },
            )
            print(f"comparison_report={out / 'tokenizer-comparison' / 'comparison.json'}")
            print(json.dumps(metrics["summary"], ensure_ascii=False, indent=2))
            print(f"completed_at_utc={now()}")
        except Exception:
            traceback.print_exc()
            raise
    return {"experiment": experiment, "status": "completed", "output_dir": str(out)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--corpus-dir", type=Path, default=DEFAULT_CORPUS)
    parser.add_argument("--experiment", choices=["all", "adaptive_minimax", *CONSTRAINED_CONFIGS, *SENTENCE_STAGE_CONFIGS], default="all")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--score-metric", choices=["whitespace_word", "faithful_unit"], default="whitespace_word")
    args = parser.parse_args()
    experiments = ["adaptive_minimax", *CONSTRAINED_CONFIGS, *SENTENCE_STAGE_CONFIGS] if args.experiment == "all" else [args.experiment]
    args.root.mkdir(parents=True, exist_ok=True)
    results = []
    for experiment in experiments:
        results.append(run_one(args.root, args.corpus_dir, experiment, args.overwrite, args.score_metric))
        (args.root / "manifest.json").write_text(
            json.dumps({"updated_at_utc": now(), "vocab_size": 10_000, "corpus": str(args.corpus_dir), "results": results}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
