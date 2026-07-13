# Repository Guide

## Purpose

This repository builds a browser widget and `tokenizer.json` for a shared BPE
tokenizer over the English, Hindi, Telugu, and Kannada Wikipedia articles for
India. Fertility is `BPE tokens / whitespace word units`; lower is better.

## Important constraints

- The vocabulary budget is **exactly 10,000 entries**, including the four
  special tokens in `SPECIAL_TOKENS`.
- Do not change the corpus, word-unit definition, or scoring formula to
  improve a result unless the task explicitly requests that change.
- A full vocabulary is accounted for as `4 special tokens + base grapheme
  symbols + learned BPE merges`. Only `<unused_...>` placeholders can be
  replaced without removing another learned token.
- The existing rendered-article 10k experiments use all slots: 2,384 base
  symbols, 7,612 merges, and 4 specials. They contain no unused placeholders.
  Improving English there requires changing merge allocation, not appending
  tokens beyond the budget.
- The rendered corpus is deliberately larger than the cleaned-body corpus.
  Keep results from these corpus modes separate.

## Key files

- `scripts/build_data.py`: corpus handling, BPE training, metrics, and CLI.
  The active integer-ID trainer definitions are in the later `v4 performance
  layer`; earlier same-named functions are overridden.
- `scripts/run_experiments.py`: resumable rendered-corpus experiment runner.
- `scripts/summarize_experiments.py`: writes the experiment summary CSV.
- `public/data/`: published cleaned-corpus widget artifacts.
- `experiments/full_rendered_wikipedia_10k/`: strict-10k rendered-corpus runs.

## Safe workflow

1. Reuse a checked-in corpus for reproducible work; do not fetch live pages
   when comparing allocations.
2. Write each experimental tokenizer to a new directory under `experiments/`.
3. Verify `actual_vocab_size == 10000`, inspect `merge_count` and base-symbol
   count, then compare per-language fertility.
4. Do not overwrite `public/data/` or deploy unless explicitly requested.

## Useful commands

```bash
# Rebuild the current cleaned-corpus artifact reproducibly
.venv/bin/python scripts/build_data.py --out public/data --reuse-corpus-dir public/data/corpus

# Run one strict-10k rendered-corpus configuration
.venv/bin/python scripts/run_experiments.py --experiment adaptive_minimax --overwrite

# Refresh the rendered-corpus decision CSV
.venv/bin/python scripts/summarize_experiments.py
```
