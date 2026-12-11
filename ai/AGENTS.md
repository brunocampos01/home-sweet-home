# AGENTS.md (ai/)

Claude Code / AI agent material, moved here from the former `brunocampos01/ai` repo. The root [AGENTS.md](../AGENTS.md) rules apply here too; this file only adds what is specific to `ai/`.

## Layout

- `my_skills/`: my own Claude Code skills and how to install them (see [my_skills/README.md](my_skills/README.md)). Currently a placeholder.
- `genie_skills.md`: data engineering project guidelines, written as a `CLAUDE.md`-style prompt. It is reference text, not an active instruction file for this repo.
- `.agents/settings.json`: Claude Code settings (plugins, permissions) shared across machines. Keep secrets out of it.
- `LICENSE`: the Matt Pocock skills license (MIT). The skills it covered are no longer in this folder; the repo root `LICENSE` covers everything else.

## Rules

- Personal agent rules (language, English corrections, no AI attribution in git) live in the global `~/.AGENTS.md`. Do not copy them into this folder: a copy goes stale and leaks local paths into a public repo.
- English corrections are logged to `learning/english-errors.tsv` at the repo root, not to a file under `ai/`.
