# GitHub Copilot instructions

This repository's canonical AI instructions live in `AGENTS.md`, with the mandatory backend engineering skill at `.agents/skills/backend/SKILL.md`.

When working on this repository:

1. Read `AGENTS.md` first — it is the repository-wide AI instruction file.
2. For backend tasks (implementation, modification, refactoring, debugging, architecture, API development, database work, security, performance, reliability, testing, code review), read `.agents/skills/backend/SKILL.md` before implementing.
3. Follow the mandatory skill policy in `AGENTS.md`: identify the relevant domain and read its `ROOT.md` under `.agents/skills/backend/`.
4. Preserve the existing architecture, conventions, and migration integrity.
5. Never commit secrets, tokens, credentials, or `.env` contents.

Do not duplicate the full contents of `AGENTS.md` or the skill here. This file points to the canonical instructions.
