# Session Notes

## Repository and Environment

- Git repository initialized at `/home/kakashi/ERA_v5` on branch `master`; no commit has been created.
- Python dependencies are installed in `india-bpe-tokenizer-widget-constrained-v4-intdict/.venv`.
- `tiktoken` is installed and its `o200k_base` vocabulary has been downloaded into the local cache.

## Tokenizer Comparison Utility

- `scripts/compare_tokenizers.py` compares the custom BPE, local Llama JSON tokenizer, local Gemma JSON tokenizer, and tiktoken `o200k_base` on the four cleaned corpus pages.
- It writes `public/data/tokenizer-comparison/comparison.json` and `comparison.csv`.
- Each row reports token count, whitespace-word fertility, UNK support, UNK count, and whether an UNK token was emitted.
- Llama special-token insertion is disabled for fair raw page counts. Gemma and the custom BPE emitted no UNK token on the current four cleaned pages. Llama and `o200k_base` do not expose an explicit UNK token.

## Adaptive BPE Optimizer

- `scripts/build_data.py` now defaults to `--optimizer adaptive_minimax`.
- Phase 1: merges target English until `English X <= 1.2`.
- Phase 2: English is excluded from merge scoring; each next merge targets the current highest-fertility language among Hindi, Telugu, and Kannada. This can alternate between languages as their X values cross.
- Final candidate ranking is: English constraint pass, lowest maximum X, lowest fertility gap, then closeness of English X to `1.2`.
- Legacy constrained-greedy and quota search remain selectable with `--optimizer`; `--compare-baselines` trains all strategies and chooses the lowest valid maximum X.

## Measured Result on Existing Cleaned Corpus

Direct adaptive optimization against `public/data/corpus` produced:

| Language | Fertility X |
| --- | ---: |
| English | 1.19994 |
| Hindi | 1.91934 |
| Telugu | 1.91940 |
| Kannada | 1.91906 |

- English locked at merge `5802`.
- Worst fertility improved from the prior custom BPE result of `1.9500` to `1.9194`.
- The optimizer recorded dynamic target switching among Telugu, Kannada, and Hindi after the English lock.

## Regenerate Published Data

Use the existing cleaned pages rather than refetching Wikipedia:

```bash
cd india-bpe-tokenizer-widget-constrained-v4-intdict
.venv/bin/python scripts/build_data.py --out public/data --reuse-corpus-dir public/data/corpus
.venv/bin/python scripts/compare_tokenizers.py
```

The first command regenerates the custom tokenizer and widget metrics. The second refreshes the four-tokenizer JSON and CSV comparison report.

## Netlify Deployment

- Production widget: https://india-bpe-adaptive-widget.netlify.app/
- Production tokenizer JSON: https://india-bpe-adaptive-widget.netlify.app/data/tokenizer.json
- Production comparison report: https://india-bpe-adaptive-widget.netlify.app/data/tokenizer-comparison/comparison.json
- Netlify site ID: `bd4b349a-be31-4bf8-ac42-0a0210318204`
- Verified production deploy ID: `6a512b5f9c9d89072212dfde`
- The previous site, https://splendid-kelpie-eabfc6.netlify.app/, was verified unchanged and continues to serve the legacy tokenizer build.
