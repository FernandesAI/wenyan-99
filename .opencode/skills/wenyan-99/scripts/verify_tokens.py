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


def report(baseline: str, wenyan: str, caveman: str = None) -> str:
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

    if caveman is not None and b_tokens:
        c_tokens = estimate_tokens(caveman)
        inbound = 1 - c_tokens / b_tokens
        outbound = 1 - w_tokens / b_tokens
        change = inbound * 100
        c_reduction = f"{change:.1f}%" if change >= 0 else f"EXPANSION {-change:.1f}%"
        lines.insert(
            2,
            f"caveman (inbound): {c_tokens:>4} tokens | {len(caveman):>4} chars |"
            f" {len(caveman.encode('utf-8')):>4} bytes",
        )
        lines.append(f"Inbound savings  : {c_reduction} (caveman vs baseline English)")
        lines.append(f"Outbound savings : {reduction} (wenyan-99 vs baseline English)")
        if 0 <= inbound <= 1 and 0 <= outbound <= 1:
            combined = (1 - (1 - inbound) * (1 - outbound)) * 100
            lines.append(
                f"Combined estimate: ~{combined:.1f}% — estimate only; assumes"
                " independent layers over the same baseline"
            )
        else:
            lines.append("Combined estimate: n/a — a layer expanded; never claim combined savings")
    elif caveman is not None:
        lines.append("Inbound savings  : n/a (empty baseline) — combined figure not claimed")

    if not HAS_TIKTOKEN:
        lines.append("(install tiktoken for exact tokenizer counts: pip install tiktoken)")
    return "\n".join(lines)


def lint(text: str) -> tuple:
    codebook = json.loads(CODEBOOK_PATH.read_text(encoding="utf-8"))
    canonical = set(codebook["verbs_and_states"]) | set(codebook["operators"])
    retired = set(codebook.get("legacy_glyphs", {})) | set(codebook.get("heavenly_stems_aliases", {}))
    binding_chars = {match[0] for match in SET_PATTERN.findall(text)}
    present = set(re.findall(r"[\u3400-\u9fff\uf900-\ufaff]", text))
    unknown = sorted(present - canonical - retired - binding_chars)
    legacy_used = sorted(present & retired)
    return unknown, legacy_used


def main() -> int:
    parser = argparse.ArgumentParser(description="wenyan-99 token-savings calculator & lint checker")
    parser.add_argument("--baseline", help="Baseline English string")
    parser.add_argument("--wenyan", help="Compressed wenyan-99 string")
    parser.add_argument("--lint", help="Check a wenyan-99 string for non-codebook Hanzi")
    parser.add_argument("--caveman", help="Caveman-compressed inbound text; enables two-layer accounting")
    parser.add_argument("--demo", action="store_true", help="Run a built-in demo comparison")
    args = parser.parse_args()

    if args.lint is not None:
        unknown, retired_used = lint(args.lint)
        if retired_used:
            print("Retired glyphs (decode correctly; prefer the canonical form): " + " ".join(retired_used))
        if unknown:
            print("Non-codebook Hanzi detected: " + " ".join(unknown))
            return 2
        print("Lint OK: all Hanzi are canonical codebook roots/operators.")
        return 0

    if args.demo:
        args.baseline = (
            "Fetched 40 request records from the edge gateway. All records returned "
            "status 200 from /api/users with cache hits, except three that returned "
            "401 from /api/login with upstream timeouts. Median latency was 342ms "
            "and p99 was 812ms. The authentication middleware then caught a timeout "
            "while verifying the JWT, so the server returned HTTP 401 and blocked."
        )
        args.caveman = (
            "… 37 lines elided (caveman): 40 records; status=200 x37, 401 x3;"
            " /api/users, /api/login; p99=812ms. Full payload:"
            " <<ccr:00b2769318645cb0c15f78f0c9fa9934>>"
        )
        args.wenyan = "设引=@ccr_00b2769318645cb0c15f78f0c9fa9934 查:40,成37,误3:超→返401与阻"

    if args.baseline is None or args.wenyan is None:
        parser.print_help()
        return 1

    print(report(args.baseline, args.wenyan, args.caveman))
    return 0


if __name__ == "__main__":
    sys.exit(main())
