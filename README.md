# India Wikipedia faithful-unit BPE tokenizer

Live report: [india-bpe-adaptive-widget.netlify.app](https://india-bpe-adaptive-widget.netlify.app)

This repository publishes a shared 10,000-entry BPE tokenizer for the English,
Hindi, Telugu, and Kannada Wikipedia articles for India. The published widget
includes a live, colorized BPE inspector, the exact tokenizer download, training
and evaluation code, corpus-extraction method, and all score inputs.

## Accepted published result

The accepted artifact is
`experiments/faithful-unit-search/valid_01_te2_kn3/tokenizer.json`, published
to `public/data/tokenizer.json`.

- Vocabulary: exactly 10,000 entries, including `<pad>`, `<unk>`, `<bos>`, and
  `<eos>`.
- Training weights: `en=1, hi=1, te=2, kn=3`.
- Score metric: BPE tokens / faithful units.
- Raw score: `1000 / (max(X) - min(X)) = 41,265.39`.
- Penalty: `exp(max(0, English X / 1.2 - 1))`. English X is below 1.2 in the
  accepted result, so the penalty is `1.0` and the final score is `41,265.39`.
- Validation: exact `decode(encode(text))` round trip passes for all four full
  corpus files and `https://hi.wikipedia.org/wiki/भारत#cite_ref-1`.

| Language | BPE tokens | Faithful units | Fertility X | Unique shared-vocab entries used |
| --- | ---: | ---: | ---: | ---: |
| English | 115,497 | 186,367 | 0.619729 | 5,080 |
| Hindi | 56,522 | 88,359 | 0.639686 | 4,096 |
| Telugu | 22,336 | 36,292 | 0.615452 | 3,225 |
| Kannada | 7,584 | 12,293 | 0.616936 | 2,004 |

The last column is not a per-language allocation of the 10,000 entries: the
vocabulary is shared, so tokens may be used by more than one language.

## Corpus and method

The exact process is documented in [Notes- result.md](Notes-%20result.md).
For each language, the process requests the Wikipedia REST HTML page, retains
visible article content, removes only script/style/meta elements, preserves
visible category text, converts relative links to absolute Wikipedia URLs,
converts the retained HTML to Markdown, and normalizes non-breaking spaces,
trailing whitespace, and runs of four or more newlines. The resulting
faithful-Markdown text is used unchanged for both training and evaluation.

A faithful unit is one contiguous Unicode letter/mark/number run, or one visible
non-whitespace punctuation/symbol character. The tokenizer is trained on the
complete corpus for every language. Weighting repeats a complete language corpus
only during training; each full corpus is evaluated exactly once.

The search was sequential: after each run, the next whole-corpus weights were
chosen from the observed highest and lowest fertility values. The final
normalization-free tokenizer was selected because it passes exact round-trip
validation; earlier NFKC-normalized candidates are not valid final results.

## Reproduce the final publication

Install dependencies and regenerate the evaluation for the frozen accepted
tokenizer and corpus:

```bash
pip install -r requirements.txt
python scripts/evaluate_faithful_unit_tokenizer.py \
  --tokenizer experiments/faithful-unit-search/valid_01_te2_kn3/tokenizer.json \
  --corpus-dir experiments/2aa5dbf6-corpus-txt-only \
  --out experiments/faithful-unit-search/valid_01_te2_kn3/evaluation.json
python scripts/publish_faithful_unit_result.py
python -m http.server 5173 --directory public
```

Open `http://localhost:5173/`. The report lets a grader search the vocabulary,
paste text into the live colorized BPE viewer, and download the exact tokenizer,
metrics, training code, and evaluation code.

## Deploy

Netlify publishes `public/` and uses this build command:

```text
python3 scripts/publish_faithful_unit_result.py
```

For a manual production deploy after publishing artifacts locally:

```bash
npx --yes netlify-cli@17.37.0 deploy --prod --dir public
```

## Experimental v4 trainer

`scripts/build_data.py` contains the repository's faster integer-ID,
objective-guided trainer and remains available for separate cleaned- or
rendered-corpus experiments. Do not use it to overwrite `public/data/` unless
you also intend to replace the accepted faithful-unit artifact; those corpus
modes and scoring results are intentionally kept separate.
