#!/usr/bin/env python3
"""wenyan-99 ⇄ caveman mixed-text bridge.

Splits a transcript that mixes caveman-compressed inbound context (recovery
handles ccr_<hex>, <<ccr:...>> spans, elision lines) with wenyan-99 outbound
text into segments, then either decodes the wenyan segments to English while
keeping every caveman segment byte-verbatim (--to-english, the default), or
reports which segments are still uncompressed English that the agent should
rewrite in wenyan-99 (--to-wenyan).

Stdlib only; never calls the caveman MCP or the network.

Usage:
    python3 bridge.py mixed.txt
    python3 bridge.py --to-english mixed.txt
    python3 bridge.py --to-wenyan mixed.txt
    cat mixed.txt | python3 bridge.py
"""

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import decode as wenyan_decode

CAVEMAN_HANDLE = re.compile(r"ccr_[0-9a-f]+")
CAVEMAN_SPAN = re.compile(r"<<ccr:[^>]*>>")
OPERATORS = set("→∧∨¬∀∃∵∴｜≠Δ")


def is_caveman_line(line: str) -> bool:
    if line.lstrip().startswith("设"):
        return False  # 设 bindings are wenyan, even when they carry a handle
    if CAVEMAN_SPAN.search(line) or CAVEMAN_HANDLE.search(line):
        return True
    return line.startswith("…") and "caveman" in line


def split_segments(text: str) -> list:
    """Group lines into ordered (kind, block) segments; kind is 'caveman'
    or 'wenyan' (wenyan blocks may also contain plain English/code that is
    still pending compression)."""
    segments = []
    pending = []
    for line in text.splitlines():
        if is_caveman_line(line):
            if pending:
                segments.append(("wenyan", "\n".join(pending)))
                pending = []
            segments.append(("caveman", line))
        else:
            pending.append(line)
    if pending:
        segments.append(("wenyan", "\n".join(pending)))
    return segments


def collect_handles(text: str) -> list:
    handles = CAVEMAN_HANDLE.findall(text)
    for span in CAVEMAN_SPAN.findall(text):
        handles.extend(CAVEMAN_HANDLE.findall(span))
    return handles


def global_bindings(text: str) -> dict:
    """设 bindings defined anywhere in the transcript, so a wenyan block
    separated from its definitions by caveman lines still decodes."""
    roots = {}
    for match in wenyan_decode.SET_PATTERN.finditer(text):
        char, meaning = match.group(1).strip(), match.group(2).strip()
        if char:
            handle = wenyan_decode.CAVEMAN_BINDING.match(meaning)
            roots[char] = f"caveman:{handle.group(1)}" if handle else meaning
    return roots


def seeded_codebook(text: str) -> dict:
    codebook = wenyan_decode.load_codebook()
    codebook["verbs_and_states"] = {
        **codebook.get("verbs_and_states", {}),
        **global_bindings(text),
    }
    return codebook


def to_english(text: str) -> str:
    codebook = seeded_codebook(text)
    parts = []
    for kind, block in split_segments(text):
        parts.append(block if kind == "caveman" else wenyan_decode.decode(block, codebook))
    return "\n".join(parts)


def needs_compression(text: str) -> list:
    """Wenyan-side lines that are not yet compressed (no codebook Hanzi,
    no operators, no 设 bindings, and not caveman)."""
    codebook = seeded_codebook(text)
    known = set(codebook["verbs_and_states"]) | set(codebook["operators"])
    pending = []
    for kind, block in split_segments(text):
        if kind == "caveman":
            continue
        for line in block.splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            hanzi = set(re.findall(r"[\u3400-\u9fff\uf900-\ufaff]", stripped)) & known
            operators = set(stripped) & OPERATORS
            if not hanzi and not operators and "设" not in stripped:
                pending.append(" ".join(stripped.split())[:60])
    return pending


def report(text: str, mode: str) -> str:
    segments = split_segments(text)
    caveman = [block for kind, block in segments if kind == "caveman"]
    wenyan = [block for kind, block in segments if kind == "wenyan"]
    handles = collect_handles(text)
    lines = [
        f"mode: {mode}",
        f"segments: {len(caveman)} caveman (kept verbatim), {len(wenyan)} wenyan/plain",
        f"handles preserved: {len(handles)} -> {', '.join(handles) if handles else 'none'}",
    ]
    if mode == "to-wenyan":
        pending = needs_compression(text)
        lines.append(f"segments still needing wenyan-99 compression: {len(pending)}")
        for preview in pending:
            lines.append(f"  - {preview}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="wenyan-99 ⇄ caveman mixed-text bridge")
    parser.add_argument("file", nargs="?", help="mixed transcript file (default: stdin)")
    parser.add_argument("--to-english", action="store_true", help="decode wenyan segments, keep caveman verbatim (default)")
    parser.add_argument("--to-wenyan", action="store_true", help="keep caveman verbatim, report uncompressed segments")
    args = parser.parse_args()

    if args.file:
        text = Path(args.file).read_text(encoding="utf-8")
    elif not sys.stdin.isatty():
        text = sys.stdin.read()
    else:
        parser.print_help()
        return 1

    if not text.strip():
        print("No input provided.", file=sys.stderr)
        return 1

    mode = "to-wenyan" if args.to_wenyan else "to-english"
    if mode == "to-wenyan":
        output = "\n".join(block for _, block in split_segments(text))
    else:
        output = to_english(text)

    print(output)
    print(report(text, mode), file=sys.stderr)

    if collect_handles(text) != collect_handles(output):
        print("caveman handles were altered", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
