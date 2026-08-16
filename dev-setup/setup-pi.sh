#!/usr/bin/env bash
# setup-pi.sh — bring up a disposable Linux test environment (intended for a
# spare Raspberry Pi, but works on any Debian-based aarch64/amd64 box) and
# run the full test suite for real: unit tests against real libraries, then
# the infra/ docker-compose stack.
#
# WARNING: unlike dev-setup/setup-windows.ps1 (unit tests only, everything
# mocked), this actually creates real Unix accounts, real Docker networks,
# and a real MySQL instance with real credentials on whatever machine you
# run it on. Use a spare/disposable Pi — never the production droplet — and
# tear down (see the end of this script's output) before re-running from
# scratch or repurposing the Pi.
#
# Run from the repository root:
#   bash dev-setup/setup-pi.sh

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_DIR"

echo "== Installing Docker (if needed) =="
if ! command -v docker >/dev/null 2>&1; then
    curl -fsSL https://get.docker.com | sh
    sudo usermod -aG docker "$USER"
    echo ""
    echo "Docker installed and $USER added to the docker group."
    echo "Log out and back in (or run 'newgrp docker' in this shell), then re-run this script."
    exit 0
fi

echo "== Installing uv (if needed) =="
if ! command -v uv >/dev/null 2>&1; then
    curl -LsSf https://astral.sh/uv/install.sh | sh
    echo ""
    echo "uv installed. Run 'source ~/.bashrc' (or open a new shell), then re-run this script."
    exit 0
fi

echo "== Installing Python dependencies =="
uv sync
uv sync --group dev

echo ""
echo "== Running unit tests against real libraries (core, procedural, oop, functional) =="
for layer in core procedural oop functional; do
    echo ""
    echo "--- tests/unit/$layer ---"
    uv run python -m unittest discover -s "tests/unit/$layer" -v
done

echo ""
echo "== Bringing up the infra stack (nginx+certbot tier) =="
cd infra
if [ ! -f .env ]; then
    cp .env.example .env
    RANDOM_PW=$(openssl rand -base64 24)
    sed -i "s|change-me-to-a-long-random-value|$RANDOM_PW|" .env
    echo "Generated a random MYSQL_ROOT_PASSWORD in infra/.env"
fi
export MYSQL_ROOT_PASSWORD
MYSQL_ROOT_PASSWORD=$(grep MYSQL_ROOT_PASSWORD .env | cut -d= -f2)

docker compose -f docker-compose.yml -f docker-compose.nginx-certbot.yml up -d
docker compose -f docker-compose.yml -f docker-compose.nginx-certbot.yml ps
cd "$REPO_DIR"

echo ""
echo "== Done =="
echo "Unit tests ran for real against real pymysql/docker-py/rapidfuzz/pydantic/cryptography."
echo "The infra stack (MySQL, Portainer, docker-socket-proxy, nginx, certbot) is up."
echo ""
echo "This Pi does NOT have real DNS pointed at it, so certificate issuance (ADMIN-GUIDE.md,"
echo "step 1.9) can't be tested end-to-end here -- that's fine, it isn't what this box is for."
echo ""
echo "Next: exercise the provisioning scripts and Robot Framework acceptance suite against this"
echo "real (but disposable) box -- see tests/README.md, 'Acceptance tests (Robot Framework)'."
echo "Update tests/robot/resources/common.resource's \${TEST_HOST}/\${DOMAIN} to point at this Pi first."
echo ""
echo "When you're done testing, tear down with:"
echo "  cd infra && docker compose -f docker-compose.yml -f docker-compose.nginx-certbot.yml down -v"
echo "(the '-v' also removes the MySQL/Portainer/certbot data volumes -- this Pi has real MySQL"
echo "root credentials and possibly real test Unix accounts on it until you do)."
