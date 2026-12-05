#!/usr/bin/env python3
"""Lossless round-trip property test for the wenyan-99 Tier-4 dialect.

Asserts decode(compact(x)) == x across a corpus of adversarial payloads:
nested objects, unicode, numeric-looking strings, quoted commas, floats,
nulls, empty containers, and >10-column tables.
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compact
import decode


def build_cases():
    cases = [
        401,
        1.5,
        "plain scalar root",
        True,
        None,
        [],
        {},
        {"empty_array": [], "empty_obj": {}, "msg": "ok"},
        {"status": 401, "path": "/api/x", "latency_ms": 342},
        [
            {"request_id": "r-1", "route": "/api/login", "status": 200, "cache": True},
            {"request_id": "r-2", "route": "/api/login", "status": 401, "cache": False},
            {"request_id": "r-3", "route": "/api/pay", "status": 403, "cache": True},
        ],
        {
            "a": 1,
            "b": [1, 2, 3],
            "c": {"d": [{"x": 1}, {"x": 2}], "e": "tail"},
            "f": None,
            "g": 0.1,
            "h": "1e-3",
            "i": "401",
            "j": "true",
            "k": "",
            "l": "comma, inside",
            "m": 'quote " inside',
            "n": "line\nbreak",
            "o": "中文 unicode 值",
            "p": {"nested": {"deep": [5, 6]}},
        },
        {"wide": [{"f0": 0, "f1": 1}, {"f0": 2, "f1": 3}]},
        [{f"f{index}": index for index in range(12)} for _ in range(2)],
        {
            "routes": [
                {"path": "/api/login", "ok": True, "note": "cached edge"},
                {"path": "/api/orders", "ok": True, "note": "cached edge"},
                {"path": "/api/login", "ok": False, "note": "cached edge"},
            ]
        },
        {
            "hits": [
                {"id": i, "region": "us-east-1", "cached": True, "err": None}
                for i in range(6)
            ]
        },
        {
            "mixed": [
                {"id": 1, "region": "us-east-1", "flag": True},
                {"id": 2, "region": "eu-west-1", "flag": True},
                {"id": 3, "region": "us-east-1", "flag": False},
            ]
        },
        {
            "spans": [
                {"trace_id": "4bf92f3577b34da6a3ce929d0e0e470001", "ok": True},
                {"trace_id": "4bf92f3577b34da6a3ce929d0e0e470002", "ok": True},
                {"trace_id": "4bf92f3577b34da6a3ce929d0e0e470003", "ok": False},
            ]
        },
        {
            "paths": [
                {"url": "/api/v1/orders/list", "n": 1},
                {"url": "/api/v1/orders/list", "n": 2},
                {"url": "/api/v1/orders/detail", "n": 3},
                {"url": "/api/v1/orders/list", "n": 4},
            ]
        },
        {
            "runs": [
                {"code": "A1", "level": "info"},
                {"code": "A1", "level": "info"},
                {"code": "A1", "level": "info"},
                {"code": "B2", "level": "warn"},
                {"code": "B2", "level": "warn"},
            ]
        },
        {
            "overlap": [
                {"u": "/api/login"},
                {"u": "/api/login"},
                {"u": "/api/login0001"},
                {"u": "/api/login0002"},
            ]
        },
        {
            "tables": [
                {"k": "alpha_one", "n": 1},
                {"k": "alpha_one", "n": 2},
                {"k": "alpha_one", "n": 3},
            ],
            "other": [
                {"k": "beta_two", "n": 1},
                {"k": "beta_two", "n": 2},
                {"k": "beta_two", "n": 3},
            ],
        },
        {"log": [{"line": "deploy done 重3", "lvl": "info"}]},
    ]
    return cases


def build_ledger_cases():
    base = {
        "service": "edge-gateway",
        "window": "60s",
        "requests": [
            {"route": "/api/v1/orders/list", "status": 200, "ms": 12},
            {"route": "/api/v1/orders/detail", "status": 200, "ms": 18},
            {"route": "/api/v1/orders/list", "status": 401, "ms": 25},
        ],
    }
    identical = {
        "service": "edge-gateway",
        "window": "60s",
        "requests": [
            {"route": "/api/v1/orders/list", "status": 200, "ms": 12},
            {"route": "/api/v1/orders/detail", "status": 200, "ms": 18},
            {"route": "/api/v1/orders/list", "status": 401, "ms": 25},
        ],
    }
    poll = {
        "service": "edge-gateway",
        "window": "60s",
        "requests": [
            {"route": "/api/v1/orders/list", "status": 200, "ms": 12},
            {"route": "/api/v1/orders/detail", "status": 500, "ms": 44},
            {"route": "/api/v1/orders/list", "status": 401, "ms": 25},
        ],
    }
    grown = {
        "service": "edge-gateway",
        "window": "60s",
        "requests": [
            {"route": "/api/v1/orders/list", "status": 200, "ms": 12},
            {"route": "/api/v1/orders/detail", "status": 200, "ms": 18},
            {"route": "/api/v1/orders/list", "status": 401, "ms": 25},
            {"route": "/api/v1/users/profile", "status": 200, "ms": 31},
        ],
    }
    reschema = {
        "service": "edge-gateway",
        "window": "60s",
        "requests": [
            {"route": "/api/v1/orders/list", "status": 200, "ms": 12, "ok": True},
            {"route": "/api/v1/orders/detail", "status": 200, "ms": 18, "ok": False},
        ],
    }
    root_table = [
        {"id": "req-00001", "ok": True},
        {"id": "req-00002", "ok": True},
    ]
    return [
        ("identical repeat", base, identical),
        ("poll drift", base, poll),
        ("grown rows", base, grown),
        ("schema change", base, reschema),
        ("root table repeat", root_table, root_table),
    ]


def caveman_checks() -> list:
    """Tier-5 fixtures: (name, mixed_input, must_contain)."""
    handle = "ccr_00b2769318645cb0c15f78f0c9fa9934"
    hexpart = handle.removeprefix("ccr_")
    elision = "… 37 lines elided (caveman): status=200 rate=0.92 p99=812ms"
    mixed = (
        "设鉴=auth.ts:verifyJWT\n"
        "查鉴:超→返401与阻\n"
        f"{elision}\n"
        f"handle: <<ccr:{hexpart}>>\n"
        f"设引=@{handle}\n"
        "引:异与故:查\n"
    )
    plain = f"plain English line with {handle} inside\n"
    raw = f"查:{handle} 故:查\n"
    legacy = "查鉴:逾→返401∧阻 ∵∴≠\n"
    duplicates = "1 2 3 5 6 7 4 4\n"
    return [
        (
            "mixed transcript",
            mixed,
            [handle, elision, f"<<ccr:{hexpart}>>", f"[caveman:{handle}]", "[inspect/query]"],
        ),
        ("plain line with handle", plain, [handle]),
        ("raw handle beside roots", raw, [handle, "[inspect/query]"]),
        ("retired glyphs still decode", legacy, ["timeout/exceed", "AND"]),
        ("duplicate ascii guards", duplicates, ["1 2 3 5 6 7 4 4"]),
    ]


def run_caveman_checks() -> int:
    failures = 0
    codebook = decode.load_codebook()
    for name, text, must_contain in caveman_checks():
        out = decode.decode(text, codebook)
        for expected in must_contain:
            if expected not in out:
                print(f"caveman {name}: missing {expected!r}")
                print("  got:", out)
                failures += 1
        for handle in re.findall(r"ccr_[0-9a-f]+", text):
            if text.count(handle) != out.count(handle):
                print(f"caveman {name}: handle {handle} count changed")
                failures += 1
        for line in text.splitlines():
            if line.startswith("…") and "caveman" in line and line not in out:
                print(f"caveman {name}: elision line altered")
                failures += 1
    return failures


def main() -> int:
    failures = run_caveman_checks()
    cases = build_cases()
    for index, case in enumerate(cases, 1):
        packed = compact.compact(case)
        root, prose = decode.uncompact(packed)
        if root != case:
            print(f"case {index}: round-trip mismatch")
            print("  packed:", packed)
            print("  got   :", root)
            failures += 1
            continue
        if prose.strip():
            print(f"case {index}: unexpected prose leftover: {prose!r}")
            failures += 1
            continue
        if compact.compact(case) != packed:
            print(f"case {index}: encoder not deterministic")
            failures += 1

    ledger = None
    for name, first, second in build_ledger_cases():
        packed_first, ledger = compact.compact_ledger(first, ledger)
        root, prose = decode.uncompact(packed_first, ledger)
        if root != first:
            print(f"ledger {name}: first-call round-trip mismatch")
            failures += 1
            continue
        packed_second, ledger = compact.compact_ledger(second, ledger)
        root, prose = decode.uncompact(packed_second, ledger)
        if root != second:
            print(f"ledger {name}: second-call round-trip mismatch")
            print("  packed:", packed_second)
            failures += 1
            continue
        if prose.strip():
            print(f"ledger {name}: unexpected prose leftover: {prose!r}")
            failures += 1

    if failures:
        print(f"FAILED: {failures} checks")
        return 1
    print(
        f"lossless round-trip OK ({len(cases)} cases, "
        f"{len(build_ledger_cases())} ledger sequences, "
        f"{len(caveman_checks())} caveman fixtures)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
