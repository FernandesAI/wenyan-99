# Contributing to wenyan-99

Thanks for your interest in improving **wenyan-99** (文言文壓縮協議).

## How to Contribute

1. Fork the repository and create a feature branch.
2. Keep all skill content inside `.opencode/skills/wenyan-99/`.
3. Ensure every Hanzi root added to `references/codebook.json` is a high-frequency, BPE-safe 1-token character — never archaic or rare Hanzi that split into multiple byte-level tokens. Prove it with `scripts/check_tokens.py`; CI fails if any canonical glyph costs more than one token.
4. Keep `SKILL.md` under 180 lines so progressive context loading stays cheap.
5. Run the validators before opening a PR:

```bash
python3 .opencode/skills/wenyan-99/scripts/decode.py "查auth.ts:42 : 超→返401"
python3 .opencode/skills/wenyan-99/scripts/check_tokens.py
python3 .opencode/skills/wenyan-99/scripts/verify_tokens.py --demo
```

6. CI (`.github/workflows/validate-skill.yml`) must pass: YAML frontmatter validity, JSON codebook parsing, and script smoke tests.

## Scope

This repository is a dedicated AI Agent / OpenCode Skill for extreme LLM token compression. It is a philosophical derivative of [wenyan-lang/wenyan](https://github.com/wenyan-lang/wenyan) by Lingdong Huang (MIT); it is **not** a compiler and must not accumulate compiler, build, or web IDE tooling.

## License

By contributing, you agree that your contributions are licensed under the MIT License.
