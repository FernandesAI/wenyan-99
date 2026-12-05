#!/usr/bin/env python3
"""wenyan-99 Tier-4 structured dialect compressor.

Losslessly converts JSON into the wenyan-99 表 (header-once positional table)
notation. The inverse is scripts/decode.py; scripts/selftest.py enforces the
property decode(compact(x)) == x on a corpus of edge cases.

Space savers applied per table, all restored exactly by the decoder:
- repeated safe string values are bound once (设<char>=value) and referenced
  by a single 1-token alias char in cells
- the column with a dominant default value is moved last and declared in the
  header (col=default); rows truncate trailing default cells and the decoder
  pads them back

Usage:
    python3 compact.py payload.json
    cat payload.json | python3 compact.py
"""

import json
import re
import sys
from collections import Counter
from pathlib import Path

STEMS = "甲乙丙丁戊己庚辛壬癸"
VALUE_ALIASES = "子辰午未申一二三四五六七八九十上中下天心"
SAFE_BARE = re.compile(r"[A-Za-z0-9_.:/@# \-]*")
NUMERIC = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?$")
RESERVED = {"true", "false", "null", "空", "真", "假"}
DEFAULT_COVERAGE = 0.5
MIN_BIND_LEN = 6
MIN_PREFIX_LEN = 8
REPEAT_MARK = "重"


def encode_cell(value) -> str:
    if value is None:
        return "空"
    if value is True:
        return "真"
    if value is False:
        return "假"
    if isinstance(value, (int, float)):
        return json.dumps(value)
    if isinstance(value, str):
        if (
            value != ""
            and SAFE_BARE.fullmatch(value)
            and not NUMERIC.fullmatch(value)
            and value not in RESERVED
        ):
            return value
        return json.dumps(value, ensure_ascii=False)
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def is_bindable(encoded: str) -> bool:
    return (
        len(encoded) >= MIN_BIND_LEN
        and SAFE_BARE.fullmatch(encoded) is not None
        and NUMERIC.fullmatch(encoded) is None
        and encoded not in RESERVED
    )


def is_tabular(items) -> bool:
    if not items or not all(isinstance(i, dict) for i in items):
        return False
    keys = set(items[0])
    if not keys:
        return False
    for key in keys:
        if not (
            isinstance(key, str)
            and key.isascii()
            and all(c not in ",:=." for c in key)
        ):
            return False
    return all(set(i) == keys for i in items)


def common_prefix(values: list) -> str:
    if not values:
        return ""
    prefix = values[0]
    for value in values[1:]:
        while not value.startswith(prefix):
            prefix = prefix[:-1]
            if len(prefix) < MIN_PREFIX_LEN:
                return ""
    return prefix if len(prefix) >= MIN_PREFIX_LEN else ""


def render_table(path: str, rows: list, number: int) -> str:
    keys = list(rows[0].keys())
    cells = [[encode_cell(row[key]) for key in keys] for row in rows]

    frequencies: Counter = Counter()
    for row in cells:
        for cell in row:
            if is_bindable(cell):
                frequencies[cell] += 1
    bindings = {}
    for value, count in frequencies.items():
        if count >= 2 and len(bindings) < len(VALUE_ALIASES):
            bindings[value] = VALUE_ALIASES[len(bindings)]

    alias_chars = set(bindings.values())
    for column in range(len(keys)):
        unbound = [
            row[column]
            for row in cells
            if row[column] not in bindings and row[column][0] not in alias_chars
        ]
        if len(set(unbound)) < 2:
            continue
        prefix = common_prefix(unbound)
        if prefix and len(bindings) < len(VALUE_ALIASES) and prefix not in bindings:
            bindings[prefix] = VALUE_ALIASES[len(bindings)]

    if bindings:
        def resolve(encoded: str) -> str:
            if encoded in bindings:
                return bindings[encoded]
            for value, alias in bindings.items():
                rest = encoded[len(value):]
                if encoded.startswith(value) and rest and SAFE_BARE.fullmatch(rest):
                    return alias + rest
            return encoded

        cells = [[resolve(cell) for cell in row] for row in cells]

    column_stats = []
    for index in range(len(keys)):
        column = [row[index] for row in cells]
        top, count = Counter(column).most_common(1)[0]
        usable = count / len(column) >= DEFAULT_COVERAGE and "," not in top
        coverage = count / len(column) if usable else 0.0
        column_stats.append((coverage, index, top if usable else None))
    order = sorted(range(len(keys)), key=lambda j: (column_stats[j][0], j))

    new_keys = [keys[j] for j in order]
    new_cells = [[row[j] for j in order] for row in cells]
    defaults = [column_stats[j][2] for j in order]

    cols_spec = []
    for index, key in enumerate(new_keys):
        alias = STEMS[index] if index < len(STEMS) else key
        spec = f"{alias}:{key}"
        if defaults[index] is not None:
            spec += f"={defaults[index]}"
        cols_spec.append(spec)

    lines = [f"设表{number}={path}={','.join(cols_spec)}"]
    for value, alias in bindings.items():
        lines.append(f"设{alias}={value}")
    rendered = []
    for row in new_cells:
        last = len(row) - 1
        while last > 0 and defaults[last] is not None and row[last] == defaults[last]:
            last -= 1
        rendered.append(",".join(row[: last + 1]))

    index = 0
    while index < len(rendered):
        run = 1
        while index + run < len(rendered) and rendered[index + run] == rendered[index]:
            run += 1
        if run >= 2:
            lines.append(f"{rendered[index]} {REPEAT_MARK}{run}")
        else:
            lines.append(rendered[index])
        index += run
    return "\n".join(lines)


def collect_tables(node, path: str, tables: list):
    """Rebuild the document with tabular arrays removed, recording each as
    (dotted path, rows). Tables are never searched inside cell values."""
    if isinstance(node, dict):
        rebuilt = {}
        for key, value in node.items():
            child_path = f"{path}.{key}" if path else key
            if isinstance(value, list) and is_tabular(value):
                tables.append((child_path, value))
            elif isinstance(value, (dict, list)):
                rebuilt[key] = collect_tables(value, child_path, tables)
            else:
                rebuilt[key] = value
        return rebuilt
    return node


def compact(obj) -> str:
    tables: list = []
    if isinstance(obj, list) and is_tabular(obj):
        return render_table("$", obj, 1)
    remainder = collect_tables(obj, "", tables)
    lines = ["设实=" + json.dumps(remainder, separators=(",", ":"), ensure_ascii=False)]
    for index, (path, rows) in enumerate(tables, 1):
        lines.append(render_table(path, rows, index))
    return "\n".join(lines)


def main() -> int:
    if len(sys.argv) > 1:
        raw = Path(sys.argv[1]).read_text(encoding="utf-8")
    elif not sys.stdin.isatty():
        raw = sys.stdin.read()
    else:
        print(__doc__)
        return 1
    try:
        obj = json.loads(raw)
    except json.JSONDecodeError as exc:
        print(f"compact.py expects valid JSON input: {exc}", file=sys.stderr)
        return 2
    print(compact(obj))
    return 0


if __name__ == "__main__":
    sys.exit(main())
