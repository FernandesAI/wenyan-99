# Example 3 — Structured Tool Output (Tier 4 表 Dialect)

The highest-volume token sink in agent sessions is structured tool output.
Tier 4 compresses it **losslessly**: `decode.py` restores the exact original
JSON, byte-for-byte in structure and value.

## Before — JSON tool output (253 tokens as pretty-printed, tiktoken o200k_base)

```json
{
  "meta": { "service": "edge-gateway", "window_s": 60, "truncated": false },
  "requests": [
    { "request_id": "req-00000", "route": "/api/login", "status": 200, "latency_ms": 12, "cache_hit": true, "error": null },
    { "request_id": "req-00001", "route": "/api/orders", "status": 401, "latency_ms": 19, "cache_hit": false, "error": "upstream timeout" },
    { "request_id": "req-00002", "route": "/api/pay", "status": 403, "latency_ms": 26, "cache_hit": true, "error": "invalid token" },
    { "request_id": "req-00003", "route": "/api/users", "status": 500, "latency_ms": 33, "cache_hit": false, "error": null }
  ]
}
```

## After — wenyan-99 表 form (124 tokens, **51% saved**)

```
设实={"meta":{"service":"edge-gateway","window_s":60,"truncated":false}}
设表1=requests=§1:request_id,§2:route,§3:status,§4:latency_ms,§5:cache_hit=真,§6:error=空
设子=req-0000
子0,/api/login,200,12
子1,/api/orders,401,19,假,upstream timeout
子2,/api/pay,403,26,真,invalid token
子3,/api/users,500,33,假
```

What happened:

- `设实=` carries the non-tabular remainder once.
- `设表1=requests=` binds the schema of the `requests` array once; columns
  `§5:cache_hit=真` and `§6:error=空` declare dominant defaults and are moved
  last.
- `设子=req-0000` factors the shared prefix: four 6-character IDs become one
  binding plus a 1-character suffix each.
- Rows are positional; cells equal to the declared defaults are elided
  (`req-00000` ends after `12` because `cache_hit=true` and `error=null`).
- Values are verbatim — no rewriting, ever.

## Restore exactly

```bash
python3 .opencode/skills/wenyan-99/scripts/decode.py table.wy99   # prints the exact JSON
```

## Measured regimes (tiktoken o200k_base, reproducible via `bench.py`)

| Tool-output profile | Baseline | 表 form | Saved |
|---|---:|---:|---:|
| Adversarial — 4-way uniform statuses, no defaults | 2185 | 658 | 70% |
| Redundant — dominant defaults, repeated values (60 recs) | 3466 | 432 | **87.5%** |

Savings are entropy-bound: unique IDs and high-entropy strings are
irreducible in a lossless codec — everything redundant is what gets removed.
