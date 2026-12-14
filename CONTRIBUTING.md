# Contributing

Set up the project as described in the [README](README.md#install), then, before each commit:

```bash
# backend/
uv run ruff format . && uv run ruff check . && uv run mypy && uv run pytest
# web/
pnpm format && pnpm build && pnpm test && pnpm e2e
```

## Rules of the house

- **The gate refuses what it does not know.** A new kind of write needs a rule and a test that fails without it.
- **No message to an agent contains the right answer.** A test checks it.
- **The count never reads the claim.** It takes two snapshots and the notice.
- **`web/src/data/report.json` is never edited by hand.** Run the agents, then
  `uv run python -m tallyclerk.agents.report ../web/public/evals > ../web/src/data/report.json`.
- **When the API changes**, run `pnpm api`. CI fails if the types are out of date.
- **Invented data only.** No real company, bill of lading or container number.

## Schema changes

```bash
uv run alembic revision --autogenerate -m "what changes"
uv run alembic upgrade head && uv run alembic check
```

Keep migrations additive. Both versions of the API run for a moment during a deployment.
