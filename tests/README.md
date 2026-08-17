# Tests

Test coverage for the shared `src/core/` package and all three paradigm implementations under `src/{procedural,oop,functional}/`, plus the fixture data they run against. Unit tests pass against real (mocked-at-the-edges) implementations — see [../PROJECT-TASKLIST.md](../PROJECT-TASKLIST.md) for what's still ahead (real infrastructure, BDD step definitions, and Robot acceptance runs against a live test droplet).

The project is managed with [uv](https://docs.astral.sh/uv/). `uv sync` installs the runtime dependencies (PyYAML, PyMySQL, docker-py, rapidfuzz, pydantic, cryptography — see [../DECISIONS.md](../DECISIONS.md) for why these replaced shelling out to CLI tools); `uv sync --group dev` also pulls in `behave` and Robot Framework for the BDD/acceptance layers.

## Layout

```
tests/
  data/                Fixtures: sample roster.yaml, groups.yaml, config.yaml, edge cases, SSH keys
  unit/
    core/               unittest for src/core/ — identifier safety, SSH key validation, config/roster schemas
    procedural/         unittest for src/procedural/ — one file per script, plus test_common.py
    oop/                unittest for src/oop/classes/ — one file per class group, plus test_common.py
    functional/         unittest for src/functional/provision_docker.py (the only functional script)
  features/            Gherkin .feature files — BDD scenarios describing expected behavior
  robot/               Robot Framework suites — end-to-end acceptance tests against a real environment
```

## Unit tests (`unittest`)

Run every layer:

```
uv run python -m unittest discover -s tests/unit/core -v
uv run python -m unittest discover -s tests/unit/procedural -v
uv run python -m unittest discover -s tests/unit/oop -v
uv run python -m unittest discover -s tests/unit/functional -v
```

Each file mocks every external effect (shell accounts, MySQL, SMTP, Docker, filesystem) at the module boundary where the code under test imports it, so these test decision logic — username generation and collision handling, SSH key validation, fuzzy name matching, dry-run behavior, idempotency, config precedence — without touching a real system.

- `tests/unit/core/` covers the paradigm-neutral rules every paradigm builds on: `test_identifiers.py` (the SQL/Docker identifier safety check), `test_ssh_keys.py` (structural key validation via `cryptography`, including a fixture that's valid base64 but not a structurally valid key), `test_config_schema.py` (pydantic rejecting a typo'd config key or malformed roster entry), and `test_roster.py` (duplicate-email and unrecognized-group-key rejection).
- `tests/unit/procedural/test_common.py` covers `src/procedural/common.py`, which re-exports `src/core`'s functions in procedural's own idiom.
- `tests/unit/oop/test_common.py` covers the OOP equivalents (`UsernameGenerator`, `SshKeyValidator`, `FuzzyMatcher`, `ConfigLoader` in `src/oop/classes/`), which wrap the same `src/core` functions.

**No paradigm's tests mock another paradigm's functions.** Each paradigm owns its provisioning business logic independently (see [../DECISIONS.md](../DECISIONS.md), "Why a shared `src/core/` package instead of each paradigm importing from `src/procedural/`"), so each paradigm's tests mock at its own boundary: procedural patches free functions (`@patch("src.procedural.provision_students.create_shell_account")`), OOP patches private methods on the class that owns them (`@patch.object(Student, "_create_shell_account")`), and functional patches the names it imports into its own `provision_docker.py` namespace from `functional/docker_ops.py`/`mysql_ops.py`.

## BDD scenarios (Gherkin)

The `.feature` files describe behavior in plain language, organized one file per script, written against the procedural scripts' behavior (identical across all three paradigms). They're written to be run with [`behave`](https://behave.readthedocs.io/) once step definitions exist:

```
uv sync --group dev
uv run behave tests/features/
```

Step definitions aren't included yet — these files are the specification to write step definitions against, not a runnable suite on their own. They're also useful as a plain-English review of expected behavior for anyone who isn't going to read the Python.

## Acceptance tests (Robot Framework)

The `.robot` suites in `tests/robot/` are meant to run against a **disposable test droplet or VM** — never production, since several suites create and delete real shell accounts, Docker networks, and MySQL databases. They call the procedural scripts (`src/procedural/`) as subprocesses and then verify real system state (accounts via `id`, networks via `docker network inspect`, databases via `mysql`, HTTPS routing via real requests).

```
uv sync --group dev
uv run robot --outputdir /tmp/robot-results tests/robot/
```

`tests/robot/resources/common.resource` holds the shared keywords and variables (`${SCRIPTS_DIR}` points at `src/procedural/`, plus paths to the fixture data and the test domain). Update `${TEST_HOST}` and `${DOMAIN}` in that file to point at your disposable test environment before running.

## Test data (`tests/data/`)

- `roster.yaml` — a clean sample roster covering all four Unix groups, including a deliberate username collision (John Smith / Jane Smith → `jsmith` / `jsmith2`) and one student (Karen Patel / `kpatel`) flagged `wordpress: true`, the only entry with that opt-in set, for exercising WordPress provisioning without giving every fixture student one
- `roster_invalid.yaml` — all three roster problems combined in one file (missing email, unrecognized group key, duplicate email) — used by the procedural suite, which only asserts that *some* validation error is raised
- `roster_unrecognized_group.yaml` / `roster_duplicate_email.yaml` — the unrecognized-group-key and duplicate-email cases isolated into their own files, so `tests/unit/core/test_roster.py` can assert on which specific failure fired without file order masking one behind another
- `teacher_roster.yaml` — sample teacher roster
- `teacher_roster_duplicate_email.yaml` — isolated duplicate-email case for the teacher roster
- `groups.yaml` — sample project groups, including a near-miss name (fuzzy-match case) and a student in two groups (multi-group flag case)
- `groups_update.yaml` — a follow-up groups file for testing `--mode update` (membership changes, one group removed entirely)
- `config.yaml` — sample config file with the defaults every script should read
- `ssh_keys/` — real generated keypairs (`valid_ed25519.pub`, `valid_rsa.pub`), an unsupported key type (`unsupported_ecdsa.pub`), a private key mistakenly submitted (`invalid_private_key_submitted.txt`), plain garbage input (`invalid_garbage.txt`), and `invalid_corrupted_body.pub` — valid base64 but not a structurally valid key, specifically to prove `validate_ssh_public_key` actually parses the key rather than just checking the encoding

None of the SSH keys in this folder correspond to any real account — they were generated solely as test fixtures.

## A note on this sandbox

The unit test files above were written and reviewed in an environment with no outbound network access, so `pymysql`, `docker`, `rapidfuzz`, `pydantic`, and `cryptography` couldn't be installed here — only `cryptography` was already present. Tests that only need `cryptography` (`tests/unit/core/test_identifiers.py`, `test_ssh_keys.py`) were actually run and pass; everything that also touches `pymysql`/`docker`/`rapidfuzz`/`pydantic` was verified by code review and `py_compile` only. Run `uv sync` and the full suite somewhere with real network access before trusting this against a real droplet — see [../PROJECT-TASKLIST.md](../PROJECT-TASKLIST.md).
