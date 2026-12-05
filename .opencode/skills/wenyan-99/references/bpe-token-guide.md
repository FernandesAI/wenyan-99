# BPE Token Guide — Choosing 1-Token Classical Chinese

## Why BPE safety matters

Modern LLM tokenizers (BPE, SentencePiece, Unigram) tokenize text at the byte or
subword level. A glyph only compresses if the tokenizer already knows it: a
character that is outside the vocabulary decomposes into 2–3 UTF-8 byte tokens
(each Hanzi is 3 bytes), which **multiplies** cost instead of compressing it.

## Measure in context, not in isolation

A glyph's cost depends on what it is fused to and on the tokenizer. The honest
test is the one the protocol actually uses: a glyph attached directly to a
neighbouring root.

```python
cost = lambda s: len(enc.encode(s))
glyph_cost = cost("查" + glyph) - cost("查")   # 1 means safe
```

Measured 2026-12 with `tiktoken 0.14.0`:

| Glyph set | `o200k_base` | `cl100k_base` |
|-----------|--------------|---------------|
| 37 canonical roots/operators | 37/37 are 1 token | 24/37 are 1 token (`删 返 缺 阻 测 若 假 故 皆 ∨ ∀ ｜ Δ` cost 2) |
| `§1`…`§10` alias slots | 2 tokens each | 2 tokens each |
| 16 retired glyphs (`逾 ∧ ∃ ∵ ∴ ≠ 甲`–`癸`) | 11 are 2 tokens | all 16 are 2 tokens |

`o200k_base` (GPT-4o class and successors) is the supported target. Under the
older `cl100k_base` the protocol still works but saves less; the canonical set
is deliberately not shrunk further, because the remaining offenders are core
roots (`返` return, `故` therefore, `测` test) whose replacements cost
readability without fixing the primary target.

The earlier revision of this skill claimed 1-token safety for 50 glyphs. That
claim was false for 11 of them in `o200k_base` and for 29 of them in
`cl100k_base`: `逾` (timeout) and `∧` (AND) were the most common offenders.
`scripts/check_tokens.py` now asserts the claim in CI so it cannot rot again.

## Rules

1. **Only emit glyphs from `references/codebook.json`.** They are the ones CI
   verifies. Improvising new Hanzi is how the 11 bad glyphs got in.
2. **Ban rare or archaic Hanzi.** Characters like `斖`, `齉`, `爨` split into
   3+ byte tokens. Never use them.
3. **Fuse, don't paraphrase.** `超→返401` beats "the request timed out and
   returned 401".
4. **Alias repeated heavy strings once with `设`.** A 40-character path bound to
   `鉴` amortizes to 1 token per later mention — the Tier-3 layer.
5. **Session slots are `§1`…`§10`.** Two tokens each but identical on every
   tokenizer. Heavenly Stems `甲`–`癸` were 1 token on `o200k_base` and 2 on
   `cl100k_base`, which made cost model-dependent; they still decode.
6. **Never tokenize-test by intuition.** Run `check_tokens.py`, or stay inside
   the codebook.

## Retired glyphs

Retired glyphs keep decoding (backwards compatibility) but must never be
emitted by new compression:

| Retired | Write instead | Meaning |
|---------|---------------|---------|
| `逾` | `超` | timeout/exceed |
| `∧` | `与` | AND |
| `∃` | `有` | exists |
| `∵` | `因` | because |
| `∴` | `故` | therefore |
| `≠` | `非` | not / not equals |
| `甲`…`癸` | `§1`…`§10` | session alias slots |

`scripts/verify_tokens.py --lint` reports retired glyphs as a warning and exits
0; unknown Hanzi still exit 2.

## Quick check locally

```bash
python3 -m pip install tiktoken  # optional
python3 .opencode/skills/wenyan-99/scripts/check_tokens.py --verbose
python3 .opencode/skills/wenyan-99/scripts/verify_tokens.py \
  --baseline "The auth check timed out and returned 401; retry the request." \
  --wenyan "鉴:超→返401｜测"
```
