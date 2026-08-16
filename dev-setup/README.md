# Dev/test environment setup

Two scripts for verifying this codebase somewhere with real network access and, for the Pi path, real Linux behavior — neither is available in the sandbox this codebase was originally built and reviewed in (see [`../tests/README.md`](../tests/README.md), "A note on this sandbox").

## `setup-windows.ps1` — unit tests only

Run on your Windows dev machine:

```powershell
powershell -ExecutionPolicy Bypass -File dev-setup\setup-windows.ps1
```

Installs `uv` if needed, runs `uv sync` (pulls in pymysql, docker-py, rapidfuzz, pydantic, cryptography), then runs every layer under `tests/unit/`. Everything in that suite mocks the real system calls (`useradd`, Docker, MySQL, SMTP), so it runs fine on Windows and verifies the actual decision logic for real for the first time — username generation, SSH key validation, config/roster validation, grant patterns, dry-run behavior, and so on.

This does **not** exercise the provisioning scripts for real, or the Robot Framework acceptance suite — both need genuine Linux account/Docker/MySQL behavior. That's what the Pi script is for.

## `setup-pi.sh` — real Linux, disposable

Run on a spare Raspberry Pi (or any Debian-based Linux box you're willing to throw away and rebuild):

```bash
bash dev-setup/setup-pi.sh
```

Installs Docker and `uv` if needed, runs the full unit test suite again (this time for real, since a real Linux box has real network access), then brings up the `infra/` docker-compose stack (MySQL, Portainer, docker-socket-proxy, nginx+certbot).

**This script creates real state on whatever machine it runs on** — a real MySQL instance with a real (randomly generated) root password, real Docker networks, and later, if you go on to run the provisioning scripts or Robot Framework suite against this box, real Unix accounts. That's the point — it's meant to be a faithful rehearsal of what happens on the actual droplet — but it means: use a spare/disposable Pi, never anything you also use for something else, and tear down with the command the script prints at the end before repurposing it.

The script stops short of running the provisioning scripts or Robot Framework suite itself, since both need you to set values first (`tests/robot/resources/common.resource`'s `${TEST_HOST}`/`${DOMAIN}`) — it prints exactly what to do next.

## Recommended order

1. `setup-windows.ps1` first — fast, no new hardware, catches anything library-dependent that could only be reviewed (not run) before now.
2. `setup-pi.sh` next — validates the parts Windows can't: real account creation, real Docker, the full infra stack, and eventually the Robot Framework acceptance suite.
3. Only after both are clean, follow [`../ADMIN-GUIDE.md`](../ADMIN-GUIDE.md) against the real droplet.
