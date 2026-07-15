#!/usr/bin/env python3
"""Publish the validated faithful-Markdown tokenizer result to ``public/data``."""
from __future__ import annotations

import json
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RESULT = ROOT / "experiments" / "faithful-unit-search" / "valid_01_te2_kn3"
OUT = ROOT / "public" / "data"
LANGUAGES = {
    "en": ("English", "India", "https://en.wikipedia.org/wiki/India"),
    "hi": ("Hindi", "भारत", "https://hi.wikipedia.org/wiki/भारत"),
    "te": ("Telugu", "భారతదేశం", "https://te.wikipedia.org/wiki/భారతదేశం"),
    "kn": ("Kannada", "ಭಾರತ", "https://kn.wikipedia.org/wiki/ಭಾರತ"),
}


def main() -> int:
    metrics = json.loads((RESULT / "metrics.json").read_text(encoding="utf-8"))
    evaluation = json.loads((RESULT / "evaluation.json").read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(RESULT / "tokenizer.json", OUT / "tokenizer.json")
    shutil.copyfile(RESULT / "evaluation.json", OUT / "evaluation.json")
    shutil.copyfile(ROOT / "scripts" / "run_faithful_unit_experiment.py", OUT / "training_code.py")
    shutil.copyfile(ROOT / "scripts" / "evaluate_faithful_unit_tokenizer.py", OUT / "evaluation_code.py")
    rows = []
    for code, result in evaluation["rows"].items():
        language, title, url = LANGUAGES[code]
        rows.append({
            "code": code,
            "language": language,
            "wiki_title": title,
            "source_url": url,
            "bpe_tokens": result["tokens"],
            "unique_vocab_tokens_used": result["unique_vocab_tokens_used"],
            "faithful_units": result["faithful_units"],
            "fertility_x": result["ratio"],
        })
    published = {
        "title": "India Wikipedia faithful-Markdown BPE tokenizer",
        "built_at_utc": metrics["completed_at_utc"],
        "validation": {
            "round_trip_valid": evaluation["round_trip_valid"],
            "round_trip_sample": evaluation["round_trip_sample"],
            "failure_detail": evaluation["failure_detail"],
        },
        "method": {
            "corpus_extraction": "For each Wikipedia page, request https://{lang}.wikipedia.org/api/rest_v1/page/html/{title}; parse the body with BeautifulSoup; remove only script, style, and meta elements; retain category links as visible Category: text; convert relative links to absolute Wikipedia URLs; convert retained HTML with markdownify; normalize non-breaking spaces, trailing whitespace, and runs of four or more newlines. The resulting faithful Markdown is the exact .txt training and evaluation input.",
            "training": "Standard shared Hugging Face BPE over the complete four faithful-Markdown corpora. Training repeats complete corpora only to set the selected allocation weights: English 1, Hindi 1, Telugu 2, Kannada 3. Vocabulary is exactly 10,000 entries, including <pad>, <unk>, <bos>, and <eos>. No text is removed for scoring.",
            "ratio_definition": "fertility X = BPE token count / faithful units. A faithful unit is one contiguous Unicode letter/mark/number run or one visible non-whitespace punctuation/symbol character.",
            "score_formula": "raw score = 1000 / (max(X) - min(X)); English penalty = exp(max(0, English X / 1.2 - 1)).",
        },
        "summary": {
            "actual_vocab_size": metrics["actual_vocab_size"],
            "special_tokens": metrics["special_tokens"],
            "training_weights": metrics["training_weights"],
            "max_x": max(row["fertility_x"] for row in rows),
            "min_x": min(row["fertility_x"] for row in rows),
            "delta_x": evaluation["spread"],
            "raw_score": evaluation["raw_score"],
            "english_penalty": evaluation["english_exp1_penalty_factor"],
            "score": evaluation["score"],
        },
        "per_language": rows,
    }
    (OUT / "metrics.json").write_text(json.dumps(published, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
