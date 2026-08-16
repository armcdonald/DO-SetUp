# Infrastructure (docker-compose)

Container definitions for the shared services every ITAS droplet setup needs: MySQL, Portainer, the Docker socket proxy, and one of two proxy tiers. This is infrastructure only — it doesn't touch student/teacher accounts or per-student Docker networks; that's what the provisioning scripts in `src/procedural/` do. See [ADMIN-GUIDE.md](../ADMIN-GUIDE.md) for the full one-time setup walkthrough that ties this directory into the rest of the process.

## Files

- `docker-compose.yml` — core services: MySQL, Portainer, docker-socket-proxy, and the shared `edge`/`internal` networks. Always included.
- `docker-compose.nginx-certbot.yml` — **primary** proxy tier, per DESIGN.md: containerized nginx + certbot, hand-edited config.
- `docker-compose.npm.yml` — **alternative** proxy tier, documented separately per DESIGN.md: Nginx Proxy Manager, a web-UI-driven reverse proxy.
- `.env.example` — copy to `.env` and fill in `MYSQL_ROOT_PASSWORD` before running anything.
- `nginx/` — base config and the fixed Portainer server block, used only by the nginx+certbot tier.

## Choosing a proxy tier

Use **nginx + certbot** (the primary tier) if your techs are comfortable hand-editing nginx config files and running certbot commands directly — it's the more transparent, more teachable option, and what the rest of the documentation assumes by default.

Use **NPM** (the alternative tier) if your techs would rather manage certificates and basic routing through a web UI. Be aware this project's routing isn't "set it up once" — new location blocks get added and removed constantly as students and groups are provisioned and deprovisioned, so NPM doesn't remove that ongoing work, it just moves where you do it (NPM's "Custom Nginx Configuration" box per proxy host, instead of a text file). Techs who are already comfortable with plain nginx config will likely find the nginx+certbot tier faster in practice, even though NPM has a lower starting learning curve.

Only bring up one tier at a time — both bind port 443.

## Starting the stack

```bash
cd infra
cp .env.example .env    # then edit .env with a real MySQL root password

# Primary tier:
docker compose -f docker-compose.yml -f docker-compose.nginx-certbot.yml up -d

# — OR — alternative tier:
docker compose -f docker-compose.yml -f docker-compose.npm.yml up -d
```

Full step-by-step (DNS records, certificate issuance, Portainer 2FA setup, connecting this to the provisioning scripts' config.yaml) is in [ADMIN-GUIDE.md](../ADMIN-GUIDE.md), "One-time / annual infrastructure setup" — this README only covers what's in this directory.

## Known manual steps

Two things this compose setup does **not** automate today, both flagged inline in the compose files themselves:

1. **Connecting new student/group networks to the proxy container.** `provision_docker.py` creates each `{username}_net`/`{groupname}_net` Docker network, but doesn't attach the nginx/NPM container to it — that's still a `docker network connect <network_name> itas_nginx` (or `itas_npm`) run by the SA after each provisioning pass.
2. **Applying generated nginx location blocks.** `provision_docker.py` and friends generate the location-block text for each student/group, but writing it into `conf.d/itas/` and reloading nginx is still a manual copy-in step.

Both are called out explicitly in ADMIN-GUIDE.md's per-script sections so they aren't missed.

## Image versions are pinned, deliberately

Every image in these compose files uses a specific version tag, not `:latest` — including `mysql:8.0`, which was pinned from the start. A floating tag on a stateful service (MySQL above all, but also nginx/NPM and certbot) means a routine `docker compose pull && up -d` during a maintenance window can silently jump to a new major version and either fail to start against the existing data volume or start but behave differently than last time you checked. Pin, and bump deliberately — check the image's release notes, test the bump somewhere disposable (see the Raspberry Pi test path in `dev-setup/`), then bump the tag here as its own change.

Current pins: `mysql:8.0`, `nginx:1.27-alpine`, `certbot/certbot:v5.7.0`, `portainer/portainer-ce:2.42.0-alpine`, `tecnativa/docker-socket-proxy:v0.4.2`, `jc21/nginx-proxy-manager:2.15.1`.
