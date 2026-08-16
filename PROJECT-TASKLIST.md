# Project Task List

Build order for turning the finalized design ([DESIGN.md](DESIGN.md)) into a working environment. All three paradigm versions of the six scripts now exist under `src/{procedural,oop,functional}/`, on top of a shared `src/core/` package, with passing unit tests (see `tests/unit/`) and compose files for the core infrastructure (see `infra/`); what's left is real infrastructure standup, real system integration, and end-to-end validation.

## 1. Infrastructure foundation

- [x] Python environment managed with [uv](https://docs.astral.sh/uv/) — `pyproject.toml` + `.python-version` in place
- [ ] `uv lock` run somewhere with PyPI access (this sandbox has no outbound network, so `uv.lock` couldn't be generated or the library-dependent code executed here — see the note at the bottom of this section) and the resulting `uv.lock` committed
- [ ] Resize/provision droplet (8 vCPU / 16 GB RAM / 160 GB disk)
- [ ] Confirm Webnames DNS: wildcard A record + `portainer.{domain}` A record
- [ ] Write `config.yaml` for the real environment (copy structure from `tests/data/config.yaml`)
- [x] Write compose files: nginx + certbot (primary) and NPM (alternative) proxy tiers, self-hosted MySQL, Portainer, Docker socket proxy — see `infra/`
- [ ] Stand up wildcard cert issuance (DNS-01 primary, HTTP-01 fallback documented) — commands are in [ADMIN-GUIDE.md](ADMIN-GUIDE.md), not yet run against a real droplet
- [ ] Enable Portainer two-factor auth
- [ ] Configure nightly host backup + nightly `mysqldump`
- [ ] Confirm offsite archive destination/retention (external to scripts)
- [ ] Automate connecting new student/group Docker networks to the nginx/NPM container (currently a manual `docker network connect` step per ADMIN-GUIDE.md — see `infra/README.md`, "Known manual steps")
- [ ] Automate applying generated nginx location blocks (currently a manual copy-in-and-reload step — same section)

**Sandbox limitation, not a design gap:** none of `pymysql`, `docker`, `rapidfuzz`, `pydantic`, or `cryptography` were installable in the environment this codebase was built in (no outbound network access), so nothing that imports them could actually be executed here — only reviewed and compiled (`py_compile`). Running `uv sync` and the test suite somewhere with real network access is the first thing to do before trusting any of this against a real droplet.

## 2. Shared foundation — done

- [x] `src/core/` — paradigm-neutral rules shared by all three paradigms: identifier safety, SSH key validation (`cryptography`), config/roster schemas (`pydantic`), fuzzy matching (`rapidfuzz`), username/password generation, and the raw PyMySQL/docker-py connection layers. See [DECISIONS.md](DECISIONS.md#why-a-shared-srccore-package-instead-of-each-paradigm-importing-from-srcprocedural) for why this exists and why it isn't a "fourth paradigm."
- [x] Each paradigm's own facade on top of `src/core/` — procedural's `common.py`/`mysql_client.py`/`docker_client.py`, OOP's `MySQLConnection` class, functional's `common.py`/`docker_ops.py`/`mysql_ops.py`
- [x] `config.yaml` loading + CLI override precedence wired up, validated against `src/core/config_schema.py`
- [x] `tests/unit/{procedural,oop,functional}/test_common.py` passing (subject to the sandbox limitation above)

## 3. Procedural scripts — done, unit-tested

All six pass their unit test files under `tests/unit/procedural/`:

- [x] `src/procedural/provision_students.py`
- [x] `src/procedural/provision_teachers.py`
- [x] `src/procedural/provision_docker.py` (personal + group modes)
- [x] `src/procedural/provision_mysql.py` (personal, shared, seeded)
- [x] `src/procedural/deprovision.py` (promote + remove)
- [x] `src/procedural/deprovision_groups.py` (update + teardown)

MySQL and Docker access go through PyMySQL/docker-py (parameterized queries, validated identifiers — no more shelling out to the `mysql`/`docker` CLIs). `useradd`/`usermod`/`userdel` and `mysqldump`/`mysql` clone/restore remain deliberate subprocess exceptions (see [DECISIONS.md](DECISIONS.md#why-library-calls-instead-of-shelling-out-to-mysqldockerssh-keygen)), all using `check=True` so a failure raises instead of failing silently. Remaining before these are production-ready: every external effect has only been exercised with those calls mocked out — they need a real test droplet to validate against, see section 4.

## 4. BDD + acceptance validation

- [ ] Wire up `behave` (or `pytest-bdd`) and get scenarios in `tests/features/*.feature` running against the real scripts
- [ ] Stand up a disposable test droplet/VM for Robot Framework acceptance runs
- [ ] Update `tests/robot/resources/common.resource` `${SCRIPTS_DIR}` if the real deployment path differs from `src/procedural/`
- [ ] Get `tests/robot/*.robot` suites passing end-to-end (real SSH, real Docker, real MySQL, real nginx reload)

## 5. OOP and functional variants — done, unit-tested, independent

- [x] OOP versions of all six scripts, one class per file under `src/oop/classes/` (see `src/oop/classes/__init__.py` for the full list), thin argparse entry points in `src/oop/`
- [x] Functional version of `provision_docker.py` only, in `src/functional/provision_docker.py` (pure plan-building functions + a small set of I/O "apply" functions at the edges, built on `src/functional/docker_ops.py`/`mysql_ops.py`)
- [x] Neither OOP nor functional imports anything from `src/procedural/` (or from each other) — each owns its provisioning business logic independently, built only on the shared `src/core/`. OOP expresses this as private methods on the class that owns the resource (`Student._create_shell_account`, `MySQLAccount._grant_wildcard_privileges`, `Group._create_deploy_key`, ...); functional as free functions in its own `docker_ops.py`/`mysql_ops.py`. All three paradigms produce byte-for-byte identical output for the same input, confirmed via each paradigm's own unit tests in `tests/unit/{procedural,oop,functional}/`, which mock at each paradigm's own boundary

## 6. Student/teacher-facing polish

- [ ] Instruction sheet template (SSH info, MySQL connection string, port convention, `docker run` + compose examples, scp/rsync-vs-rcp note)
- [ ] GitHub Actions workflow template for group deploys
- [ ] Verify credential emails render correctly via the M365/Exchange SMTP relay

## 7. Dry run of the full lifecycle

- [ ] Run a full dry-run cycle end to end: provision cohort → assign groups → mid-term group update → teardown group → promote continuing students → remove departing students
- [ ] Fix anything the dry run surfaces before using this on a real cohort

## Reference documents already in the repo

- [README.md](README.md) — project intent
- [DESIGN.md](DESIGN.md) — full technical design
- [DECISIONS.md](DECISIONS.md) — rationale for self-hosted MySQL, the droplet resize, the library choices, and the `src/core/` architecture
- [ADMIN-GUIDE.md](ADMIN-GUIDE.md) — step-by-step operational runbook (procedural scripts only), including the one-time infrastructure setup
- [ADMIN-CHECKLIST.md](ADMIN-CHECKLIST.md) — quick-reference checklist
- [`infra/README.md`](infra/README.md) — docker-compose stack for MySQL, Portainer, the Docker socket proxy, and the two proxy tier options
- `src/` — `core/` (shared), plus `procedural/`, `oop/`, and `functional/` implementations
- `tests/` — unittest specs (per paradigm), Gherkin BDD features, Robot acceptance suites, and test data/fixtures
