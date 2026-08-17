# System Administrator Checklist

Quick-reference checklist to accompany [ADMIN-GUIDE.md](ADMIN-GUIDE.md). Use that guide for the full commands and explanations — this page is just the "did I do everything" pass.

## Annual / one-time infrastructure setup

- [ ] Droplet provisioned or resized (8 vCPU / 16 GB RAM / 160 GB disk)
- [ ] Docker + Docker Compose installed on the droplet
- [ ] Repository cloned onto the droplet (`git clone ... DO-SetUp`)
- [ ] uv installed and `uv sync` run from the project directory
- [ ] Wildcard A record for `{domain}` confirmed in Webnames
- [ ] Separate A record for `portainer.{domain}` confirmed in Webnames
- [ ] `config.yaml` filled in (domain, SMTP relay, archive path, MySQL host/port, Docker socket path, nginx config path)
- [ ] `infra/.env` created from `infra/.env.example` with a real `MYSQL_ROOT_PASSWORD`
- [ ] Same `MYSQL_ROOT_PASSWORD` exported in the droplet's shell profile (not just `.env`) so provisioning scripts can see it
- [ ] Proxy tier chosen (nginx+certbot primary, or NPM alternative — see `infra/README.md`) and core containers running via `docker compose`
- [ ] Wildcard certificate issued (DNS-01 preferred; HTTP-01 fallback documented if needed)
- [ ] Portainer nginx block copied into place and nginx reloaded (nginx+certbot tier only)
- [ ] Portainer two-factor auth enabled
- [ ] Nightly host backup confirmed running (covers MySQL container's data volume)
- [ ] Nightly `mysqldump` confirmed running
- [ ] Offsite archive destination confirmed reachable

## Start of term

- [ ] `roster.yaml` prepared with all four group keys (`yr1-bits`, `yr2-bits`, `yr1-sac`, `yr2-sac`)
- [ ] `wordpress: true` added to any student entry that needs a WordPress instance (opt-in, off by default)
- [ ] Separate teacher roster file prepared
- [ ] `uv run src/procedural/provision_students.py --dry-run` reviewed — no unexpected collisions
- [ ] `uv run src/procedural/provision_students.py` run for real
- [ ] `uv run src/procedural/provision_teachers.py` run
- [ ] `uv run src/procedural/provision_docker.py --mode personal` run
- [ ] Each new student's `username_net` connected to the nginx/NPM container (`docker network connect`)
- [ ] Generated nginx blocks copied into `infra/nginx/conf.d/itas/` and nginx reloaded (including each WordPress-flagged student's `~username/wp/` block)
- [ ] Spot-checked one student's instruction sheet and confirmed SSH login works and container URLs resolve
- [ ] If any student was flagged for WordPress: confirmed their `username_wp` database exists and `~username/wp/` resolves

## Per-assignment (project groups)

- [ ] `groups.yaml` updated to reflect current assignment's teams
- [ ] `uv run src/procedural/provision_docker.py --mode group --dry-run` reviewed — check unassigned-student warnings, fuzzy-match suggestions, and multi-group flags
- [ ] `uv run src/procedural/provision_docker.py --mode group` run for real
- [ ] Each new group's `groupname_net` connected to the nginx/NPM container (`docker network connect`)
- [ ] Generated group nginx block copied into `infra/nginx/conf.d/itas/` and nginx reloaded
- [ ] Group deploy key and GitHub Actions workflow confirmed working for at least one group
- [ ] Mid-assignment membership changes applied via `uv run src/procedural/deprovision_groups.py --mode update` as needed
- [ ] Group torn down via `uv run src/procedural/deprovision_groups.py --mode teardown --archive` once the assignment ends

## End of term

- [ ] Continuing-student list finalized
- [ ] `uv run src/procedural/deprovision.py --mode promote` run for continuing students
- [ ] Departing-student list finalized
- [ ] `uv run src/procedural/deprovision.py --mode remove --dry-run` reviewed for departing students
- [ ] `uv run src/procedural/deprovision.py --mode remove` run for real (archiving on by default)
- [ ] Confirmation emails received for all removals
- [ ] Archived files/dumps spot-checked at the offsite path

## Before anything destructive

- [ ] Ran with `--dry-run` first
- [ ] Archiving left on unless you're certain the data doesn't need to be retained
- [ ] Explicit confirmation given if using `--no-archive` / `--wipe`
