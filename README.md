# India Wikipedia BPE Tokenizer Widget — Constrained Greedy v4 int-dict

[ Work in Progress ] 

This is the optimized implementation of the India Wikipedia tokenizer-fertility widget.

## What this version adds

This version keeps the same external tokenizer format and scoring logic, but the BPE training backend is faster and more memory-efficient:

- Each language corpus is deduplicated into a word-frequency dictionary: `unique whitespace word -> count`.
- Each word is represented internally as a tuple of integer symbol IDs: `tuple[int, ...]`, not `tuple[str, ...]`.
- BPE pairs are represented as integer pairs: `tuple[int, int]`.
- Merge rules and vocabulary are still exported as readable string tokens in `public/data/tokenizer.json`.

The tokenizer design remains:

- English, Hindi, Telugu, Kannada Wikipedia India pages.
- One shared 10,000-token BPE vocabulary including 4 special tokens.
- Grapheme / akshara-like initial units.
- Objective-guided constrained greedy merge selection.
- English constraint: `English X <= 1.2`.
- Score: `1000 / (max(X1..X4) - min(X1..X4))`.

## Run locally

From this folder:

```bash
python scripts/build_data.py --out public/data --optimizer adaptive_minimax
python scripts/compare_tokenizers.py
python -m http.server 5173 --directory public
```

## Compare tokenizers

After building the cleaned corpus, compare the custom BPE tokenizer with the workspace-level
Llama and Gemma tokenizer JSON files plus tiktoken's `o200k_base` encoding:

```bash
pip install -r requirements.txt
python scripts/compare_tokenizers.py
```

The utility writes `public/data/tokenizer-comparison/comparison.json` and
`public/data/tokenizer-comparison/comparison.csv`. Each language/tokenizer row includes full-page
token count, fertility (`tokens / whitespace word units`), and explicit UNK reporting where the
tokenizer supports an UNK token. Llama BOS/EOS post-processing is excluded from the page count.

## Adaptive Optimizer

The default `adaptive_minimax` strategy first applies shared BPE merges until English reaches
`X <= 1.2`. It then stops scoring merges for English and repeatedly targets the currently
highest-fertility language among Hindi, Telugu, and Kannada. This lets allocation move between
Hindi and Telugu as their fertility changes. To train and compare the adaptive, legacy
constrained-greedy, and quota-search baselines, add `--compare-baselines`; the eligible model
with the lowest maximum fertility is selected.

To rebuild from the checked-in cleaned pages without fetching Wikipedia again:

```bash
python scripts/build_data.py --out public/data --reuse-corpus-dir public/data/corpus
python scripts/compare_tokenizers.py
```

Open:

```text
http://localhost:5173/
```

Tokenizer JSON download URL locally:

```text
http://localhost:5173/data/tokenizer.json
```

## Manual Netlify deploy

1. Run the build script locally:

```bash
python scripts/build_data.py --out public/data
```

2. Upload the entire `public` folder to Netlify.

Your final submission links will be:

```text
Widget URL:
https://YOUR-SITE.netlify.app/

Tokenizer.json download URL:
https://YOUR-SITE.netlify.app/data/tokenizer.json
```

## GitHub + Netlify deploy

Build command:

```text
python3 scripts/build_data.py --out public/data
```

Publish directory:

```text
public
```
