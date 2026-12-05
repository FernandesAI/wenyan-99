#!/usr/bin/env python3
"""wenyan-99 token-savings calculator & lint checker.

Compares a baseline English string with its wenyan-99 equivalent:
character count, UTF-8 byte length, and estimated token savings. If
`tiktoken` is installed, exact GPT-style token counts are reported too.

Usage:
    python3 verify_tokens.py --baseline "english text" --wenyan "compressed text"
    python3 verify_tokens.py --demo
    python3 verify_tokens.py --lint "compressed text"   # check for non-codebook Hanzi
"""

import argparse
import json
import re
import sys
from pathlib import Path

CODEBOOK_PATH = Path(__file__).resolve().parent.parent / "references" / "codebook.json"

SET_PATTERN = re.compile(r"设\s*([^\s=]+?)\s*=\s*(\S+)")

try:
    import tiktoken

    _ENCODING = tiktoken.get_encoding("o200k_base")

    def count_tokens(text: str) -> int:
        return len(_ENCODING.encode(text))

    HAS_TIKTOKEN = True
except ImportError:
    HAS_TIKTOKEN = False

    def count_tokens(text: str) -> int:
        cjk = len(re.findall(r"[\u3400-\u9fff\uf900-\ufaff]", text))
        ascii_words = len(re.findall(r"[A-Za-z0-9_.:/\-]+", text))
        symbols = len(re.findall(r"[→∧∨¬∀∃∵∴｜≠=><]", text))
        return cjk + ascii_words + symbols


def estimate_tokens(text: str) -> int:
    return count_tokens(text)


def report(baseline: str, wenyan: str) -> str:
    b_tokens, w_tokens = estimate_tokens(baseline), estimate_tokens(wenyan)
    b_chars, b_bytes = len(baseline), len(baseline.encode("utf-8"))
    w_chars, w_bytes = len(wenyan), len(wenyan.encode("utf-8"))

    if b_tokens == 0:
        reduction = "n/a (empty baseline)"
    else:
        change = (1 - w_tokens / b_tokens) * 100
        reduction = f"{change:.1f}%" if change >= 0 else f"EXPANSION {-change:.1f}%"

    lines = [
        f"Baseline English : {b_tokens:>4} tokens | {b_chars:>4} chars | {b_bytes:>4} bytes",
        f"wenyan-99        : {w_tokens:>4} tokens | {w_chars:>4} chars | {w_bytes:>4} bytes",
        f"Token reduction  : {reduction}",
    ]
    if not HAS_TIKTOKEN:
        lines.append("(install tiktoken for exact tokenizer counts: pip install tiktoken)")
    return "\n".join(lines)


def lint(text: str) -> list:
    codebook = json.loads(CODEBOOK_PATH.read_text(encoding="utf-8"))
    known = set(codebook["verbs_and_states"]) | set(codebook["operators"]) | set(codebook["heavenly_stems_aliases"])
    binding_chars = {match[0] for match in SET_PATTERN.findall(text)}
    unknown = sorted(set(re.findall(r"[\u3400-\u9fff\uf900-\ufaff]", text)) - known - binding_chars)
    return unknown


def main() -> int:
    parser = argparse.ArgumentParser(description="wenyan-99 token-savings calculator & lint checker")
    parser.add_argument("--baseline", help="Baseline English string")
    parser.add_argument("--wenyan", help="Compressed wenyan-99 string")
    parser.add_argument("--lint", help="Check a wenyan-99 string for non-codebook Hanzi")
    parser.add_argument("--demo", action="store_true", help="Run a built-in demo comparison")
    args = parser.parse_args()

    if args.lint is not None:
        unknown = lint(args.lint)
        if unknown:
            print("Non-codebook Hanzi detected: " + " ".join(unknown))
            return 2
        print("Lint OK: all Hanzi are canonical 1-token codebook roots/operators.")
        return 0

    if args.demo:
        args.baseline = (
            "The authentication middleware caught a timeout while verifying the JWT, "
            "so the server returned HTTP 401 and the request was blocked."
        )
        args.wenyan = "设鉴=auth.ts:verifyJWT 鉴:逾→返401∧阻"

    if args.baseline is None or args.wenyan is None:
        parser.print_help()
        return 1

    print(report(args.baseline, args.wenyan))
    return 0


if __name__ == "__main__":
    sys.exit(main())
