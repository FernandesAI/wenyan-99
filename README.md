# wenyan-99

**文言文壓縮協議 — An ultra-dense Classical Chinese & symbolic logic skill for AI Agents that cuts LLM token usage by up to 99%.**

> *"言簡意賅，一字千金。"* — Terse words, dense meaning; one character worth a thousand gold.

---

## Overview

`wenyan-99` takes inspiration from Classical Chinese literary minimalism — the
tradition of [wenyan-lang](https://github.com/wenyan-lang/wenyan), the
Classical Chinese programming language by Lingdong Huang — and upgrades it into
a production token-compression protocol for AI coding agents:

- **BPE-safe 1-token Hanzi selection** — every root character
  (`查 改 增 删 返 误 成 超 空 缺 阻 测 若 则 非 故 因 皆 异 设 解`) is a
  high-frequency glyph that measures at exactly one token when fused into a
  protocolled line. `scripts/check_tokens.py` asserts that in CI on
  `o200k_base`, so the claim cannot drift.
- **Formal symbolic logic operators** — `→ 与 ∨ ¬ ∀ 有 ｜` fuse directly
  with Hanzi roots to express causality, branching, and set logic with zero
  English connective tissue. (`∧ ∃ ∵ ∴ ≠` are retired: they cost 2 tokens.)
- **Dynamic session codebooking (`设`)** — any repeated file path, schema, or
  workflow is bound once to a 1-token Hanzi macro
  (`设鉴=src/middleware/auth.ts:verifyJWT`) and then emitted as a single
  character forever after. This is the layer that pushes amortized savings to
  **99%**.

Built for **OpenCode**, **Claude Code**, **Cursor**, and multi-agent pipelines
where every token in the context window costs money and attention.

## 中文概述

**wenyan-99（文言文壓縮協議）** 是一個專為 AI 編程代理設計的極致 Token 壓縮技能：
以高頻文言單字（BPE 安全、單一 Token）結合符號邏輯運算子，並透過 `設` 動態碼簿
將重複出現的檔案路徑、結構與工作流綁定為單字巨集，大幅降低 LLM 的 Token 消耗。
單句壓縮率約 57%–71%；在重複引用頻繁的長對話中，攤提後可達 74%–91% 以上。
詳見上方英文說明與 [examples/](examples/) 範例。

## Compression Benchmark

Measured with `tiktoken` (`o200k_base`):

| Level | Example | Tokens | Reduction |
|-------|---------|-------:|----------:|
| 1. Baseline English | `Auth middleware timed out verifying the JWT, so the server returned HTTP 401 and the request was blocked.` | 21 | — |
| 2. Tier 1+2 `wenyan-99` | `查鉴:超→返401与阻` | 9 | **57%** |
| 3. Tier 3 Codebook `wenyan-99` (single-shot) | `鉴:超→返401` | 6 | **71%** |
| 4. Tier 3 amortized — an 8-token path bound via `设`, referenced 10× | `设鉴=src/middleware/auth.ts:verifyJWT` + 9× `鉴:超→返401` | 80 → 21 | **74%** |
| 5. Tier 4 表 — redundant 60-record tool output, lossless | `compact.py` output (header-once positional tables) | 3466 → 432 | **87.5%** |
| 6. Tier 4 表 — id-heavy 200-record tool output (trace IDs, lossless) | `compact.py` output + prefix factoring, row RLE | 15490 → 1318 | **91.5%** |
| 7. Session ledger — identical repeat tool call (lossless) | 2nd call via `compact.py --ledger` | 3466 → 14 | **99.6%** |
| 8. Session ledger — poll with 20% row drift (lossless) | 2nd call via `compact.py --ledger` | 3466 → 64 | **98.2%** |

Single-shot savings depend on how much connective prose the English carries.
The compounding win is Tier 3: every repeated file path, schema, or workflow
that English re-spells in full costs `wenyan-99` one character. Amortized
savings scale with repetition — 75% for an 8-token path after 10 mentions,
91% for a 25-token schema path after 20 — which is where the "up to 99%"
ceiling comes from in long, repetition-heavy agent sessions.

For the other half of agent traffic — structured tool output — the Tier 4
**表 dialect** compresses JSON losslessly: header-once positional tables,
value codebooking, default-column elision, shared-prefix factoring (a column
of 36-char trace IDs sharing a 30-char prefix costs one binding plus short
suffixes), and `重N` run-length collapse of consecutive duplicate rows.
Measured: 70% on adversarial uniform payloads, 88% on redundant ones, 91.5%
on id-heavy 200-record streams, with `decode.py` restoring the exact
original. Because repeated tool calls dominate agent sessions (polls,
retries, pagination), `compact.py --ledger` persists the schema, bindings
and previous rows across calls: an identical repeat call re-emits ~14
tokens instead of 3466 (**99.6%**, lossless), and a poll with 20% row drift
still lands at **98.2%**. See
[examples/tool-output-traffic.md](examples/tool-output-traffic.md)
and reproduce with `scripts/bench.py`.

### caveman comparison (optional)

`scripts/bench_caveman.py` runs the same corpora through a local
[caveman](https://github.com/fernandesai/caveman) MCP server and counts both
compressors' output with the same `o200k_base` tokenizer:

```bash
CAVEMAN_MCP=/path/to/caveman-mcp python3 .opencode/skills/wenyan-99/scripts/bench_caveman.py
```

Measured 2026-12 (150-event JSON workload, exact counts):

| Workload | Baseline | Caveman | wenyan-99 |
|---|---:|---:|---:|
| Tool output, redundant (60 recs) | 3,466 | 1,840 (46.9%) | 432 (87.5%) |
| Tool output, id-heavy (200 recs) | 15,490 | 1,522 (90.2%) | 1,318 (91.5%) |

Caveman elides repeated records and keeps a `ccr_` handle to the original
(lossy in context, recoverable on demand); wenyan-99 is lossless inline.
Without the binary the script prints the wenyan-99 column and exits 0.

## Quick Installation

**Project-local install (OpenCode / agents):**

```bash
cp -r .opencode/skills/wenyan-99 /your/project/.opencode/skills/
```

**Global OpenCode install:**

```bash
cp -r .opencode/skills/wenyan-99 ~/.config/opencode/skills/
```

**Invocation:**

- `/wenyan-99` — activate the skill in-session.
- `解` — send the single character at any time to decompress the preceding
  output into standard English.
- `python3 .opencode/skills/wenyan-99/scripts/decode.py` — zero-token local
  expansion via CLI or stdin pipe (no model round-trip needed).

## Repository Layout

```text
wenyan-99/
├── README.md                                  # Bilingual GitHub landing page & benchmark showcase
├── LICENSE                                    # MIT License with upstream attribution
├── .github/workflows/validate-skill.yml       # CI validating frontmatter, JSON & Python CLI
├── examples/
│   ├── debugging-session.md                   # Before/After comparison
│   ├── multi-agent-handoff.md                 # Agent-to-agent codebook compression walkthrough
│   └── tool-output-traffic.md                 # Tier-4 structured payload walkthrough
└── .opencode/skills/wenyan-99/
    ├── SKILL.md                               # Core OpenCode skill (YAML frontmatter + 5-tier protocol)
    ├── references/codebook.json               # Canonical expansion dictionary
    ├── references/bpe-token-guide.md          # 1-token Hanzi selection rules
    └── scripts/
        ├── compact.py                         # Tier-4 lossless JSON → 表 compressor
        ├── decode.py                          # Zero-dependency CLI decoder (prose + 表 inverse)
        ├── bridge.py                          # Tier-5 mixed caveman/wenyan transcript bridge
        ├── verify_tokens.py                   # Token-savings calculator & lint checker
        ├── check_tokens.py                    # CI guard: every canonical glyph is 1 token
        ├── selftest.py                        # Lossless round-trip property test
        ├── bench.py                           # Reproducible mixed-workload benchmark
        └── bench_caveman.py                   # Optional caveman head-to-head (skips without the binary)
```

## Credits & License

`wenyan-99` is a philosophical derivative of
[wenyan-lang/wenyan](https://github.com/wenyan-lang/wenyan) — the Classical
Chinese programming language by **Lingdong Huang** — which inspired the idea of
computing in 文言文. Licensed under the **MIT License**; upstream copyright
attribution to Lingdong Huang is retained in [LICENSE](LICENSE) alongside
FernandesAI for the wenyan-99 protocol.
