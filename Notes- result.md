# Faithful-unit tokenizer search

## Accepted result

- Tokenizer: `valid_01_te2_kn3/tokenizer.json`
- Evaluation: `valid_01_te2_kn3/evaluation.json`
- Vocabulary: exactly 10,000 entries: 4 special tokens and 9,996 learned BPE entries.
- Faithful-unit score: **41,265.39** (`1000 / 0.0242333858`).
- Round-trip validation: passed for every full corpus file and for
  `https://hi.wikipedia.org/wiki/भारत#cite_ref-1`.

| Language | BPE tokens | Faithful units | Fertility |
| --- | ---: | ---: | ---: |
| English | 115,497 | 186,367 | 0.61973 |
| Hindi | 56,522 | 88,359 | 0.63969 |
| Telugu | 22,336 | 36,292 | 0.61545 |
| Kannada | 7,584 | 12,293 | 0.61694 |

## How it was achieved

1. Used faithful units as the denominator: contiguous Unicode letter, mark, or
   number runs plus each visible non-whitespace punctuation/symbol character.
2. Trained a shared BPE over the complete English, Hindi, Telugu, and Kannada
   faithful-Markdown corpora. No corpus text was removed for scoring.
3. Evaluated an equal-weight baseline, then adjusted only full-corpus training
   weights based on the highest and lowest measured fertility. The accepted
   configuration used `en=1, hi=1, te=2, kn=3`.
4. Kept a `metrics.json` for every candidate. Only the accepted configuration
   retains `tokenizer.json`.
5. The first high-scoring tokenizer used NFKC normalization. It changed the
   visible double-prime character (`″`) into two prime characters (`′′`) during
   decode, so it is invalid under exact faithful-Markdown round-trip rules and
   must be treated as score 0. The accepted tokenizer has no normalizer and
   passes exact round-trip validation.

The faithful-unit score is intentionally not comparable to the repository's
original whitespace-word fertility metric.

## Iterative allocation decisions

The weight search was deliberately sequential rather than a preselected grid.
After each completed run, the next configuration was chosen from its observed
maximum and minimum fertility values:

- Give more training weight to a language with high X when it needs lower X.
- Give less training weight to a language with low X when it needs higher X.
- Change only one or two weights at a time near a promising configuration so
  the effect of that choice can be observed.
- Keep the complete corpus for every language in every run; weights only repeat
  a complete corpus during BPE training. Evaluation uses each corpus once.
- Stop exploring a direction after it increases `max(X) - min(X)`, and retain
  the lowest-spread candidate.

The first seven metrics below are the raw optimization measurements produced
before the round-trip rule was added. They used NFKC normalization, so each is
**invalid for final faithful-Markdown acceptance** (score 0 under the final
rule), even though the table records the actual optimization objective used to
choose the next candidate. The normalization-free rerun is the accepted result
shown at the end.

| Run | Weights (en, hi, te, kn) | English X | Hindi X | Telugu X | Kannada X | Spread | Raw score | Next decision |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 01 equal | 1, 1, 1, 1 | 0.590603 | 0.603753 | 0.688637 | 0.830961 | 0.240357223 | 4,160.47 | Kannada was far highest; increase Kannada heavily and raise Telugu/Hindi moderately. |
| 02 kn4_te2_hi2 | 1, 2, 2, 4 | 0.647824 | 0.576127 | 0.651135 | 0.618075 | 0.075008300 | 13,331.86 | Hindi was lowest while English/Telugu were highest; test moving capacity from Hindi toward English/Telugu. |
| 03 en2_te3_kn4 | 2, 1, 3, 4 | 0.589353 | 0.699759 | 0.618180 | 0.677133 | 0.110405673 | 9,057.51 | Worse spread, especially Hindi; revert the broad change and make a narrower test. |
| 04 te3_kn4 | 1, 1, 3, 4 | 0.637801 | 0.660091 | 0.561474 | 0.610185 | 0.098617616 | 10,140.18 | Telugu became too low; restore Telugu weight 2 and isolate the Hindi change. |
| 05 kn4_te2_hi1 | 1, 1, 2, 4 | 0.624987 | 0.641248 | 0.619778 | 0.588465 | 0.052782657 | 18,945.62 | Kannada was lowest; decrease Kannada weight from 4 to 3 to raise its X. |
| 06 te2_kn3 | 1, 1, 2, 3 | 0.619621 | 0.639629 | 0.615287 | 0.616936 | 0.024342124 | 41,081.05 | Best raw spread; test whether reducing Telugu weight further can close it. |
| 07 kn3_all_others1 | 1, 1, 1, 3 | 0.602794 | 0.622189 | 0.709330 | 0.614903 | 0.106535394 | 9,386.55 | Telugu became the clear maximum; reject this direction and retain Run 06 weights. |
| accepted rerun | 1, 1, 2, 3 | 0.619729 | 0.639686 | 0.615452 | 0.616936 | 0.024233386 | **41,265.39** | Removed NFKC and passed exact full-corpus and URL round-trip validation. |

## Exact acceptance validation

The accepted tokenizer was checked using the same structure as the reference
`evaluate_tokenizer.py`: encode the full text, decode the emitted IDs, and
compare the decoded visible text to the original input. The check covers all
four corpus files and the URL below:

```text
https://hi.wikipedia.org/wiki/भारत#cite_ref-1
```

The NFKC-based candidates failed because U+2033 DOUBLE PRIME (`″`) became two
U+2032 PRIME characters (`′′`). Removing the normalizer preserves that visible
text exactly. The accepted tokenizer has `round_trip_valid: true` in
`valid_01_te2_kn3/evaluation.json`.
