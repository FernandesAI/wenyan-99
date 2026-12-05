#!/usr/bin/env python3
"""wenyan-99 zero-dependency CLI decoder.

Expands compressed wenyan-99 strings into readable English using the canonical
codebook at ../references/codebook.json, plus any inline session bindings of
the form 设[Char]=[Meaning]. Tier-4 表 documents (produced by scripts/compact.py)
are reconstructed into the exact original JSON.

Usage:
    python3 decode.py "查auth.ts:42 : 超→返401"
    echo "设鉴=auth.ts:42 鉴:超→返401" | python3 decode.py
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
LEDGER_HEADER = re.compile(r"^设表\d+=([^=]+)$")
FACT_LINE = re.compile(r"^设实=(.+)$")
BINDING_LINE = re.compile(r"^设([^\s=])=(.+)$")
REPEAT_SUFFIX = re.compile(r"\s重(\d+)$")
REPLAY_MARK = "袭"
SAME_MARK = "同"
GUARD = "\x00"
CAVEMAN_GUARD = "\x01"
CAVEMAN_HANDLE = re.compile(r"ccr_[0-9a-f]+")
CAVEMAN_SPAN = re.compile(r"<<ccr:[^>]*>>")
CAVEMAN_ELISION = re.compile(r"^…[^\n]*caveman[^\n]*$", re.MULTILINE)
CAVEMAN_BINDING = re.compile(r"^@?(ccr_[0-9a-f]+)$")


def caveman_mark(index: int) -> str:
    """Placeholder that ASCII protection cannot match (private-use glyph)."""
    return f"{CAVEMAN_GUARD}{chr(0xF0000 + index)}{CAVEMAN_GUARD}"


def load_codebook() -> dict:
    with open(CODEBOOK_PATH, "r", encoding="utf-8") as fh:
        return json.load(fh)


def register_session_bindings(text: str, roots: dict) -> str:
    """Detect 设[X]=[Meaning] definitions, add them to the codebook, and
    strip the definition prefix from the text. A meaning that is a caveman
    recovery handle (设引=@ccr_<hex>) becomes a stable cross-reference."""

    def _bind(match: re.Match) -> str:
        char, meaning = match.group(1).strip(), match.group(2).strip()
        if char:
            handle = CAVEMAN_BINDING.match(meaning)
            roots[char] = f"caveman:{handle.group(1)}" if handle else meaning
        return ""

    return SET_PATTERN.sub(_bind, text)


def ascii_mark(index: int) -> str:
    """Placeholder whose index is a private-use glyph, so a later span can
    never match a digit inside an earlier guard (e.g. "4" inside "\\x004\\x00")."""
    return f"{GUARD}{chr(0xF1000 + index)}{GUARD}"


def protect_ascii(text: str) -> tuple:
    """Replace ASCII runs (paths, identifiers, numbers) with guards so
    operator expansion cannot mangle them."""
    spans = PROTECTED_PATTERN.findall(text)
    for index, span in enumerate(spans):
        text = text.replace(span, ascii_mark(index), 1)
    return text, spans


def restore_ascii(text: str, spans: list) -> str:
    for index, span in enumerate(spans):
        text = text.replace(ascii_mark(index), span)
    return text


def protect_caveman(text: str) -> tuple:
    """Guard caveman spans (elision lines, <<ccr:...>> spans, ccr_ handles)
    so operator expansion and whitespace tidying cannot touch them. Patterns
    run in priority order on fresh text, so a handle inside an already
    guarded span is never double-guarded. Restored byte-exact after tidy."""
    spans = []

    def _guard(match: re.Match) -> str:
        spans.append(match.group(0))
        return caveman_mark(len(spans) - 1)

    for pattern in (CAVEMAN_ELISION, CAVEMAN_SPAN, CAVEMAN_HANDLE):
        text = pattern.sub(_guard, text)
    return text, spans


def restore_caveman(text: str, spans: list) -> str:
    for index, span in enumerate(spans):
        text = text.replace(caveman_mark(index), span)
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


def build_dictionaries(codebook: dict) -> tuple:
    """Canonical roots/operators, plus retired glyphs expanded in a second
    pass so a retired meaning that mentions its replacement never re-expands."""
    roots = dict(codebook.get("verbs_and_states", {}))
    operators = dict(codebook.get("operators", {}))
    retired = dict(codebook.get("heavenly_stems_aliases", {}))
    retired.update(codebook.get("legacy_glyphs", {}))
    return roots, operators, retired


def decode(text: str, codebook: dict) -> str:
    roots, operators, retired = build_dictionaries(codebook)
    text = register_session_bindings(text, roots)
    text, caveman_spans = protect_caveman(text)
    text, spans = protect_ascii(text)
    text = expand_operators(text, operators)
    text = expand_glyphs(text, roots)
    text = expand_glyphs(text, retired)
    text = restore_ascii(text, spans)
    text = tidy(text)
    return restore_caveman(text, caveman_spans)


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


def uncompact(text: str, ledger: dict = None):
    """Reconstruct (root_object_or_None, leftover_prose) from a payload that
    may contain 设实= facts and 设表N= tables. Ledger-mode payloads (short
    headers, 设实=同, 袭 replays) require the ledger produced by the matching
    compact.py --ledger call. Returns (None, text) when no Tier-4 structures
    are present, or on any parse failure."""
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
                raw_fact = fact_match.group(1)
                if raw_fact == SAME_MARK:
                    if not ledger or ledger.get("remainder") is None:
                        raise ValueError("设实=同 requires the matching ledger")
                    facts = json.loads(ledger["remainder"])
                else:
                    facts = json.loads(raw_fact)
                current = None
                index += 1
            elif table_match:
                structured = True
                path, cols_raw = table_match.group(1), table_match.group(2)
                bindings = {}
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
            elif ledger and LEDGER_HEADER.match(line):
                structured = True
                ledger_header = LEDGER_HEADER.match(line)
                path = ledger_header.group(1)
                entry = (ledger.get("tables") or {}).get(path)
                if not entry:
                    raise ValueError(f"ledger header without entry: {path}")
                bindings = {
                    alias: value
                    for value, alias in (entry.get("bindings") or {}).items()
                }
                current = {
                    "path": path,
                    "cols": entry["cols"],
                    "defaults": entry["defaults"],
                    "rows": [],
                    "ledger_rows": entry.get("rows") or [],
                }
                tables.append(current)
                index += 1
            elif structured and current is not None and binding_match:
                bindings[binding_match.group(1)] = binding_match.group(2)
                index += 1
            elif CAVEMAN_ELISION.match(line):
                # Caveman elision lines are prose, never table rows: close the
                # current table so a following row cannot be misparsed.
                current = None
                prose.append(line)
                index += 1
            elif structured and current is not None and line.strip() != "":
                repeat_match = REPEAT_SUFFIX.search(line)
                repeat = 1
                if repeat_match:
                    repeat = int(repeat_match.group(1))
                    line = line[: repeat_match.start()]
                replay_rows = None
                if line == REPLAY_MARK:
                    ledger_rows = current.get("ledger_rows") or []
                    position = len(current["rows"])
                    if position + repeat > len(ledger_rows):
                        raise ValueError("袭 replay out of ledger range")
                    replay_rows = ledger_rows[position : position + repeat]
                cols, defaults = current["cols"], current["defaults"]
                for step in range(repeat):
                    row_line = replay_rows[step] if replay_rows is not None else line
                    cells = [decode_cell(c, bindings) for c in split_row(row_line)]
                    while len(cells) < len(cols):
                        raw_default = defaults[len(cells)]
                        cells.append(
                            decode_cell(raw_default, bindings)
                            if raw_default is not None
                            else None
                        )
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

    ledger_path = None
    args = []
    index = 1
    while index < len(sys.argv):
        arg = sys.argv[index]
        if arg == "--ledger":
            index += 1
            ledger_path = sys.argv[index]
        elif arg.startswith("--ledger="):
            ledger_path = arg.split("=", 1)[1]
        else:
            args.append(arg)
        index += 1

    ledger = None
    if ledger_path:
        ledger_file = Path(ledger_path)
        if not ledger_file.exists():
            print(f"ledger file not found: {ledger_path}", file=sys.stderr)
            return 2
        with open(ledger_file, "r", encoding="utf-8") as fh:
            ledger = json.load(fh)

    if args:
        candidate = Path(args[0])
        if candidate.exists():
            payload = candidate.read_text(encoding="utf-8")
        else:
            payload = " ".join(args)
    elif not sys.stdin.isatty():
        payload = sys.stdin.read()
    else:
        print(__doc__)
        return 1

    if not payload.strip():
        print("No input provided.", file=sys.stderr)
        return 1

    root, prose = uncompact(payload, ledger)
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
