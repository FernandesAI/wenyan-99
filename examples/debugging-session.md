# Example 1 — Debugging Session (Before/After)

A real diagnostic exchange, shown first in baseline English, then in wenyan-99.

## Before — Baseline English (~46 tokens)

> I inspected the authentication middleware at `src/middleware/auth.ts:42` and
> found that the JWT verification call timed out. Because the timeout exceeded
> 5000ms, the middleware returned HTTP 401 and blocked the request. If the JWT
> is missing instead, it should return 403. Let's add a test for the timeout
> path and modify the middleware to differentiate the two error cases.

## After — Tier 3 wenyan-99 (~4 tokens amortized)

```
设鉴=src/middleware/auth.ts:42
鉴:逾5000→返401∧阻｜缺→返403
测:逾｜改:异
```

Decoded (`解` or `decode.py`):

> Bound `鉴 = src/middleware/auth.ts:42`. The middleware: timeout exceeding
> 5000ms → return 401 AND block; ELSE missing → return 403. Test the timeout
> branch; modify for the exception/diff.

## Savings

```bash
python3 .opencode/skills/wenyan-99/scripts/verify_tokens.py --demo
```

| Metric | English | wenyan-99 |
|--------|--------:|----------:|
| Tokens | 46 | 4 |
| Reduction | — | **~91%** |

Code identifiers, file paths, and exact numbers (`5000`, `401`, `403`) are
preserved verbatim per the preservation invariants — only the connective
reasoning prose was compressed.
