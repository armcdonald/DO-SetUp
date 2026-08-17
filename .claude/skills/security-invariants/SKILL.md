---
name: security-invariants
description: Use before finishing any change that touches MySQL access, Docker network/identifier handling, subprocess calls (useradd/usermod/userdel, mysqldump/mysql), or SSH key validation anywhere under src/ — in any of the procedural, oop, functional, or core code. Checks the change against this project's documented security rules (DECISIONS.md) so a new call site doesn't reintroduce the injection-style bugs those rules were written to close.
user-invocable: true
---

# Security Invariants for DO-SetUp

This project's `src/core/` and provisioning scripts replaced raw CLI shell-outs with
PyMySQL/docker-py/cryptography specifically to close off injection bugs — full rationale
in `DECISIONS.md`, "Why library calls instead of shelling out to
`mysql`/`docker`/`ssh-keygen`". `groups.yaml` group names are arbitrary instructor-typed
strings by design (DESIGN.md), so nothing about these rules is theoretical — a stray
backtick or semicolon in a group name is a real input, not an edge case. Check any new or
changed code touching these areas against every rule below before calling the work done.

## MySQL

- [ ] Every value in a query is passed as a parameterized `%s` placeholder to PyMySQL —
      never f-string/`.format()`/`%`-interpolated into the SQL text.
- [ ] Identifiers that SQL can't parameterize (database name, username, group name) are
      validated against `^[A-Za-z][A-Za-z0-9_]*$` via `src/core/identifiers.py` **before**
      being backtick-quoted and spliced into the statement. If you're building a
      `` `{name}` `` string anywhere, the value must have passed that check first — find
      the call site and confirm it, don't assume an earlier layer already did it.
- [ ] Access goes through PyMySQL (`src/core/mysql_engine.py` or a paradigm's facade over
      it), not a shelled-out `mysql` CLI call — except the two deliberate exceptions below.

## Docker

- [ ] Network/container names go through the same identifier validation as MySQL
      identifiers before use.
- [ ] Access goes through docker-py (`src/core/docker_engine.py` or a paradigm's facade),
      not a shelled-out `docker` CLI call.

## SSH keys

- [ ] Public keys are validated by actually parsing them
      (`cryptography.hazmat.primitives.serialization.load_ssh_public_key`), not a shallow
      base64-decode-and-hope check. A key that's valid base64 but structurally malformed
      must be rejected — this is what `tests/data/ssh_keys/invalid_corrupted_body.pub`
      exists to prove.
- [ ] Only `ssh-ed25519` and `ssh-rsa` are accepted; anything containing `PRIVATE KEY` is
      rejected outright.
- [ ] Deploy keypairs are generated with `Ed25519PrivateKey.generate()`, not a shelled-out
      `ssh-keygen`.

## The only two subprocess exceptions

`useradd`/`usermod`/`userdel` and `mysqldump`/`mysql` clone/restore are the **sole**
deliberate exceptions to "no CLI shell-outs." If you find or write any other subprocess
call to `mysql`, `docker`, or `ssh-keygen`, that's a regression — replace it with the
library call, don't add it to the exception list.

For these two exceptions specifically:

- [ ] Always list-form `argv` (`["usermod", "-aG", group, user]`), **never** `shell=True`.
- [ ] Every argument has already passed identifier validation — same rule as above, no
      exception for these commands.
- [ ] Called with `check=True` so a failure raises `CalledProcessError` instead of failing
      silently.
- [ ] The MySQL root password reaches these two commands via the `MYSQL_PWD` environment
      variable, never a `-p` flag — a `-p` flag would leak the password into `ps` output.

## Secrets

- [ ] `config.yaml` never holds `MYSQL_ROOT_PASSWORD` or any other secret value directly —
      only the *name* of an environment variable (`mysql_root_password_env`, default
      `MYSQL_ROOT_PASSWORD`). See `DECISIONS.md`, "Why `config.yaml` never holds the MySQL
      root password."
- [ ] The actual secret is read from the environment at run time, not from a file the
      script parses.

## Error handling

- [ ] Every subprocess call and every library call that can fail either uses `check=True`
      or lets the underlying exception (`pymysql`/docker-py exceptions) propagate. No
      `try/except: pass`, no swallowed return codes — a silent failure here means the
      script reports success while the system is left in an inconsistent state, which is
      exactly the failure mode `DECISIONS.md` calls out as unacceptable.

## If you find a violation

Fix it in `src/core/` if the rule is paradigm-neutral (it almost always is — identifier
validation, SSH parsing, and the connection layers all live there). Don't fix it three
times independently in each paradigm's facade unless the violation is actually inside
paradigm-specific code; see [[paradigm-parity]] for how to tell which case you're in.
