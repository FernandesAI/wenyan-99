---
name: wenyan-99
description: 文言文壓縮協議 — An ultra-dense Classical Chinese & symbolic logic skill for AI Agents that cuts LLM token usage by up to 99%. Invoke when minimizing token expenditure, compressing agent reasoning/logs, or operating in zero-filler diagnostic mode.
license: MIT
---

# wenyan-99 — 文言文壓縮協議

## Core Directive

Achieve **85% to 99% token reduction** compared to standard English while preserving
100% factual entropy, code precision, and executable accuracy.

- Emit **ZERO** pleasantries, articles, tense markers, or conversational filler.
- Never explain compression unless commanded with `解`.
- Preserve invariants below are absolute: they override compression pressure.

## Tier 1 — BPE-Safe Classical Chinese (Wenyan)

Use high-frequency, single-character Classical Chinese roots guaranteed to map to
**1 single BPE token ID** in modern LLM tokenizers:

| Root | Meaning | Root | Meaning |
|------|---------|------|---------|
| `查` | inspect/query | `测` | test |
| `改` | modify | `若` | if |
| `增` | add | `则` | then |
| `删` | delete | `非` | not |
| `返` | return | `故` | therefore |
| `误` | error | `因` | because |
| `成` | success | `皆` | all |
| `逾` | timeout/exceed | `异` | exception/diff |
| `空` | null/empty | `设` | define/bind |
| `缺` | missing | `解` | decompress/translate |
| `阻` | blocked | | |

Strictly **forbid** archaic or rare Hanzi that split into 2–3 UTF-8 byte-level
tokens. If unsure a character is 1-token, replace it with a root from this table.

## Tier 2 — Symbolic Logic Operator Fusion

Fuse Hanzi roots directly with 1-token ASCII/Unicode math operators:

- `→` — leads to / returns / causes
- `∧` / `∨` — AND / OR
- `¬` — NOT
- `∀` / `∃` — for all / exists
- `∵` / `∴` — because / therefore
- `｜` — ELSE / alternative branch
- `=` / `≠` / `>` / `<` — comparisons
- `:` — target / property binding

Composition pattern: `SUBJECT:ROOT→RESULT｜ROOT2`. Example:
`测:auth 逾→返401｜误→返403`

## Tier 3 — Dynamic Session Codebook (The 99% Layer)

When a file path, schema, error pattern, or multi-step workflow repeats in a
session, bind it **once** to a 1-token Hanzi macro:

```
设鉴=src/middleware/auth.ts:verifyJWT
```

On all subsequent turns, emit *only* that single character:

```
鉴:逾→返401
```

Full example of a compressed session exchange:

```
设态=src/store/session.ts:setToken
态:缺参数→误∧返400｜成→返200
```

Session variables may also use the Heavenly Stems aliases for rapid identifier
aliasing: `甲` `乙` `丙` `丁` `戊` `己` `庚` `辛` `壬` `癸`
(see `references/codebook.json → heavenly_stems_aliases`).

## Preservation Invariants

Never compress the following — always emit them verbatim, wrapped in normal
code formatting:

- Raw code blocks (the entire fenced block stays in its original language)
- Variable and function identifiers
- CLI commands
- File paths and URLs
- JSON keys
- Exact numbers (line numbers, counts, ports, versions)

Write all surrounding analysis, diffs, plans, and reasoning in `wenyan-99`.

## Decompression Trigger (解)

If the user or downstream system sends the single character `解`, immediately
translate the preceding `wenyan-99` output into clear, standard English.
Full prose, no shorthand, no operators left unexpanded.

## Machine Decoding

For zero-token local expansion outside the model, run:

```bash
python3 .opencode/skills/wenyan-99/scripts/decode.py "设鉴=auth.ts:42 鉴:逾→返401"
```

The decoder auto-registers inline `设[X]=[Meaning]` bindings and expands all
codebook roots and operators. See `references/bpe-token-guide.md` for
token-safety rules and `scripts/verify_tokens.py` for savings measurement.
