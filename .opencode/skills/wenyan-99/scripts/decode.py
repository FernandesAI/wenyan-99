#!/usr/bin/env python3
"""wenyan-99 zero-dependency CLI decoder.

Expands compressed wenyan-99 strings into readable English using the canonical
codebook at ../references/codebook.json, plus any inline session bindings of
the form 设[Char]=[Meaning]. Tier-4 表 documents (produced by scripts/compact.py)
are reconstructed into the exact original JSON.

Usage:
    python3 decode.py "查auth.ts:42 : 逾→返401"
    echo "设鉴=auth.ts:42 鉴:逾→返401" | python3 decode.py
    python3 decode.py table.wy99            # Tier-4: prints exact JSON
"""

import json
import re
import sys
from pathlib import Path

CODEBOOK_PATH = Path(__file__).resolve().parent.parent / "references" / "codebook.json"

SET_PATTERN = re.compile(r"设\s*([^\s=]+?)\s*=\s*(\S+)")
PROTECTED_PATTERN = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9_.:/\-]*)")
TABLE_HEADER = re.compile(r"^设表\d+=([^=]+)=(.+)$")
FACT_LINE = re.compile(r"^设实=(.+)$")
BINDING_LINE = re.compile(r"^设([^\s=])=(.+)$")
REPEAT_SUFFIX = re.compile(r"\s重(\d+)$")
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


def split_row(line: str) -> list:
    """Split a table row on commas, respecting JSON-quoted cells."""
    fields, buf, in_str, esc = [], "", False, False
    for ch in line:
        if in_str:
            buf += ch
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
            buf += ch
        elif ch == ",":
            fields.append(buf)
            buf = ""
        else:
            buf += ch
    fields.append(buf)
    return fields


def decode_cell(cell: str, bindings: dict = None):
    if cell == "空":
        return None
    if cell == "真":
        return True
    if cell == "假":
        return False
    stripped = cell.strip()
    if stripped.startswith(('"', "{", "[")):
        return json.loads(stripped)
    try:
        return json.loads(stripped)
    except (json.JSONDecodeError, ValueError):
        if bindings:
            if cell in bindings:
                return bindings[cell]
            if len(cell) > 1 and cell[0] in bindings:
                return bindings[cell[0]] + cell[1:]
        return cell


def uncompact(text: str):
    """Reconstruct (root_object_or_None, leftover_prose) from a payload that
    may contain 设实= facts and 设表N= tables. Returns (None, text) when no
    Tier-4 structures are present, or on any parse failure."""
    try:
        lines = text.splitlines()
        facts = None
        tables = []
        prose = []
        structured = False
        bindings: dict = {}
        current = None
        index = 0
        while index < len(lines):
            line = lines[index]
            fact_match = FACT_LINE.match(line)
            table_match = TABLE_HEADER.match(line)
            binding_match = BINDING_LINE.match(line)
            if fact_match:
                structured = True
                facts = json.loads(fact_match.group(1))
                current = None
                index += 1
            elif table_match:
                structured = True
                path, cols_raw = table_match.group(1), table_match.group(2)
                cols, defaults = [], []
                for spec in cols_raw.split(","):
                    key_def = spec.split(":", 1)[1]
                    if "=" in key_def:
                        key, default_raw = key_def.split("=", 1)
                        cols.append(key)
                        defaults.append(default_raw)
                    else:
                        cols.append(key_def)
                        defaults.append(None)
                current = {"path": path, "cols": cols, "defaults": defaults, "rows": []}
                tables.append(current)
                index += 1
            elif structured and current is not None and binding_match:
                bindings[binding_match.group(1)] = binding_match.group(2)
                index += 1
            elif structured and current is not None and line.strip() != "":
                repeat_match = REPEAT_SUFFIX.search(line)
                repeat = 1
                if repeat_match:
                    repeat = int(repeat_match.group(1))
                    line = line[: repeat_match.start()]
                cols, defaults = current["cols"], current["defaults"]
                cells = [decode_cell(c, bindings) for c in split_row(line)]
                while len(cells) < len(cols):
                    raw_default = defaults[len(cells)]
                    cells.append(decode_cell(raw_default, bindings) if raw_default is not None else None)
                for _ in range(repeat):
                    current["rows"].append(dict(zip(cols, cells)))
                index += 1
            else:
                if line.strip() == "":
                    current = None
                prose.append(line)
                index += 1
        if not structured:
            return None, text
        root = facts
        for table in tables:
            path, rows = table["path"], table["rows"]
            if path == "$":
                root = rows
                continue
            if root is None:
                root = {}
            node = root
            parts = path.split(".")
            for part in parts[:-1]:
                node = node.setdefault(part, {})
            node[parts[-1]] = rows
        return root, "\n".join(prose)
    except (json.JSONDecodeError, ValueError):
        return None, text


def main() -> int:
    codebook = load_codebook()

    if len(sys.argv) > 1:
        candidate = Path(sys.argv[1])
        if candidate.exists():
            payload = candidate.read_text(encoding="utf-8")
        else:
            payload = " ".join(sys.argv[1:])
    elif not sys.stdin.isatty():
        payload = sys.stdin.read()
    else:
        print(__doc__)
        return 1

    if not payload.strip():
        print("No input provided.", file=sys.stderr)
        return 1

    root, prose = uncompact(payload)
    if root is not None:
        output = json.dumps(root, indent=2, ensure_ascii=False)
        if prose.strip():
            output += "\n\n" + decode(prose, codebook)
        print(output)
    else:
        print(decode(payload, codebook))
    return 0


if __name__ == "__main__":
    sys.exit(main())
