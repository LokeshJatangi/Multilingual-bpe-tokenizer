#!/usr/bin/env python3
"""Run one strict-10k faithful-unit BPE experiment and retain metrics for every run.

The model is a standard shared BPE with four repository special tokens.  Training
weights may repeat complete language corpora, but evaluation always uses each full
corpus exactly once.  A tokenizer is written only when --keep-tokenizer is passed.
"""
from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

from tokenizers import Tokenizer
from tokenizers.decoders import Metaspace as MetaspaceDecoder
from tokenizers.models import BPE
from tokenizers.pre_tokenizers import Metaspace
from tokenizers.trainers import BpeTrainer

from build_data import SPECIAL_TOKENS, faithful_unit_count


LANGS = ("en", "hi", "te", "kn")


def parse_weights(value: str) -> dict[str, int]:
    weights = {code: int(part) for code, part in (item.split("=", 1) for item in value.split(","))}
    if set(weights) != set(LANGS) or any(weight < 1 for weight in weights.values()):
        raise ValueError("weights must give positive values for exactly en,hi,te,kn")
    return weights


def make_tokenizer() -> Tokenizer:
    tokenizer = Tokenizer(BPE(unk_token="<unk>"))
    tokenizer.pre_tokenizer = Metaspace(replacement="▁", prepend_scheme="never")
    tokenizer.decoder = MetaspaceDecoder(replacement="▁", prepend_scheme="never")
    return tokenizer


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--weights", required=True, help="for example en=1,hi=1,te=1,kn=1")
    parser.add_argument("--keep-tokenizer", action="store_true")
    args = parser.parse_args()
    weights = parse_weights(args.weights)
    texts = {code: (args.corpus_dir / f"{code}.txt").read_text(encoding="utf-8") for code in LANGS}
    args.out.mkdir(parents=True, exist_ok=True)

    tokenizer = make_tokenizer()
    trainer = BpeTrainer(vocab_size=10_000, min_frequency=1, special_tokens=SPECIAL_TOKENS)
    iterator = (texts[code] for code in LANGS for _ in range(weights[code]))
    tokenizer.train_from_iterator(iterator, length=sum(weights.values()), trainer=trainer)

    rows = {}
    for code, text in texts.items():
        tokens = len(tokenizer.encode(text, add_special_tokens=False).ids)
        units = faithful_unit_count(text)
        rows[code] = {"token_count": tokens, "faithful_units": units, "fertility_x": tokens / units}
    xs = [row["fertility_x"] for row in rows.values()]
    spread = max(xs) - min(xs)
    metrics = {
        "name": args.name,
        "completed_at_utc": datetime.now(UTC).isoformat(),
        "score_metric": "faithful_unit",
        "ratio_definition": "BPE tokens / faithful units",
        "training_weights": weights,
        "actual_vocab_size": tokenizer.get_vocab_size(),
        "special_tokens": SPECIAL_TOKENS,
        "per_language": rows,
        "max_x": max(xs),
        "min_x": min(xs),
        "delta_x": spread,
        "score": (1000 / spread) if spread else None,
    }
    (args.out / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.keep_tokenizer:
        tokenizer.save(str(args.out / "tokenizer.json"))
    else:
        (args.out / "tokenizer.json").unlink(missing_ok=True)
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
