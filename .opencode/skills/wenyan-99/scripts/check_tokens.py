#!/usr/bin/env python3
"""Token-safety verification for the wenyan-99 codebook.

The whole protocol rests on one claim: every canonical root and operator is a
single BPE token, so a protocolled line costs one token per glyph. That claim
was silently false for 11 of 50 glyphs (measured 2026-12), because a glyph's
cost depends on context and on the tokenizer. This script asserts the claim
the way it is actually used — a glyph fused directly to a neighbouring root —
so a glyph cannot rot back in unnoticed.

Usage:
    python3 check_tokens.py            # verify, exit 1 on any regression
    python3 check_tokens.py --verbose  # per-glyph table

Requires tiktoken for exact counts. Without it the check reports SKIPPED and
exits 0, matching the rest of the suite's optional-tokenizer behaviour.
"""

import argparse
import json
import sys
from pathlib import Path

CODEBOOK_PATH = Path(__file__).resolve().parent.parent / "references" / "codebook.json"
ENCODING = "o200k_base"
SENTINEL = "查"

try:
    import tiktoken

    _ENCODING = tiktoken.get_encoding(ENCODING)
    HAS_TIKTOKEN = True
except ImportError:
    HAS_TIKTOKEN = False


def cost(text: str) -> int:
    return len(_ENCODING.encode(text))


def main() -> int:
    parser = argparse.ArgumentParser(description="wenyan-99 codebook token-safety check")
    parser.add_argument("--verbose", action="store_true", help="print every glyph and its cost")
    args = parser.parse_args()

    codebook = json.loads(CODEBOOK_PATH.read_text(encoding="utf-8"))

    if not HAS_TIKTOKEN:
        print("SKIPPED: tiktoken not installed (pip install tiktoken for exact counts)")
        return 0

    canonical = {}
    for group in ("verbs_and_states", "operators"):
        for glyph, meaning in codebook.get(group, {}).items():
            canonical[(group, glyph)] = meaning

    failures = []
    print(f"tokenizer: tiktoken {tiktoken.__version__} | {ENCODING}")

    for (group, glyph), meaning in sorted(canonical.items()):
        # No separator between the sentinel root and the glyph: measuring
        # "查:<glyph>" would let the ":" operator merge with the sentinel and
        # report a false cost of 0 for ":", "=" and "<".
        glyph_cost = cost(SENTINEL + glyph) - cost(SENTINEL)
        if glyph_cost != 1:
            failures.append(f"{group}:{glyph} costs {glyph_cost} tokens fused to a root ({meaning})")
        if args.verbose:
            print(f"  {glyph}  {group:16} cost={glyph_cost}  {meaning}")

    alias_cost = cost("§1")
    if alias_cost != 2:
        failures.append(f"alias slot §1 costs {alias_cost} tokens, expected 2")

    retired = set(codebook.get("legacy_glyphs", {})) | set(codebook.get("heavenly_stems_aliases", {}))
    overlap = retired & {glyph for _, glyph in canonical}
    if overlap:
        failures.append(f"retired glyphs still canonical: {sorted(overlap)}")

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import decode

    for glyph, meaning in codebook.get("legacy_glyphs", {}).items():
        out = decode.decode(glyph, codebook)
        if out.strip() in ("", glyph):
            failures.append(f"retired glyph {glyph!r} no longer decodes")

    total = len(canonical)
    if failures:
        print(f"FAILED {len(failures)} check(s) across {total} canonical glyphs:")
        for failure in failures:
            print(f"  - {failure}")
        return 1

    print(f"1-token OK: {total} canonical glyphs fused to a root, "
          f"alias slot cost {alias_cost}, {len(retired)} retired glyphs decode")
    return 0


if __name__ == "__main__":
    sys.exit(main())
