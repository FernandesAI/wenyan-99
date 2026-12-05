# BPE Token Guide — Choosing 1-Token Classical Chinese

## Why BPE safety matters

Modern LLM tokenizers (BPE, SentencePiece, Unigram) tokenize text at the byte or
subword level. Common Hanzi appear in the tokenizer vocabulary as **single token
IDs**. Rare or archaic Hanzi do not: they decompose into 2–3 UTF-8 byte tokens
(each Hanzi character is 3 bytes in UTF-8), which **multiplies** cost instead of
compressing it.

A character is only admissible to `wenyan-99` if it encodes to exactly one token
across major tokenizers (GPT o200k/cl100k, Claude, Gemini, Llama, Qwen, DeepSeek).

## Rules

1. **High frequency wins.** Only use characters in the ~3,000 most frequent
   Modern Standard + Classical Chinese set. Frequency correlates strongly with
   1-token vocabulary membership.
2. **Ban composition radicals as standalone glyphs.** Characters like `斖`,
   `齉`, `爨` are 3+ byte tokens. Never use them.
3. **Prefer verb/state roots.** A compression alphabet of ~20 verbs/states
   (`查改增删返误成逾空缺阻测若则非故因皆异设解`) covers most diagnostic
   reasoning without any rare glyphs.
4. **Fuse with operators, don't paraphrase.** `逾→返401` (4 tokens) beats
   "the request timed out and returned 401" (9 tokens).
5. **Alias repeated heavy strings once with `设`.** A 40-character file path
   bound to `鉴` amortizes to 1 token per subsequent mention — this is the
   Tier 3 layer that reaches 99% amortized savings.
6. **Never tokenize-test inside the agent.** Tokenizers differ per model. When
   in doubt, stay inside the canonical codebook (`references/codebook.json`)
   rather than improvising new Hanzi.

## Quick check locally

```bash
python3 -m pip install tiktoken  # optional
python3 .opencode/skills/wenyan-99/scripts/verify_tokens.py \
  --baseline "The auth check timed out and returned 401; retry the request." \
  --wenyan "鉴:逾→返401｜测"
```

## Heuristic frequency tiers

| Tier | Characters | Verdict |
|------|-----------|---------|
| Top 1,000 frequent | 查 改 增 删 返 误 成 空 若 则 非 故 因 皆 | Always 1-token. Preferred. |
| Top 3,000 frequent | 逾 缺 阻 测 异 设 解 | 1-token on major tokenizers. Safe. |
| Rare / archaic | 斖 齉 爨 彟 | 2–3 byte tokens. Forbidden. |
