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

Use high-frequency, single-character Classical Chinese roots that measure at
**1 BPE token** when fused into a protocolled line (`o200k_base`, asserted by
`scripts/check_tokens.py` in CI):

| Root | Meaning | Root | Meaning |
|------|---------|------|---------|
| `查` | inspect/query | `测` | test |
| `改` | modify | `若` | if |
| `增` | add | `则` | then |
| `删` | delete | `非` | not |
| `返` | return | `故` | therefore |
| `误` | error | `因` | because |
| `成` | success | `皆` | all |
| `超` | timeout/exceed | `异` | exception/diff |
| `空` | null/empty | `设` | define/bind |
| `缺` | missing | `解` | decompress/translate |
| `阻` | blocked | | |

Strictly **forbid** archaic or rare Hanzi that split into 2–3 UTF-8 byte-level
tokens. If unsure a character is 1-token, replace it with a root from this table.

Every glyph above measures **exactly 1 token** fused to a neighbouring root
under `o200k_base` (`scripts/check_tokens.py`, CI). Older `cl100k_base`
tokenizers cost 2 tokens for some core roots: savings shrink, protocol works.
Retired glyphs (`逾 ∧ ∃ ∵ ∴ ≠`) still decode but are never emitted.

## Tier 2 — Symbolic Logic Operator Fusion

Fuse Hanzi roots directly with 1-token ASCII/Unicode math operators:

- `→` — leads to / returns / causes
- `与` / `∨` — AND / OR
- `¬` — NOT
- `∀` / `有` — for all / exists
- `因` / `故` — because / therefore (roots in Tier 1)
- `｜` — ELSE / alternative branch
- `=` / `>` / `<` — comparisons (`非` = not, `异` = diff)
- `:` — target / property binding

Composition pattern: `SUBJECT:ROOT→RESULT｜ROOT2`. Example:
`测:auth 超→返401｜误→返403`

## Tier 3 — Dynamic Session Codebook (The 99% Layer)

When a file path, schema, error pattern, or multi-step workflow repeats in a
session, bind it **once** to a 1-token Hanzi macro:

```
设鉴=src/middleware/auth.ts:verifyJWT
```

On all subsequent turns, emit *only* that single character:

```
鉴:超→返401
```

Full example of a compressed session exchange:

```
设态=src/store/session.ts:setToken
态:缺参数→误与返400｜成→返200
```

Session variables may also use the numbered alias slots `§1` … `§10` for rapid
identifier aliasing (2 tokens per slot, identical on every tokenizer).
(see `references/codebook.json → session_alias_slots`; Heavenly Stems `甲`–`癸`
still decode as legacy slot aliases.)

## Tier 4 — Structured Dialect (表)

Route by content type before compressing: prose → Tiers 1–3; raw code → fenced
verbatim; **structured tool output (JSON records, log streams) → Tier 4**.
Never apply the prose dialect to JSON.

Tier 4 is lossless: `scripts/compact.py` converts JSON into header-once
positional tables; `scripts/decode.py` restores the exact original document.

Grammar — bind the schema once, then emit positional rows:

```
设表1=$=§1:status,§2:path,§3:latency_ms
401,/api/x,342
200,/api/y,89
```

- `设表N=<path>=` — table N located at JSON path (`$` = root document);
  columns labelled with alias slots `§1`…`§10` (beyond 10 columns, `key:key`)
- Rows are positional; cells: `空`=null, `真`=true, `假`=false; bare strings
  must be safe ASCII, anything else (commas, quotes, newlines,
  numeric-looking strings, nested objects) is JSON-quoted and restored
  exactly
- Repeated safe values (≥2 occurrences, ≥6 chars) are bound once below the
  header as `设<char>=<value>` (aliases `子辰午未申一二三四五六七八九十上中下天心`)
  and referenced by that single character in cells
- Shared value **prefixes** are factored too: when a column's unbound values
  share a long prefix (≥8 chars), it is bound once as `设<char>=<prefix>` and
  cells emit `<alias><suffix>` — a 36-char trace ID becomes `子000042`
- Consecutive identical rows collapse to `<row> 重N` (N ≥ 2)
- Session ledger (`--ledger <file>`): repeated tool calls are the dominant
  pattern in agent sessions (polls, retries, pagination), so compact.py
  persists schema, bindings, the non-tabular remainder and the previous
  call's rows. A follow-up call then emits `设表N=<path>` (no column spec),
  `设实=同` (remainder unchanged), and `袭` per row unchanged from the ledger
  (collapsible: `袭 重N`) — an identical repeat call costs ~14 tokens where
  the JSON costs 3466. Ledger-mode payloads decode only with the same
  `--ledger` file; without it decode.py falls back safely.
- A column whose top value covers ≥50% of rows is declared in the header
  (`§6:cache_hit=真`), moved last, and elided from rows where it holds the
  default; the decoder pads elided cells back exactly
- The non-tabular remainder of the document travels once in
  `设实=<compact json>`
- Log streams: bind the timestamp base with `设T0=<epoch>` and emit per-line
  `Δ<n>` deltas; bind the repeated log prefix once with `设`
- Generate/restore mechanically: `compact.py [--ledger file]` compresses,
  `decode.py [--ledger file]` restores the exact original; `selftest.py`
  proves losslessness in CI (22 cases + 5 ledger + 4 caveman fixtures)

## Tier 5 — Caveman Interop

Compose with the caveman MCP compressor, one side each: inbound context
(tool outputs, logs, ephemeral JSON) → `caveman_compress`, keep its
`ccr_<hex>` handle; outbound text → wenyan-99. Never double-compress.
Exact-round-trip JSON → Tier 4 表, not caveman. Handles, `<<ccr:...>>`
spans and `… N lines elided (caveman): …` lines are byte-exact invariants.
`设引=@ccr_<hex>` binds a handle; 引 → `[caveman:ccr_<hex>]`, never dropped.
`scripts/bridge.py` splits mixed transcripts, decoding only wenyan.

## Preservation Invariants

Never compress the following — always emit them verbatim, wrapped in normal
code formatting:

- Raw code blocks (the entire fenced block stays in its original language)
- Variable and function identifiers
- CLI commands
- File paths and URLs
- Exact numbers (line numbers, counts, ports, versions)
- JSON **values** — always verbatim
- Caveman `ccr_<hex>` handles, `<<ccr:...>>` spans and elision lines

Exception (aliasing ≠ compression): JSON **keys** may be aliased in Tier 4
tables because the schema is bound once and the decoder restores the exact
original keys. Data values themselves are never rewritten.

Write all surrounding analysis, diffs, plans, and reasoning in `wenyan-99`.

## Decompression Trigger (解)

If the user or downstream system sends the single character `解`, immediately
translate the preceding `wenyan-99` output into clear, standard English.
Full prose, no shorthand, no operators left unexpanded.

## Machine Decoding

For zero-token local expansion outside the model, run:

```bash
python3 .opencode/skills/wenyan-99/scripts/decode.py "设鉴=auth.ts:42 鉴:超→返401"
```

The decoder auto-registers inline `设[X]=[Meaning]` bindings and expands all
codebook roots and operators. See `references/bpe-token-guide.md` for
token-safety rules and `scripts/verify_tokens.py` for savings measurement.
