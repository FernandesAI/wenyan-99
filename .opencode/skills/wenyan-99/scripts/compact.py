#!/usr/bin/env python3
"""wenyan-99 Tier-4 structured dialect compressor.

Losslessly converts JSON into the wenyan-99 表 (header-once positional table)
notation. The inverse is scripts/decode.py; scripts/selftest.py enforces the
property decode(compact(x)) == x on a corpus of edge cases.

Space savers applied per table, all restored exactly by the decoder:
- repeated safe string values are bound once (设<char>=value) and referenced
  by a single 1-token alias char in cells (子辰午未申一二三四五六七八九十上中下天心)
- shared value prefixes are bound once and referenced as <alias><suffix>
- columns are labelled §1..§10 (2 tokens each, identical on every tokenizer)
- the column with a dominant default value is moved last and declared in the
  header (col=default); rows truncate trailing default cells and the decoder
  pads them back
- consecutive identical rows collapse to <row> 重N

Session ledger (--ledger <file>): schema, bindings, the non-tabular remainder
and the previous call's rendered rows are persisted across calls, so a
repeated tool call emits only a short header plus rows: 设实=同 marks an
unchanged remainder, 袭 replays a row unchanged from the ledger (collapsible
to 袭 重N by run-length encoding). Ledger-mode payloads decode only with the
same --ledger file; without it decode.py falls back safely. The ledger
guarantee is decode(compact(x, L), L) == x.

Usage:
    python3 compact.py payload.json [--ledger file]
    cat payload.json | python3 compact.py [--ledger file]
"""

import json
import re
import sys
from collections import Counter
from pathlib import Path

STEMS = [f"§{index}" for index in range(1, 11)]
VALUE_ALIASES = "子辰午未申一二三四五六七八九十上中下天心"
SAFE_BARE = re.compile(r"[A-Za-z0-9_.:/@# \-]*")
NUMERIC = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?$")
RESERVED = {"true", "false", "null", "空", "真", "假", "重", "袭", "同"}
DEFAULT_COVERAGE = 0.5
MIN_BIND_LEN = 6
MIN_PREFIX_LEN = 8
REPEAT_MARK = "重"
REPLAY_MARK = "袭"
SAME_MARK = "同"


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


def allocate(bindings: dict, used: set):
    if len(bindings) >= len(VALUE_ALIASES):
        return None
    for alias in VALUE_ALIASES:
        if alias not in used:
            return alias
    return None


def render_table(path: str, rows: list, number: int, stored: dict = None):
    """Render one table. Returns (lines, plain_rows, cols, defaults,
    bindings) where plain_rows are the pre-replay, pre-run-length rendered
    rows (the state persisted in the ledger and replayed by position)."""
    stored = stored or {}
    ledger_mode = bool(stored) and set(stored.get("cols", [])) == set(rows[0].keys())
    if ledger_mode:
        keys = list(stored["cols"])
        defaults = list(stored.get("defaults", []))
    else:
        keys = list(rows[0].keys())
        defaults = None
    cells = [[encode_cell(row[key]) for key in keys] for row in rows]

    bindings: dict = dict(stored.get("bindings", {}))
    used = set(bindings.values())
    frequencies: Counter = Counter()
    for row in cells:
        for cell in row:
            if is_bindable(cell):
                frequencies[cell] += 1
    for value, count in frequencies.items():
        if count >= 2 and value not in bindings:
            alias = allocate(bindings, used)
            if alias is None:
                break
            bindings[value] = alias
            used.add(alias)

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
        if prefix and prefix not in bindings:
            alias = allocate(bindings, used)
            if alias is None:
                break
            bindings[prefix] = alias
            used.add(alias)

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

    if not ledger_mode:
        column_stats = []
        for index in range(len(keys)):
            column = [row[index] for row in cells]
            top, count = Counter(column).most_common(1)[0]
            usable = count / len(column) >= DEFAULT_COVERAGE and "," not in top
            coverage = count / len(column) if usable else 0.0
            column_stats.append((coverage, index, top if usable else None))
        order = sorted(range(len(keys)), key=lambda j: (column_stats[j][0], j))
        keys = [keys[j] for j in order]
        cells = [[row[j] for j in order] for row in cells]
        defaults = [column_stats[j][2] for j in order]

    cols_spec = []
    for index, key in enumerate(keys):
        alias = STEMS[index] if index < len(STEMS) else key
        spec = f"{alias}:{key}"
        if defaults[index] is not None:
            spec += f"={defaults[index]}"
        cols_spec.append(spec)

    stored_rows = stored.get("rows", [])
    plain = []
    expanded = []
    for position, row in enumerate(cells):
        last = len(row) - 1
        while last > 0 and defaults[last] is not None and row[last] == defaults[last]:
            last -= 1
        rendered = ",".join(row[: last + 1])
        if re.search(r"\s" + REPEAT_MARK + r"\d+$", rendered):
            row = list(row)
            row[last] = json.dumps(row[last], ensure_ascii=False)
            rendered = ",".join(row[: last + 1])
        plain.append(rendered)
        expanded.append(
            REPLAY_MARK
            if position < len(stored_rows) and rendered == stored_rows[position]
            else rendered
        )

    lines = []
    if ledger_mode:
        lines.append(f"设表{number}={path}")
    else:
        lines.append(f"设表{number}={path}={','.join(cols_spec)}")
    stored_alias_values = set((stored.get("bindings") or {}).values())
    for value, alias in bindings.items():
        if not ledger_mode or alias not in stored_alias_values:
            lines.append(f"设{alias}={value}")

    index = 0
    while index < len(expanded):
        run = 1
        while index + run < len(expanded) and expanded[index + run] == expanded[index]:
            run += 1
        if run >= 2:
            lines.append(f"{expanded[index]} {REPEAT_MARK}{run}")
        else:
            lines.append(expanded[index])
        index += run
    return lines, plain, keys, defaults, bindings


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


def ledger_entry(ledger: dict, path: str) -> dict:
    if not ledger:
        return {}
    return (ledger.get("tables") or {}).get(path) or {}


def compact_ledger(obj, ledger: dict = None):
    """Compress obj, optionally reusing a previous call's ledger. Returns
    (payload, new_ledger); new_ledger is the state to persist for the next
    call."""
    tables: list = []
    if isinstance(obj, list) and is_tabular(obj):
        lines, plain, cols, defaults, bindings = render_table(
            "$", obj, 1, ledger_entry(ledger, "$")
        )
        new_ledger = {
            "remainder": None,
            "tables": {
                "$": {
                    "cols": cols,
                    "defaults": defaults,
                    "bindings": bindings,
                    "rows": plain,
                }
            },
        }
        return "\n".join(lines), new_ledger
    remainder = collect_tables(obj, "", tables)
    remainder_str = json.dumps(remainder, separators=(",", ":"), ensure_ascii=False)
    lines = []
    if ledger is not None and ledger.get("remainder") == remainder_str:
        lines.append("设实=" + SAME_MARK)
    else:
        lines.append("设实=" + remainder_str)
    new_tables = {}
    for index, (path, rows) in enumerate(tables, 1):
        t_lines, plain, cols, defaults, bindings = render_table(
            path, rows, index, ledger_entry(ledger, path)
        )
        lines.extend(t_lines)
        new_tables[path] = {
            "cols": cols,
            "defaults": defaults,
            "bindings": bindings,
            "rows": plain,
        }
    new_ledger = {"remainder": remainder_str, "tables": new_tables}
    return "\n".join(lines), new_ledger


def compact(obj, ledger: dict = None) -> str:
    return compact_ledger(obj, ledger)[0]


def parse_args(argv: list):
    ledger_path = None
    rest = []
    index = 0
    while index < len(argv):
        arg = argv[index]
        if arg == "--ledger":
            index += 1
            ledger_path = argv[index]
        elif arg.startswith("--ledger="):
            ledger_path = arg.split("=", 1)[1]
        else:
            rest.append(arg)
        index += 1
    return ledger_path, rest


def main() -> int:
    ledger_path, args = parse_args(sys.argv[1:])
    if args:
        raw = Path(args[0]).read_text(encoding="utf-8")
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
    ledger = None
    if ledger_path and Path(ledger_path).exists():
        with open(ledger_path, "r", encoding="utf-8") as fh:
            ledger = json.load(fh)
    payload, new_ledger = compact_ledger(obj, ledger)
    if ledger_path:
        with open(ledger_path, "w", encoding="utf-8") as fh:
            json.dump(new_ledger, fh, ensure_ascii=False, indent=1)
    print(payload)
    return 0


if __name__ == "__main__":
    sys.exit(main())
