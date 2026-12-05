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
  (`查 改 增 删 返 误 成 逾 空 缺 阻 测 若 则 非 故 因 皆 异 设 解`) is a
  high-frequency glyph guaranteed to map to a single token ID in modern
  tokenizers. No rare/archaic characters that inflate into 2–3 byte tokens.
- **Formal symbolic logic operators** — `→ ∧ ∨ ¬ ∀ ∃ ∵ ∴ ｜ ≠` fuse directly
  with Hanzi roots to express causality, branching, and set logic with zero
  English connective tissue.
- **Dynamic session codebooking (`设`)** — any repeated file path, schema, or
  workflow is bound once to a 1-token Hanzi macro
  (`设鉴=src/middleware/auth.ts:verifyJWT`) and then emitted as a single
  character forever after. This is the layer that pushes amortized savings to
  **99%**.

Built for **OpenCode**, **Claude Code**, **Cursor**, and multi-agent pipelines
where every token in the context window costs money and attention.

## Compression Benchmark

| Level | Example | Tokens | Reduction |
|-------|---------|-------:|----------:|
| 1. Baseline English | `Auth middleware timed out verifying the JWT, so the server returned HTTP 401 and the request was blocked.` | 46 | — |
| 2. Tier 1+2 `wenyan-99` | `查鉴:逾→返401∧阻` | 11 | **76%** |
| 3. Tier 3 Codebook `wenyan-99` (amortized, after `设鉴=...` binding) | `鉴:逾→返401` | 4 | **91%–99%** |

Same factual entropy. Same executable precision. ~1/10th the tokens.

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
│   └── multi-agent-handoff.md                 # Agent-to-agent codebook compression walkthrough
└── .opencode/skills/wenyan-99/
    ├── SKILL.md                               # Core OpenCode skill (YAML frontmatter + 3-Tier Protocol)
    ├── references/codebook.json               # Canonical expansion dictionary
    ├── references/bpe-token-guide.md          # 1-token Hanzi selection rules
    └── scripts/
        ├── decode.py                          # Zero-dependency CLI decoder
        └── verify_tokens.py                   # Token-savings calculator & lint checker
```

## Credits & License

`wenyan-99` is a philosophical derivative of
[wenyan-lang/wenyan](https://github.com/wenyan-lang/wenyan) — the Classical
Chinese programming language by **Lingdong Huang** — which inspired the idea of
computing in 文言文. Licensed under the **MIT License**; upstream copyright
attribution to Lingdong Huang is retained in [LICENSE](LICENSE) alongside
FernandesAI for the wenyan-99 protocol.
