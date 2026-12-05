#!/usr/bin/env python3
"""wenyan-99 reproducible mixed-workload benchmark.

Compares token counts on a realistic agent workload: incident prose
(Tier 1-3 dialect) plus structured tool output (Tier 4 表 dialect).
Uses exact tiktoken o200k_base counts when tiktoken is installed,
otherwise a conservative estimator.

Usage:
    python3 bench.py [--records N]
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compact
import decode

try:
    import tiktoken

    _ENCODING = tiktoken.get_encoding("o200k_base")

    def count_tokens(text: str) -> int:
        return len(_ENCODING.encode(text))

    TOKENIZER = "tiktoken o200k_base (exact)"
except ImportError:
    TOKENIZER = "fallback estimator (pip install tiktoken for exact counts)"

    def count_tokens(text: str) -> int:
        cjk = len(re.findall(r"[\u3400-\u9fff\uf900-\ufaff]", text))
        words = len(re.findall(r"[A-Za-z0-9_.:/\-]+", text))
        symbols = len(re.findall(r"[→∧∨¬∀∃∵∴｜≠=><]", text))
        return cjk + words + symbols


PROSE_BASELINE = (
    "The deployment pipeline failed during the integration test stage. Three "
    "tests exceeded the 5000ms timeout, so the runner blocked the merge and "
    "returned exit code 1. The database migration 004_add_index is missing in "
    "the staging environment; add it there, then rerun the full test suite. "
    "If all tests pass, redeploy the service to production and update the "
    "deployment log with the new version."
)

PROSE_WENYAN = (
    "设环=staging 设迁=004_add_index\n"
    "测:3逾5000→阻∧返1\n"
    "因:缺迁@环 故:增迁,再测\n"
    "若:皆成 则:返0,改log"
)


def make_traffic(records: int) -> dict:
    routes = ["/api/login", "/api/orders", "/api/pay", "/api/users"]
    errors = [None, "upstream timeout", "invalid token"]
    return {
        "meta": {"service": "edge-gateway", "window_s": 60, "truncated": False},
        "requests": [
            {
                "request_id": f"req-{index:05d}",
                "route": routes[index % len(routes)],
                "status": [200, 401, 403, 500][index % 4],
                "latency_ms": 12 + (index * 7) % 480,
                "cache_hit": index % 2 == 0,
                "error": errors[index % 3],
            }
            for index in range(records)
        ],
    }


def make_id_heavy(records: int) -> dict:
    import random

    rng = random.Random(11)
    routes = ["/api/v1/orders/list", "/api/v1/orders/detail", "/api/v1/users/profile"]
    return {
        "service": "edge-gateway",
        "requests": [
            {
                "trace_id": "4bf92f3577b34da6a3ce929d0e0e47%06d" % index,
                "http_route": routes[index % 3],
                "http_status": 200 if rng.random() < 0.92 else rng.choice([401, 500]),
                "cache_hit": rng.random() < 0.9,
                "error_message": (
                    None if rng.random() < 0.94 else "upstream timeout after 5000ms"
                ),
                "region": "us-east-1",
            }
            for index in range(records)
        ],
    }


def make_redundant(records: int) -> dict:
    import random

    rng = random.Random(3)
    routes = ["/api/v1/orders/list", "/api/v1/orders/detail", "/api/v1/users/profile"]
    return {
        "service": "edge-gateway",
        "window": "60s",
        "requests": [
            {
                "http_route": routes[index % 3],
                "http_status": 200 if rng.random() < 0.9 else rng.choice([401, 500]),
                "duration_ms": rng.choice([12, 18, 25, 31, 44]),
                "cache_hit": rng.random() < 0.9,
                "error_message": (
                    None if rng.random() < 0.9 else "upstream timeout after 5000ms"
                ),
                "region": "us-east-1",
            }
            for index in range(records)
        ],
    }


def make_poll(prev: dict) -> dict:
    """A follow-up tool call in the same session: same schema, most rows
    unchanged, a fraction drifted."""
    import random

    rng = random.Random(7)
    rows = [dict(row) for row in prev["requests"]]
    for row in rows:
        if rng.random() >= 0.8:
            row["http_status"] = rng.choice([401, 500])
            row["duration_ms"] = rng.choice([12, 18, 25, 31, 44, 63])
            row["cache_hit"] = rng.random() < 0.9
            row["error_message"] = (
                None if rng.random() < 0.9 else "upstream timeout after 5000ms"
            )
    return {"service": prev["service"], "window": prev["window"], "requests": rows}


def line(label: str, baseline: int, compressed: int) -> str:
    reduction = (1 - compressed / baseline) * 100 if baseline else 0.0
    return f"{label:<28} {baseline:>6} -> {compressed:>6} tokens  ({reduction:5.1f}% saved)"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--records", type=int, default=40)
    args = parser.parse_args()

    adversarial = make_traffic(args.records)
    redundant = make_redundant(60)

    prose_base, prose_wen_count = count_tokens(PROSE_BASELINE), count_tokens(PROSE_WENYAN)

    def scenario(payload):
        baseline = json.dumps(payload, indent=2, ensure_ascii=False)
        packed = compact.compact(payload)
        root, prose = decode.uncompact(packed)
        assert root == payload, "Tier-4 round-trip is not lossless"
        assert not prose.strip(), "unexpected prose leftover"
        return count_tokens(baseline), count_tokens(packed)

    adv_base, adv_wen = scenario(adversarial)
    red_base, red_wen = scenario(redundant)
    id_heavy = make_id_heavy(200)
    id_base, id_wen = scenario(id_heavy)

    ledger = None
    packed_first, ledger = compact.compact_ledger(redundant, ledger)
    assert decode.uncompact(packed_first, ledger)[0] == redundant
    repeat = {
        "service": redundant["service"],
        "window": redundant["window"],
        "requests": [dict(row) for row in redundant["requests"]],
    }
    packed_repeat, ledger = compact.compact_ledger(repeat, ledger)
    assert decode.uncompact(packed_repeat, ledger)[0] == repeat
    repeat_tokens = count_tokens(packed_repeat)
    poll = make_poll(redundant)
    packed_poll, ledger = compact.compact_ledger(poll, ledger)
    assert decode.uncompact(packed_poll, ledger)[0] == poll
    poll_tokens = count_tokens(packed_poll)

    print(f"tokenizer: {TOKENIZER}")
    print(line("prose (Tier 1-3)", prose_base, prose_wen_count))
    print(line(f"tool output, adversarial ({args.records} recs)", adv_base, adv_wen))
    print(line("tool output, redundant (60 recs)", red_base, red_wen))
    print(line("tool output, id-heavy (200 recs)", id_base, id_wen))
    print(line("session, identical repeat call", red_base, repeat_tokens))
    print(line("session, poll w/ 20% drift", red_base, poll_tokens))
    print("note: savings are entropy-bound; unique IDs/values are irreducible losslessly")
    return 0


if __name__ == "__main__":
    sys.exit(main())
