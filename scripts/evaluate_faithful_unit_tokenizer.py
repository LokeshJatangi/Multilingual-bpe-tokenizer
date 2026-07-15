#!/usr/bin/env python3
"""Reference-style faithful-unit evaluation with mandatory exact round-trip checks."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from tokenizers import Tokenizer

from build_data import faithful_unit_count


LANGS = ("en", "hi", "te", "kn")
ROUND_TRIP_SAMPLE = "https://hi.wikipedia.org/wiki/भारत#cite_ref-1"


def mismatch_detail(original: str, decoded: str) -> str:
    for index, (left, right) in enumerate(zip(original, decoded)):
        if left != right:
            return f"first mismatch at offset {index}: original={left!r}, decoded={right!r}"
    return f"length differs: original={len(original)}, decoded={len(decoded)}"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--corpus-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    tokenizer = Tokenizer.from_file(str(args.tokenizer))
    rows: dict[str, dict[str, object]] = {}
    failures: list[str] = []
    for code in LANGS:
        text = (args.corpus_dir / f"{code}.txt").read_text(encoding="utf-8")
        encoded = tokenizer.encode(text, add_special_tokens=False)
        decoded = tokenizer.decode(encoded.ids, skip_special_tokens=False)
        if decoded != text:
            failures.append(f"{code}.txt: {mismatch_detail(text, decoded)}")
        units = faithful_unit_count(text)
        rows[code] = {
            "tokens": len(encoded.ids),
            "unique_vocab_tokens_used": len(set(encoded.ids)),
            "faithful_units": units,
            "ratio": len(encoded.ids) / units,
        }

    sample_encoded = tokenizer.encode(ROUND_TRIP_SAMPLE, add_special_tokens=False)
    sample_decoded = tokenizer.decode(sample_encoded.ids, skip_special_tokens=False)
    if sample_decoded != ROUND_TRIP_SAMPLE:
        failures.append("sample URL: " + mismatch_detail(ROUND_TRIP_SAMPLE, sample_decoded))

    ratios = [float(row["ratio"]) for row in rows.values()]
    spread = max(ratios) - min(ratios)
    raw_score = 1000 / spread if spread else None
    english_penalty = math.exp(max(0.0, float(rows["en"]["ratio"]) / 1.2 - 1.0))
    valid = not failures
    result = {
        "score_metric": "faithful_unit",
        "round_trip_valid": valid,
        "round_trip_sample": ROUND_TRIP_SAMPLE,
        "rows": rows,
        "spread": spread,
        "raw_score": raw_score,
        "english_exp1_penalty_factor": english_penalty,
        "score": (raw_score / english_penalty) if valid and raw_score is not None else 0,
        "failure_detail": None if valid else "; ".join(failures),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
