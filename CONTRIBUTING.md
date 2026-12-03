# Contributing

Pull requests should target `main`. Checks must pass, the branch must be current with `main`, and review conversations must be resolved.

```bash
uv sync --group dev --group test
uv run pytest
uv run prek run --all-files
```

Use `fix:`, `feat:`, or `chore:` when it fits. Report vulnerabilities as described in [SECURITY.md](SECURITY.md).
