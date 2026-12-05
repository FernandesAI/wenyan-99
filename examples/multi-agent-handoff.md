# Example 2 — Multi-Agent Handoff (Codebook Compression Walkthrough)

Two agents exchange a diagnostic plan. The receiving agent only needs the
compressed stream — the codebook does the rest.

## Turn 1 — Planner agent emits bindings + plan

```
设甲=services/api/src/routes/orders.ts
设乙=services/api/src/db/migrations/004_add_index.ts
甲:测→异∃∨慢查
故:增乙 索引:user_id,created_at
若:测成 则:删甲:冗
```

Decoded:

> Bound `甲 = services/api/src/routes/orders.ts`,
> `乙 = services/api/src/db/migrations/004_add_index.ts`.
> 甲: test → an exception exists OR slow query. Therefore: add 乙, index on
> (user_id, created_at). If the test succeeds then: remove the redundant block
> in 甲.

## Turn 2 — Executor agent replies (binding already in codebook)

```
乙:成
甲:测 皆成
∴:删甲:冗 已改
```

Decoded:

> 乙: success. 甲: tests, all pass. Therefore: the redundant block in 甲 has
> been modified/removed.

## Why the handoff gets cheaper every turn

All counts measured with `tiktoken` (`o200k_base`):

| Exchange | English | wenyan-99 | Reduction |
|----------|--------:|----------:|----------:|
| Turn 1 (bindings paid here) | 66 | 61 | ~8% |
| Turn 2 (bindings already paid) | 36 | 21 | **~42%** |
| Turns 1+2 combined | 102 | 82 | ~20% |

- The heavy strings (`services/api/src/...`) were paid **once** in Turn 1 via
  `设`; from then on every mention costs 1–2 tokens (`甲`, `乙`) while English
  re-spells the full 8–9-token path each time.
- Turn 2 shows the crossover: 42% saved in a single exchange. In a real
  session with more turns, the gap keeps widening — path-heavy exchanges
  amortize past 75%, and longer schema bindings push higher.
- Any human joining the thread sends `解` or runs
  `python3 .opencode/skills/wenyan-99/scripts/decode.py` to expand the stream
  locally at zero model cost.
