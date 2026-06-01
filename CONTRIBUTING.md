# Contributing to shortpy

Thanks for helping improve shortpy. This project aims to stay small, dependable, and easy to run in self-hosted environments.

## Local Setup

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
cp .env.example .env
alembic upgrade head
```

Run the app locally:

```bash
uvicorn shortpy.main:app --reload
```

## Quality Checks

Run these before opening a pull request:

```bash
ruff check .
alembic upgrade head
pytest --cov=shortpy --cov-report=term-missing
```

CI and Docker builds install with `constraints.txt`. Regenerate that file after intentional dependency upgrades and include it in the same pull request.

## Pull Requests

- Keep changes focused and include tests for behavior changes.
- Update README or configuration examples when user-facing behavior changes.
- Update `CHANGELOG.md` for notable user-facing, operational, or maintenance changes.
- Prefer explicit error handling over broad exception catches.
- Avoid committing local databases, coverage files, virtual environments, or caches.

## Issues

Bug reports are most useful when they include:

- shortpy version or commit SHA
- Python version
- database backend and URL shape, with credentials removed
- steps to reproduce
- expected and actual behavior
