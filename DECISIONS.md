# Design Decisions

Rationale for the infrastructure and implementation choices in this year's setup, for anyone reviewing [DESIGN.md](DESIGN.md) before build. See [PROJECT-TASKLIST.md](PROJECT-TASKLIST.md) for how these land in the build order.

## Why self-hosted MySQL instead of the managed instance

The current managed MySQL instance is 1 vCPU / 1 GB RAM, capped at 75 concurrent connections, and costs $15/month. Two things about it don't fit this project's needs.

First, managed MySQL on DigitalOcean doesn't allow wildcard grants (`GRANT ... ON `username_%`.*`), which is exactly the permission model this design depends on for seeded and multi-schema per-student databases. Working around that restriction would mean either giving up the wildcard convention or maintaining a much more manual, per-database grant process for every student, every term.

Second, at 75 students the connection cap is tight. A managed instance limited to 75 connections leaves effectively no headroom once you account for teacher accounts, project group accounts, and any script briefly opening multiple connections during provisioning.

Self-hosting MySQL in a container on the main droplet removes both constraints: full root access means wildcard grants work as designed, and there's no artificial connection ceiling — the actual limit becomes the droplet's own resources. It also changes the backup story: instead of relying on the managed instance's own backup mechanism, the MySQL container is covered by the same nightly host-level backup as everything else, with a nightly `mysqldump` as a second line of defense.

Cost-wise this is close to a wash: dropping the $15/month managed instance while resizing the droplet upward (see below) works out to roughly a $9/month net increase overall, for meaningfully more headroom and the wildcard-grant capability the design needs.

## Why the droplet is being resized

The droplet is moving from 4 vCPU / 8 GB RAM / 80 GB disk to 8 vCPU / 16 GB RAM / 160 GB disk. Two things are now running on the same box that weren't competing for resources before.

The self-hosted MySQL container (see above) needs real memory and disk headroom that used to live entirely on DigitalOcean's managed infrastructure — it's now sharing the droplet with everything else instead of running separately.

At the same time, this design targets up to 75 students, each running as many as 9 containers at once (`c1`–`c9`), plus project group containers on top of that. Even with per-container resource limits (1 CPU, 512 MB, 100 PIDs), that's a lot of simultaneous headroom to reserve across a worst-case scenario of most students running most of their container slots at once, on top of the reverse proxy, certbot, Portainer, and the MySQL container itself.

The resized specs aren't sized for average-case load — they're sized so a worst-case day (everyone testing containers right before an assignment is due, say) doesn't degrade the environment for everyone else.

## Why library calls instead of shelling out to `mysql`/`docker`/`ssh-keygen`

The scripts originally built every MySQL statement by interpolating a username or group name into an f-string and passing it to the `mysql` CLI via `subprocess`, and similarly shelled out to `docker network create`/`rm` and `ssh-keygen`. That works, but it's the same pattern that produces SQL injection bugs in application code — a `groups.yaml` group name is an arbitrary instructor-typed string per DESIGN.md, and nothing stopped one from containing a stray backtick or semicolon.

Three changes close that off:

- **PyMySQL**, with every value passed as a parameterized `%s` placeholder rather than string-interpolated. Identifiers (database/user/group names, which SQL can't parameterize the normal way) are validated against a strict `^[A-Za-z][A-Za-z0-9_]*$` pattern before being backtick-quoted and spliced in — see `src/core/identifiers.py`. `groups.yaml` names are still free text at the YAML level; this is the one point where that freedom is constrained before anything touches MySQL or Docker.
- **docker-py**, talking to the Docker Engine API directly instead of shelling out to the `docker` CLI. Network names go through the same identifier check.
- **cryptography**, generating deploy keypairs (`Ed25519PrivateKey.generate()`) instead of shelling out to `ssh-keygen`, and validating submitted SSH public keys by actually parsing them (`load_ssh_public_key`) rather than a shallow base64-decode-and-hope check — this catches a key that's valid base64 but structurally malformed, which the old check would have accepted.

Two subprocess calls remain, deliberately: `useradd`/`usermod`/`userdel` (no safe non-subprocess way to manage Linux accounts from Python) and `mysqldump`/`mysql` for full database clone/restore (no pure-Python equivalent that reliably reproduces a full schema+data dump). Both are always called with a list-form argv — never `shell=True` — and only after their arguments have passed the same identifier validation as everything else. The MySQL root password reaches these two commands via the `MYSQL_PWD` environment variable rather than a `-p` flag, so it never shows up in `ps` output.

Every one of these subprocess and library calls uses exceptions for error checking (`check=True`, letting `CalledProcessError`/`pymysql` exceptions propagate) rather than swallowing failures — a `usermod` or `mysqldump` that silently failed used to leave the system in a state the script itself couldn't detect.

## Why config.yaml never holds the MySQL root password

`config.yaml` is meant to be a plain, shareable file — copied between SAs, checked into version control if useful, read by every script by default. A database root password doesn't belong in a file like that. Instead, `config.yaml` holds the *name* of an environment variable (`mysql_root_password_env`, default `MYSQL_ROOT_PASSWORD`), and every script reads the actual value from the environment at run time. `infra/.env.example` documents the one place this needs to be set for the MySQL container itself; ADMIN-GUIDE.md's one-time setup also has the SA export the same value in the droplet's shell profile so the provisioning scripts can reach it too.

## Why WordPress reuses the student's personal MySQL account instead of a separate credential

Opt-in per-student WordPress (`wordpress: true` in `roster.yaml`, per DESIGN.md
"Personal dev environment") needs a database and something to connect to it with. The
tempting design is to give WordPress its own MySQL user, the same way project groups get
their own dedicated account — but that runs into a real sequencing problem this codebase
already has to live with: `provision_students.py` and `provision_docker.py` are separate
script invocations, run in that order per ADMIN-GUIDE.md, and neither persists secrets
to disk for the other to read (see "Why `config.yaml` never holds the MySQL root
password," above, for why that's a hard rule here, not an oversight). A WordPress-specific
password minted during the `provision_docker.py` run would have nowhere safe to go except
straight into a generated file — exactly the kind of plaintext-secret-on-disk this
project avoids everywhere else.

The database the student's personal account (`provision_students.py`) already creates a
wildcard grant on — `GRANT ALL PRIVILEGES ON `` `username\_%` ``.* TO username@%` — already
covers a `username_wp` database the moment it exists, with zero extra grant statements.
So `provision_wordpress_db`/`provision_wordpress`/`create_wordpress_database` (procedural/
OOP/functional respectively) only ever run `CREATE DATABASE IF NOT EXISTS username_wp`.
The generated `docker-compose.yml` template points `WORDPRESS_DB_USER` at the student's
own username and leaves `WORDPRESS_DB_PASSWORD` as a placeholder for the student to fill
in from the credentials email they already received — one credential per student, not
two, and no new secret-handling surface to get wrong.

The one place this costs something: WordPress's database access is exactly as broad as
the student's own (anything under `username_%`), not scoped to `username_wp` alone.
That's an accepted tradeoff, not an oversight — the wildcard grant already gives the
student that reach directly, so a WordPress-specific credential wouldn't actually narrow
what's reachable from inside their own containers, only add a second password to manage.

## Why a shared `src/core/` package instead of each paradigm importing from `src/procedural/`

I decided to create three versions of the script: procedural, OOP, and functional.The three versions are independent implementations of the same design.I did this with the idea that, if they work, I could show students how to use the same design in different paradigms. The functional paradigm is the one I am least familiar with, so I only created one of the scripts in that paradigm.

Early in the build, the OOP and functional paradigms' `common.py`/`mysql_client.py`/`docker_client.py` equivalents simply imported the real implementations from `src/procedural/`. That's a shortcut with a real cost: it makes "three independent paradigm implementations of the same design," which is the entire pedagogical point of this project per DESIGN.md, actually mean "one implementation (procedural) plus two thin re-skins of it." A student reading `src/oop/classes/student.py` and finding it import `create_shell_account` from `src.procedural.provision_students` would reasonably conclude the OOP version isn't really independent — and they'd be right.

The fix is a small internal package, `src/core/`, that holds only the pieces that have exactly one correct behavior regardless of paradigm: identifier safety, SSH key structural validation, the config/roster YAML schemas, fuzzy-match matching, username/password generation, and the raw PyMySQL/docker-py connection layers (`mysql_engine.py`, `docker_engine.py`). None of this is business logic — it's the equivalent of a standard library function, and duplicating it three times over would mean three chances to get the same validation regex subtly wrong, not three meaningfully different designs. `src/core/` is deliberately not documented anywhere as a "fourth paradigm" — it has no argparse entry point and nothing in DESIGN.md's script list points at it.

Everything with actual design-relevant shape — grant patterns, account provisioning orchestration, deploy-key generation, nginx/CI template rendering — is implemented independently in each of `src/procedural/`, `src/oop/classes/`, and `src/functional/`, built on top of `src/core/` rather than on each other. Procedural expresses this as free functions; OOP as private methods on the class that owns the resource (`Student._create_shell_account`, `MySQLAccount._grant_wildcard_privileges`, `Group._create_deploy_key`); functional as pure plan-building functions plus a small set of `apply_*` I/O-edge functions in `functional/docker_ops.py`/`functional/mysql_ops.py`. All three produce byte-for-byte identical output for the same input, per DESIGN.md's requirement — verified by each paradigm's own unit test suite, which mocks at each paradigm's own boundary rather than a shared one.
