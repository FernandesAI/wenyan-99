#!/usr/bin/env python3
"""Lossless round-trip property test for the wenyan-99 Tier-4 dialect.

Asserts decode(compact(x)) == x across a corpus of adversarial payloads:
nested objects, unicode, numeric-looking strings, quoted commas, floats,
nulls, empty containers, and >10-column tables.
"""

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
    ]
    return cases


def main() -> int:
    failures = 0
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
    if failures:
        print(f"FAILED: {failures}/{len(cases)} cases")
        return 1
    print(f"lossless round-trip OK ({len(cases)} cases)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
