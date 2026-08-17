---
name: run-tests
description: Use when the user asks to run tests, check whether tests pass, or verify a change didn't break anything in this project. Runs the correct unittest/behave/robot commands per layer and paradigm, and accounts for this sandbox's known dependency limitations (pymysql, docker, rapidfuzz, pydantic, cryptography may not be installed) rather than misreporting import failures as test failures.
user-invocable: true
---

# Running This Project's Tests

Full layout and rationale: `tests/README.md`. This skill exists because the test suite
has three layers with different run commands and a real, documented sandbox limitation —
don't run `pytest` or guess a command; use the ones below.

## 0. First, check whether dependencies are actually installed

```
uv run python -c "import pymysql, docker, rapidfuzz, pydantic, cryptography" 2>&1
```

If this fails with `ModuleNotFoundError`, you're in the same no-network sandbox the
project was originally built in (see `PROJECT-TASKLIST.md` §1 and `tests/README.md`, "A
note on this sandbox"). In that case:

- Only `cryptography` is likely to be present. `tests/unit/core/test_identifiers.py` and
  `tests/unit/core/test_ssh_keys.py` need only that and can actually run.
- Everything else that imports `pymysql`/`docker`/`rapidfuzz`/`pydantic` **cannot be
  executed here** — don't try to "fix" a `ModuleNotFoundError` from these, and don't
  report a script as broken because of it. Fall back to `uv run python -m py_compile
  <file>` for a syntax/import-order sanity check, plus manual code review.
- If you have network access and can run `uv sync`, do that first — it removes this
  limitation entirely and every command below becomes fully runnable.

## 1. Unit tests (per layer)

Each layer is `unittest`-based and mocks all external effects at that paradigm's own
boundary — see `tests/README.md` for exactly what's mocked where.

```
uv run python -m unittest discover -s tests/unit/core -v
uv run python -m unittest discover -s tests/unit/procedural -v
uv run python -m unittest discover -s tests/unit/oop -v
uv run python -m unittest discover -s tests/unit/functional -v
```

Run `core` first — procedural/oop/functional all build on it, so a `core` failure
explains downstream failures rather than being a separate bug. If you only changed one
paradigm, it's still worth running `core` plus that one paradigm's directory rather than
all four — no need to run oop/functional discovery for a procedural-only change unless
you're checking [[paradigm-parity]].

## 2. BDD scenarios (behave) — spec, not yet wired to real steps

```
uv sync --group dev
uv run behave tests/features/
```

As of this writing, `tests/features/*.feature` files have **no step definitions** — they
are the specification, not a runnable suite. If asked to "run the BDD tests," check
whether step definitions exist yet (search for `@given`/`@when`/`@then` Python files under
`tests/features/`); if not, say so rather than reporting a pass/fail that doesn't exist.

## 3. Acceptance tests (Robot Framework) — real droplet only

```
uv sync --group dev
uv run robot --outputdir /tmp/robot-results tests/robot/
```

**Never point this at production.** These suites create and delete real shell accounts,
Docker networks, and MySQL databases via subprocess calls to the procedural scripts. They
require a disposable test droplet/VM with `${TEST_HOST}` and `${DOMAIN}` configured in
`tests/robot/resources/common.resource`. If no such environment is available, say so
rather than attempting to run it against whatever host is reachable.

## Reporting results

State plainly which layers actually ran vs. which were blocked by missing dependencies or
missing infrastructure (no test droplet, no step definitions) — don't collapse "couldn't
run" into "passed" or "failed." This mirrors how `tests/README.md` and
`PROJECT-TASKLIST.md` already describe the project's real test status; keep your report
consistent with that framing rather than overclaiming coverage.
