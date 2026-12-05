# Example 2 — Multi-Agent Handoff (Codebook Compression Walkthrough)

Two agents exchange a diagnostic plan. The receiving agent only needs the
compressed stream — the codebook does the rest.

## Turn 1 — Planner agent emits bindings + plan

```
设§1=services/api/src/routes/orders.ts
设§2=services/api/src/db/migrations/004_add_index.ts
§1:测→异有∨慢查
故:增§2 索引:user_id,created_at
若:测成 则:删§1:冗
```

Decoded:

> Bound `§1 = services/api/src/routes/orders.ts`,
> `§2 = services/api/src/db/migrations/004_add_index.ts`.
> §1: test → an exception exists OR slow query. Therefore: add §2, index on
> (user_id, created_at). If the test succeeds then: remove the redundant block
> in §1.

## Turn 2 — Executor agent replies (binding already in codebook)

```
§2:成
§1:测 皆成
故:删§1:冗 已改
```

Decoded:

> §2: success. §1: tests, all pass. Therefore: the redundant block in §1 has
> been modified/removed.

## Why the handoff gets cheaper every turn

All counts measured with `tiktoken` (`o200k_base`):

| Exchange | English | wenyan-99 | Reduction |
|----------|--------:|----------:|----------:|
| Turn 1 (bindings paid here) | 67 | 65 | ~3% |
| Turn 2 (bindings already paid) | 27 | 23 | **~15%** |
| Turns 1+2 combined | 94 | 89 | ~5% |

- The heavy strings (`services/api/src/...`) were paid **once** in Turn 1 via
  `设`; from then on every mention costs 2 tokens (`§1`, `§2`) while English
  re-spells the full 8–9-token path each time.
- Alias slots `§N` cost 2 tokens each so the same stream measures identically
  on every tokenizer; the previous Heavenly Stems were 1 token on `o200k_base`
  but 2 on `cl100k_base`, which made the savings figure depend on the model.
  These two turns are short, so the price is visible; the win comes from
  repetition in longer sessions, where the gap keeps widening.
- Any human joining the thread sends `解` or runs
  `python3 .opencode/skills/wenyan-99/scripts/decode.py` to expand the stream
  locally at zero model cost.
