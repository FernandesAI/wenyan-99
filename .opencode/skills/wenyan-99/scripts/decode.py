#!/usr/bin/env python3
"""wenyan-99 zero-dependency CLI decoder.

Expands compressed wenyan-99 strings into readable English using the canonical
codebook at ../references/codebook.json, plus any inline session bindings of
the form 设[Char]=[Meaning].

Usage:
    python3 decode.py "查auth.ts:42 : 逾→返401"
    echo "设鉴=auth.ts:42 鉴:逾→返401" | python3 decode.py
"""

import json
import re
import sys
from pathlib import Path

CODEBOOK_PATH = Path(__file__).resolve().parent.parent / "references" / "codebook.json"

SET_PATTERN = re.compile(r"设\s*([^\s=]+?)\s*=\s*(\S+)")
PROTECTED_PATTERN = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9_.:/\-]*)")
GUARD = "\x00"


def load_codebook() -> dict:
    with open(CODEBOOK_PATH, "r", encoding="utf-8") as fh:
        return json.load(fh)


def register_session_bindings(text: str, roots: dict) -> str:
    """Detect 设[X]=[Meaning] definitions, add them to the codebook, and
    strip the definition prefix from the text."""

    def _bind(match: re.Match) -> str:
        char, meaning = match.group(1).strip(), match.group(2).strip()
        if char:
            roots[char] = meaning
        return ""

    return SET_PATTERN.sub(_bind, text)


def protect_ascii(text: str) -> tuple:
    """Replace ASCII runs (paths, identifiers, numbers) with guards so
    operator expansion cannot mangle them."""
    spans = PROTECTED_PATTERN.findall(text)
    for index, span in enumerate(spans):
        text = text.replace(span, f"{GUARD}{index}{GUARD}", 1)
    return text, spans


def restore_ascii(text: str, spans: list) -> str:
    for index, span in enumerate(spans):
        text = text.replace(f"{GUARD}{index}{GUARD}", span)
    return text


def expand_glyphs(text: str, dictionary: dict) -> str:
    """Replace each known Hanzi root with its English meaning."""
    for char, meaning in sorted(dictionary.items(), key=lambda kv: len(kv[0]), reverse=True):
        text = text.replace(char, f"[{meaning}]")
    return text


def expand_operators(text: str, operators: dict) -> str:
    for op, meaning in sorted(operators.items(), key=lambda kv: len(kv[0]), reverse=True):
        text = text.replace(op, f" {meaning} ")
    return text


def tidy(text: str) -> str:
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\s*\]\s*", "] ", text)
    text = re.sub(r"\s*\[\s*", " [", text)
    return text.strip(" |")


def decode(text: str, codebook: dict) -> str:
    roots = dict(codebook.get("verbs_and_states", {}))
    operators = dict(codebook.get("operators", {}))
    text = register_session_bindings(text, roots)
    text, spans = protect_ascii(text)
    text = expand_operators(text, operators)
    text = expand_glyphs(text, roots)
    text = restore_ascii(text, spans)
    return tidy(text)


def main() -> int:
    codebook = load_codebook()

    if len(sys.argv) > 1:
        payload = " ".join(sys.argv[1:])
    elif not sys.stdin.isatty():
        payload = sys.stdin.read()
    else:
        print(__doc__)
        return 1

    if not payload.strip():
        print("No input provided.", file=sys.stderr)
        return 1

    print(decode(payload, codebook))
    return 0


if __name__ == "__main__":
    sys.exit(main())
