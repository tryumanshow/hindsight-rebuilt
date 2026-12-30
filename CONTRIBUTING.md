# Contributing

Set up with `uv sync --all-extras`, then run the same checks as CI before you push:

```sh
uv run coverage run -m pytest -q && uv run coverage report
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run bandit -q -c pyproject.toml -r src
uv run pip-audit --skip-editable
```

`uvx pre-commit install` runs the linters, mypy and the tests on every commit. The whole suite needs
a PostgreSQL with the `vector` extension, named by `HINDSIGHT_TEST_DSN`. Without it the tests of the PostgreSQL store are
skipped, and so are the calls of that store in `tests/arch/test_arguments.py`; it still checks all others:

```sh
docker run --rm -d -p 55432:5432 -e POSTGRES_HOST_AUTH_METHOD=trust pgvector/pgvector:pg17
export HINDSIGHT_TEST_DSN=postgresql://postgres@127.0.0.1:55432/postgres
```

## Where things live

- `core` holds the records, settings, errors and protocols, and knows nothing else.
- `graph`, `ranking` and `timeline` are the paper's formulas on plain values. They never see a store or a model.
- `store` keeps banks. Both stores pass the same tests; a new one implements `MemoryStore` and joins the `store` fixture.
- `tempr` retains and recalls, `cara` forms opinions and answers, `engine` joins them.
- `adapters` holds everything that reaches a model. A new model implements a protocol of `core/contracts.py`.
- `official` holds what the authors' code does differently, as subclasses of the paper's classes. Only `app` imports it, and
  chooses once, when a memory is assembled.
- `app` puts the parts together. Nothing imports it.

## Conventions

- Every number lives in `core/config.py`, or as a named constant beside its only use, with its source: `[paper]`,
  `[official]`, `[ours]` or `[prod]`.
- The behaviour of the paper is the default. Where the official code differs, `Fidelity.OFFICIAL` selects the class of
  `official`. Do not branch on the setting inside a method.
- A method that replaces one of its base class carries `@override`; mypy refuses it otherwise.
- Public functions and classes carry `@checked`, which holds each argument against its annotation.
- `get_*` raises when nothing is there, `list_*` returns a collection, `load_*` reads from disk.
- No model is called while a database transaction is open.
- Tests in `tests/spec/` were written from the paper before the code. Do not change them to make code pass.
