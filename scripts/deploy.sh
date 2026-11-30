#!/usr/bin/env bash
# Deploys Just4Park on the EC2 host. Idempotent; run as the deploy user (ubuntu)
# with passwordless sudo. See docs/deployment.md.
#
# Python deps are installed editable (`pip install -e .`): the services run from
# the /opt/just4park checkout, so a `git reset` is all it takes to update code.
#
# Usage: deploy.sh [COMMIT_SHA]   (default: origin/main; CD passes the SHA that CI tested)
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/just4park}"
ENV_FILE="${ENV_FILE:-/etc/just4park/env}"
WEB_ROOT="${WEB_ROOT:-/var/www/just4park}"
SERVICES=(user lots marketplace ai appeals)
# service:port pairs for the health check
HEALTH_ENDPOINTS=(user:8001 lots:8002 marketplace:8003 ai:8004 appeals:8005)

log() { printf '==> %s\n' "$*"; }

TARGET="${1:-origin/main}"
if [ "$TARGET" != "origin/main" ] && ! [[ "$TARGET" =~ ^[0-9a-f]{40}$ ]]; then
  echo "Usage: deploy.sh [40-hex commit SHA]; got: $TARGET" >&2
  exit 2
fi

cd "$APP_DIR"

log "Updating code ($TARGET)"
git fetch --prune origin
git reset --hard "$TARGET"

log "Python environment"
if [ ! -x .venv/bin/python ]; then
  python3.12 -m venv .venv
fi
.venv/bin/pip install --quiet --upgrade pip
.venv/bin/pip install --quiet -e .

log "Database migrations"
set -a
# shellcheck disable=SC1090
source "$ENV_FILE"
set +a
.venv/bin/alembic upgrade head

log "Building frontend"
(
  cd frontend
  npm ci --no-audit --no-fund
  npm run build
)
sudo mkdir -p "$WEB_ROOT"
sudo rsync -a --delete frontend/dist/ "$WEB_ROOT"/

log "Installing systemd units"
for svc in "${SERVICES[@]}"; do
  sudo install -m 644 "deploy/systemd/just4park-$svc.service" /etc/systemd/system/
done
# Daily purge of uploaded ticket files past their 90-day retention.
sudo install -m 644 deploy/systemd/just4park-appeals-purge.service /etc/systemd/system/
sudo install -m 644 deploy/systemd/just4park-appeals-purge.timer /etc/systemd/system/
# Daily retention pruning for the parking occupancy forecast history.
sudo install -m 644 deploy/systemd/just4park-occupancy-prune.service /etc/systemd/system/
sudo install -m 644 deploy/systemd/just4park-occupancy-prune.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now just4park-appeals-purge.timer >/dev/null 2>&1
sudo systemctl enable --now just4park-occupancy-prune.timer >/dev/null 2>&1
for svc in "${SERVICES[@]}"; do
  sudo systemctl enable "just4park-$svc" >/dev/null 2>&1
  sudo systemctl restart "just4park-$svc"
done

log "Configuring nginx"
: "${PUBLIC_DOMAIN:?PUBLIC_DOMAIN must be set in $ENV_FILE}"
if ! [[ "$PUBLIC_DOMAIN" =~ ^[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?(\.[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?)+$ ]]; then
  echo "PUBLIC_DOMAIN is not a valid hostname: $PUBLIC_DOMAIN" >&2
  exit 1
fi
if sudo test -f "/etc/letsencrypt/live/$PUBLIC_DOMAIN/fullchain.pem"; then
  template=nginx/just4park.https.conf.template
  log "Certificate found for $PUBLIC_DOMAIN: serving HTTPS"
else
  template=nginx/just4park.http.conf.template
  log "No certificate for $PUBLIC_DOMAIN yet: serving HTTP only (see docs/deployment.md)"
fi
sudo mkdir -p /var/www/letsencrypt
sudo install -m 644 nginx/just4park-app.conf /etc/nginx/just4park-app.conf
sed "s/__DOMAIN__/$PUBLIC_DOMAIN/g" "$template" | sudo tee /etc/nginx/sites-available/just4park >/dev/null
sudo ln -sf /etc/nginx/sites-available/just4park /etc/nginx/sites-enabled/just4park
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl reload nginx

log "Health checks"
failed=0
for entry in "${HEALTH_ENDPOINTS[@]}"; do
  name="${entry%%:*}"
  port="${entry##*:}"
  ok=0
  for _ in $(seq 1 15); do
    if curl -fsS "http://127.0.0.1:$port/health" >/dev/null 2>&1; then
      ok=1
      break
    fi
    sleep 2
  done
  if [ "$ok" -eq 1 ]; then
    log "$name (:$port) healthy"
  else
    log "$name (:$port) UNHEALTHY after 30s; see: journalctl -u just4park-$name -n 50"
    failed=1
  fi
done
if [ "$failed" -ne 0 ]; then
  exit 1
fi
log "Deploy complete"
