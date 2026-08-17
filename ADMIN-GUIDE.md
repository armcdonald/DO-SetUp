# System Administrator Guide

This is the runbook for standing up, maintaining, and tearing down the ITAS shared droplet environment. It assumes the procedural version of each script — e.g. `src/procedural/provision_students.py` — since that's what admins run day to day. OOP and functional versions of the same scripts exist for teaching purposes and produce identical results (I hope); this guide does not use them.

For the full technical design behind every step below, see [DESIGN.md](DESIGN.md). For project intent, see [README.md](README.md). For a quick-reference checklist version of this guide, see [ADMIN-CHECKLIST.md](ADMIN-CHECKLIST.md).

All scripts have defaults for every flag, support `--config FILE` to point at a non-default config file, and support `--dry-run` to preview changes before making them. Run any script with `--dry-run` first if you're unsure what it will do.

## 0. Where things run — read this first if you haven't used Docker before

Everything in this project lives on one Linux server (the droplet). But two different kinds of things run on it, and it matters which is which:

- **The provisioning scripts** (`src/procedural/provision_students.py` and friends) are plain Python programs. You run them by SSHing into the droplet and typing a command at the shell prompt, exactly like any other command-line tool. They create real Unix user accounts, talk to MySQL over the network, and write files — nothing about running them is different from running any other script on a Linux server.
- **nginx, MySQL itself, Portainer, and the Docker socket proxy** run inside **containers** — think of a container as a small, isolated box that has its own copy of a program and everything it needs to run, kept separate from the rest of the server and from other containers. You don't SSH *into* a container to use it day to day; you start, stop, and check on containers with the `docker compose` command, run from the regular shell.
- **`docker compose`** is the tool that starts and stops a whole group of containers together, based on a `docker-compose.yml` file that lists what to run and how they connect to each other. You'll only touch this in section 1 (one-time setup) and occasionally in section 5 (maintenance) — day-to-day provisioning never needs it.

So the mental model is: SSH into the droplet once, and from that same shell prompt you'll sometimes run `uv run src/procedural/...` (a Python script, acting directly on the server) and sometimes run `docker compose ...` (starting or checking the containers nginx/MySQL/Portainer run inside). Both are typed at the same terminal — there's no separate login or separate machine involved.

## 1. One-time / annual infrastructure setup

Do this once per year, or when standing up a fresh droplet/VM. Every command in this section is run over SSH, at the droplet's regular shell prompt (not inside any container).

1. **Provision or resize the droplet.** Target size: 8 vCPU / 16 GB RAM / 160 GB disk. This is done through your hosting provider's control panel (DigitalOcean, Proxmox, etc.), not from the command line.

2. **Install Docker and Docker Compose, if they aren't already on the droplet.**
   ```
   curl -fsSL https://get.docker.com | sh
   ```
   This installs both `docker` and the `docker compose` subcommand. Confirm with `docker compose version`.

3. **Clone this repository onto the droplet.**
   ```
   git clone <this repository's URL> DO-SetUp
   cd DO-SetUp
   ```
   Everything below assumes you're inside this `DO-SetUp` directory.

4. **Install uv, then install the Python dependencies.**
   ```
   curl -LsSf https://astral.sh/uv/install.sh | sh
   uv sync
   ```
   `uv sync` reads `pyproject.toml` and installs everything the scripts need (PyYAML, PyMySQL, docker-py, rapidfuzz, pydantic, cryptography) into a local `.venv` — you never activate this yourself; every `uv run ...` command below picks it up automatically.

5. **Confirm DNS in Webnames.** You need a wildcard A record for the configured domain (default `appdev.itas.ca`) and a separate A record for `portainer.{domain}`.

6. **Fill in `config.yaml`** (copy from the example in the repo root to start or roll your own and hope). Set the domain/subdomain, SMTP relay, archive path, MySQL host/port, Docker socket path, and nginx config path. Every script reads this file by default — you shouldn't need to pass most flags by hand. See [DESIGN.md](DESIGN.md#provisioning-scripts-python-argparse) for the full list of keys, and [`src/core/config_schema.py`](src/core/config_schema.py) for every key's exact name and default.

7. **Set the MySQL root password.** This is the one secret that never lives in `config.yaml` — see [DECISIONS.md](DECISIONS.md) for why.
   ```
   cd infra
   cp .env.example .env
   ```
   Edit `.env` and set `MYSQL_ROOT_PASSWORD` to a long random value. Then, back at your regular shell (not inside `infra/`), export the same value so the provisioning scripts can see it too — add this to the droplet's shell profile (e.g. `/etc/profile.d/itas.sh`) so it survives reboots and new SSH sessions, rather than typing it every time:
   ```
   export MYSQL_ROOT_PASSWORD='the-same-value-you-put-in-.env'
   ```

8. **Start the core containers** (MySQL, Portainer, the Docker socket proxy) plus your chosen proxy tier. See [`infra/README.md`](infra/README.md) for the full explanation of the two proxy tier options (nginx+certbot vs. Nginx Proxy Manager) — pick one, don't run both, I assume nginx+certbot, but that is a decision above my paygrade:
   ```
   cd infra
   docker compose -f docker-compose.yml -f docker-compose.nginx-certbot.yml up -d
   ```
   Check everything came up with `docker compose ps` — you should see `itas_mysql`, `itas_portainer`, `itas_docker_socket_proxy`, `itas_nginx`, and `itas_certbot` all listed as `running`/`healthy`. Then return to the repository root: `cd ..`.

9. **Issue the wildcard certificate.** DNS-01 is preferred (via the Webnames API), since it's required for a wildcard cert anyway:
   ```
   docker compose -f infra/docker-compose.yml -f infra/docker-compose.nginx-certbot.yml exec certbot \
     certbot certonly --manual --preferred-challenges dns \
     -d appdev.itas.ca -d '*.appdev.itas.ca'
   ```
   Certbot will print a DNS TXT record to add — add it in Webnames, wait for it to propagate, then confirm in the prompt. If the Webnames API isn't available for automated DNS-01, fall back to the HTTP-01 method (single-domain only, no wildcard): drop the `-d '*.appdev.itas.ca'` and `--preferred-challenges dns` and instead pass `--webroot -w /var/www/certbot`, which the nginx container already serves per `nginx/nginx.conf`.

10. **Copy the Portainer nginx block into place and reload nginx.**
    ```
    cp infra/nginx/conf.d/00-portainer.conf.example infra/nginx/conf.d/00-portainer.conf
    ```
    Edit it to replace `appdev.itas.ca` with your actual domain if different, then:
    ```
    docker compose -f infra/docker-compose.yml -f infra/docker-compose.nginx-certbot.yml exec nginx nginx -s reload
    ```

11. **Set up Portainer.** Visit `https://portainer.{domain}`, create the admin account, and enable two-factor auth immediately — this is the only account tier with visibility into every student's containers.

12. **Confirm backups are running.** Nightly host-level backup (covers the MySQL container's data volume) and nightly `mysqldump` as a secondary safety net. Confirm the offsite archive destination (`archive_path` in `config.yaml`) is reachable — the deprovisioning scripts write to it but don't manage retention themselves.

## 2. Start of term — bring in a new cohort

Everything in this section and below runs as plain `uv run ...` commands at the regular shell prompt — no `docker compose` needed unless a step says so.

1. **Prepare `roster.yaml`.** One entry per student under the correct group key (`yr1-bits`, `yr2-bits`, `yr1-sac`, `yr2-sac`), each with `name` and `email`. Add `wordpress: true` to an entry if that student needs a WordPress instance — it's opt-in per student, off by default, so most entries won't need it. Prepare a separate teacher roster file (name + email, no group key).
2. **Dry-run student provisioning:**
   ```
   uv run src/procedural/provision_students.py --roster roster.yaml --dry-run
   ```
   Check the output for username collisions or anything unexpected before running for real.
3. **Run it for real:**
   ```
   uv run src/procedural/provision_students.py --roster roster.yaml
   ```
   This creates each student's shell account, Unix group membership, Docker socket proxy scoping, MySQL user + database, and emails credentials — all in one pass. It's idempotent, so re-running after fixing a roster typo won't duplicate anything.
4. **Provision teachers:**
   ```
   uv run src/procedural/provision_teachers.py --roster teacher_roster.yaml
   ```
5. **Provision personal Docker environments:**
   ```
   uv run src/procedural/provision_docker.py --mode personal --roster roster.yaml
   ```
   This creates each student's isolated `username_net` Docker network and generates (but does not yet apply — see the note below) their nginx container-routing blocks and instruction sheet. Students flagged `wordpress: true` in `roster.yaml` also get a `username_wp` MySQL database (created immediately, not just generated), an nginx block for `{domain}/~username/wp/`, and a generated `docker-compose.yml` WordPress template — see DESIGN.md ("MySQL", "Provisioning Scripts").
6. **Connect each new student network to nginx**, so nginx can actually reach the containers on it (see [`infra/README.md`](infra/README.md), "Known manual steps" — this isn't automated yet):
   ```
   docker network connect jsmith_net itas_nginx
   ```
   Repeat for each student's `username_net`, or script a loop over the roster.
7. **Apply the generated nginx blocks.** `provision_docker.py`'s output includes each student's location block text (plus a WordPress block for any student flagged `wordpress: true`); copy it into a file under `infra/nginx/conf.d/itas/` (create the directory if it doesn't exist yet) and reload nginx:
   ```
   docker compose -f infra/docker-compose.yml -f infra/docker-compose.nginx-certbot.yml exec nginx nginx -s reload
   ```
8. **Spot-check a student's instruction sheet** and confirm they can SSH in with their submitted key and reach their container slots at the expected URL.

## 3. Assigning project groups (per assignment)

Groups are separate from the yearly roster and change every assignment — expect to run this multiple times per term.

1. **Prepare or update `groups.yaml`.** List each group name (arbitrary — no naming convention required) with the students in it. This file is always treated as the *complete current state*: anyone not listed under a group is removed from it on the next run.
2. **Dry-run first:**
   ```
   uv run src/procedural/provision_docker.py --mode group --groups groups.yaml --dry-run
   ```
   Review the warnings: students in the roster but not in any group (informational only — solo work may be valid), names in `groups.yaml` that don't match the roster (fuzzy-matched suggestions shown), and students listed in more than one group (flagged for your confirmation).
3. **Run for real:**
   ```
   uv run src/procedural/provision_docker.py --mode group --groups groups.yaml
   ```
   This creates each group's Docker network and MySQL account, grants member students access to the group schema, generates the group's nginx location block and GitHub Actions deploy workflow, and issues a group-scoped deploy key chrooted to that group's directory.
4. **Connect each new group network to nginx**, same as for students in section 2:
   ```
   docker network connect pez_net itas_nginx
   ```
5. **Apply the generated group nginx block** the same way as in section 2, step 7, then reload nginx.
6. **To update group membership mid-assignment** (add/remove members without a full teardown):
   ```
   uv run src/procedural/deprovision_groups.py --groups groups.yaml --mode update
   ```
7. **To tear a group down at the end of an assignment:**
   ```
   uv run src/procedural/deprovision_groups.py --groups groups.yaml --mode teardown --archive
   ```
   Use `--wipe` instead of `--archive` only if you're certain the group's work doesn't need to be retained — it requires explicit confirmation.

## 4. End of term

Two separate things happen at term boundary: continuing students move up a year, and departing students are removed.

1. **Promote continuing students** (safe, non-destructive — only changes Unix group membership):
   ```
   uv run src/procedural/deprovision.py --roster continuing_students.yaml --mode promote
   ```
   This moves each named student from `yr1-*` to the matching `yr2-*` group. Accounts, Docker networks, and MySQL data are untouched. Always pass an explicit list — the script never guesses who's continuing.
2. **Remove departing students:**
   ```
   uv run src/procedural/deprovision.py --roster departing_students.yaml --mode remove --dry-run
   ```
   Review the dry-run output, then run without `--dry-run`. By default this archives each student's static files and a MySQL dump to the configured offsite path before deleting their shell account, Docker network, and MySQL user/schemas, and emails a confirmation when done. Only pass `--no-archive` if you're certain the data doesn't need to be retained — it requires explicit confirmation. Afterward, disconnect and remove the student's now-unused network:
   ```
   docker network disconnect username_net itas_nginx
   docker network rm username_net
   ```
   (The script removes the network itself via docker-py already — this cleanup is only needed if it was left attached to nginx per step 2.6.)

## 5. Common maintenance tasks

- **Add a late-enrolling student:** add them to `roster.yaml` and re-run `uv run src/procedural/provision_students.py` and `uv run src/procedural/provision_docker.py` — both are idempotent (big word of the day), so existing students are left alone. Don't forget steps 2.6–2.7 (connect network to nginx, apply the nginx block) for the new student only.
- **Add WordPress to an existing student:** set `wordpress: true` on that student's `roster.yaml` entry and re-run `uv run src/procedural/provision_docker.py --mode personal --roster roster.yaml` — idempotent, so nothing else about them changes. Apply the newly generated `{domain}/~username/wp/` nginx block the same way as step 2.7, then reload nginx.
- **Rotate a student's SSH key:** re-run `uv run src/procedural/provision_students.py` for that student's roster entry with the new key; the validator still only accepts `ssh-ed25519` or `ssh-rsa` and rejects anything that looks like a private key.
- **Grant a shared or seeded database:**
  ```
  uv run src/procedural/provision_mysql.py --mode shared --roster roster.yaml
  uv run src/procedural/provision_mysql.py --mode seeded --template midterm_template --roster roster.yaml
  ```
- **Check on containers:** `docker compose -f infra/docker-compose.yml -f infra/docker-compose.nginx-certbot.yml ps` shows what's running; `... logs -f mysql` (or `nginx`, `portainer`) tails a container's logs if something looks wrong.
- **Restart a container** (e.g. after editing `nginx/nginx.conf` directly, which needs a full restart rather than a reload): `docker compose -f infra/docker-compose.yml -f infra/docker-compose.nginx-certbot.yml restart nginx`.
- **Certificate renewal issues:** certbot renews automatically in the background (see the `certbot` service's entrypoint in `infra/docker-compose.nginx-certbot.yml`). If DNS-01 stops working (e.g. Webnames API changes), fall back to the HTTP-01 method described in step 1.9.
- **A student can't see their own containers in Portainer:** confirm they're using their own Portainer Team/Endpoint login, not attempting instructor-level access — students are scoped to their own containers by design.
- **The droplet was rebooted:** containers restart automatically (`restart: unless-stopped` on every service), but confirm `MYSQL_ROOT_PASSWORD` is still exported in the shell profile (step 1.7) before running any provisioning script — it won't persist across a reboot unless it's in a profile file, not just typed at a prompt.

## 6. Before you run anything destructive

Every destructive action (`uv run src/procedural/deprovision.py --mode remove`, `uv run src/procedural/deprovision_groups.py --mode teardown --wipe`) requires a dry-run preview and, for `--no-archive`/`--wipe`, explicit confirmation. If you're ever unsure what a command will do, run it with `--dry-run` first — this is true for every script in this project.
