#!/usr/bin/env python3
"""Compare token counts, fertility, and UNK usage across cleaned language pages."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Callable, Iterable, Sequence

import tiktoken
import regex
from tokenizers import Tokenizer

from build_data import BPEModel, LANGUAGES, SPECIAL_TOKENS, word_units


PROJECT_DIR = Path(__file__).resolve().parents[1]
WORKSPACE_DIR = PROJECT_DIR.parent
DEFAULT_CORPUS_DIR = PROJECT_DIR / "public" / "data" / "corpus"
DEFAULT_CUSTOM_TOKENIZER = PROJECT_DIR / "public" / "data" / "tokenizer.json"
DEFAULT_LLAMA_TOKENIZER = WORKSPACE_DIR / "tokenizer_llama.json"
DEFAULT_GEMMA_TOKENIZER = WORKSPACE_DIR / "tokenizer_gemma_4-e4b.json"
DEFAULT_OUT_DIR = PROJECT_DIR / "public" / "data" / "tokenizer-comparison"
FAITHFUL_UNIT_RE = regex.compile(r"[\p{L}\p{M}\p{N}]+|[^\s\p{L}\p{M}\p{N}]")


@dataclass(frozen=True)
class TokenizerAdapter:
    name: str
    tokenizer_type: str
    vocab_size: int | None
    unk_token: str | None
    encode: Callable[[str], list[int] | list[str]]
    count_unk: Callable[[list[int] | list[str]], int] | None

    @property
    def unk_supported(self) -> bool:
        return self.count_unk is not None


def load_custom_bpe(path: Path) -> TokenizerAdapter:
    data = json.loads(path.read_text(encoding="utf-8"))
    model = BPEModel(
        specials=list(data.get("special_tokens", SPECIAL_TOKENS)),
        vocab=[str(record["token"]) for record in data["vocab"]],
        merges=[(str(row["left"]), str(row["right"]), str(row["token"])) for row in data["merges"]],
        initial_units=str(data.get("initial_unit_mode", "grapheme")),
        cross_word_merges=bool(data.get("cross_word_merges", False)),
    )
    return TokenizerAdapter(
        name="custom_bpe",
        tokenizer_type="word_boundary_bpe",
        vocab_size=len(model.vocab),
        unk_token="<unk>",
        encode=model.encode_text,
        count_unk=lambda tokens: sum(token == "<unk>" for token in tokens),
    )


def load_huggingface_tokenizer(name: str, path: Path) -> TokenizerAdapter:
    tokenizer = Tokenizer.from_file(str(path))
    vocab = tokenizer.get_vocab()
    raw_model = json.loads(path.read_text(encoding="utf-8")).get("model", {})
    unk_token = raw_model.get("unk_token")
    unk_id = vocab.get(unk_token) if unk_token else None

    def encode(text: str) -> list[int]:
        # Raw article counts must exclude model-specific BOS/EOS post-processing.
        return tokenizer.encode(text, add_special_tokens=False).ids

    return TokenizerAdapter(
        name=name,
        tokenizer_type=f"huggingface_{raw_model.get('type', 'unknown').lower()}",
        vocab_size=tokenizer.get_vocab_size(),
        unk_token=unk_token,
        encode=encode,
        count_unk=(lambda tokens: sum(token == unk_id for token in tokens)) if unk_id is not None else None,
    )


def load_tiktoken() -> TokenizerAdapter:
    encoding = tiktoken.get_encoding("o200k_base")
    return TokenizerAdapter(
        name="o200k_base",
        tokenizer_type="tiktoken_bpe",
        vocab_size=encoding.n_vocab,
        unk_token=None,
        encode=lambda text: encoding.encode(text, disallowed_special=()),
        count_unk=None,
    )


def require_files(paths: Iterable[Path]) -> None:
    missing = [str(path) for path in paths if not path.is_file()]
    if missing:
        raise FileNotFoundError("Required input file(s) not found:\n" + "\n".join(missing))


def faithful_units(text: str) -> int:
    """Count the lexical-and-visible-punctuation units used by the reference trainer."""
    return len(FAITHFUL_UNIT_RE.findall(text))


def comparison_rows(corpus_dir: Path, adapters: Sequence[TokenizerAdapter]) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for language in LANGUAGES:
        code = str(language["code"])
        text = (corpus_dir / f"{code}.txt").read_text(encoding="utf-8")
        word_count = len(word_units(text))
        faithful_unit_count = faithful_units(text)
        for adapter in adapters:
            tokens = adapter.encode(text)
            unk_count = adapter.count_unk(tokens) if adapter.count_unk else None
            token_count = len(tokens)
            rows.append(
                {
                    "tokenizer": adapter.name,
                    "tokenizer_type": adapter.tokenizer_type,
                    "vocab_size": adapter.vocab_size,
                    "language_code": code,
                    "language": language["name"],
                    "corpus_file": f"{code}.txt",
                    "word_units": word_count,
                    "faithful_units": faithful_unit_count,
                    "token_count": token_count,
                    "fertility": (token_count / word_count) if word_count else 0.0,
                    "fertility_rounded": round((token_count / word_count) if word_count else 0.0, 4),
                    "faithful_unit_fertility": (token_count / faithful_unit_count) if faithful_unit_count else 0.0,
                    "faithful_unit_fertility_rounded": round((token_count / faithful_unit_count) if faithful_unit_count else 0.0, 4),
                    "unk_supported": adapter.unk_supported,
                    "unk_token": adapter.unk_token,
                    "unk_count": unk_count,
                    "has_unk": (unk_count > 0) if unk_count is not None else None,
                }
            )
    return rows


def write_reports(output_dir: Path, rows: list[dict[str, object]], inputs: dict[str, Path]) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "definition": {
            "fertility": "token_count / whitespace word units in the same cleaned page",
            "faithful_unit_fertility": "token_count / contiguous Unicode letter/mark/number runs plus each visible non-space punctuation or symbol character",
            "unknown_tokens": "has_unk is null when the tokenizer has no explicit UNK token; otherwise it reports whether that page emitted one or more UNK tokens.",
            "special_tokens": "Hugging Face tokenizer post-processing is disabled, so automatic BOS/EOS tokens are excluded from page counts.",
        },
        "inputs": {name: str(path) for name, path in inputs.items()},
        "rows": rows,
    }
    (output_dir / "comparison.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    fields = list(rows[0]) if rows else []
    with (output_dir / "comparison.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def print_summary(rows: Sequence[dict[str, object]]) -> None:
    print(f"{'Tokenizer':<16} {'Language':<10} {'Tokens':>10} {'Fertility':>11} {'UNK'}")
    for row in rows:
        unk = "n/a" if row["has_unk"] is None else ("yes" if row["has_unk"] else "no")
        print(
            f"{str(row['tokenizer']):<16} {str(row['language_code']):<10} "
            f"{int(row['token_count']):>10} {float(row['fertility']):>11.4f} {unk}"
        )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus-dir", type=Path, default=DEFAULT_CORPUS_DIR)
    parser.add_argument("--custom-tokenizer", type=Path, default=DEFAULT_CUSTOM_TOKENIZER)
    parser.add_argument("--llama-tokenizer", type=Path, default=DEFAULT_LLAMA_TOKENIZER)
    parser.add_argument("--gemma-tokenizer", type=Path, default=DEFAULT_GEMMA_TOKENIZER)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR)
    args = parser.parse_args(argv)

    corpus_files = [args.corpus_dir / f"{language['code']}.txt" for language in LANGUAGES]
    require_files([*corpus_files, args.custom_tokenizer, args.llama_tokenizer, args.gemma_tokenizer])
    adapters = [
        load_custom_bpe(args.custom_tokenizer),
        load_huggingface_tokenizer("llama", args.llama_tokenizer),
        load_huggingface_tokenizer("gemma", args.gemma_tokenizer),
        load_tiktoken(),
    ]
    rows = comparison_rows(args.corpus_dir, adapters)
    write_reports(
        args.out,
        rows,
        {
            "corpus_dir": args.corpus_dir,
            "custom_tokenizer": args.custom_tokenizer,
            "llama_tokenizer": args.llama_tokenizer,
            "gemma_tokenizer": args.gemma_tokenizer,
            "tiktoken_encoding": Path("o200k_base"),
        },
    )
    print_summary(rows)
    print(f"\nWrote {args.out / 'comparison.json'}")
    print(f"Wrote {args.out / 'comparison.csv'}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
