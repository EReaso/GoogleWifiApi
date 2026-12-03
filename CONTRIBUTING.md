# Contributing

## Setup

This project uses [uv](https://docs.astral.sh/uv/).

```bash
uv sync --group dev --group test
uv run pytest
uv run prek run --all-files
```

Continuous integration runs those same checks on every pull request.

## Pull requests

Open a pull request against `main`. Direct pushes to `main` are rejected, including for administrators. The `test` check must pass, the branch must be up to date with `main`, and review conversations must be resolved before merge.

Use a short conventional prefix when it fits: `fix:`, `feat:`, or `chore:`.

## Security

See [SECURITY.md](SECURITY.md). Report vulnerabilities through a private advisory or by email, not in a public issue.
