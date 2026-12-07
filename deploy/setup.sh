#!/usr/bin/env bash
# One-time setup of Static Trace (sales app, AI pictures, Studio, client links) on a
# fresh Ubuntu 24.04 server.
# Run as root from the folder you unpacked the bundle into:
#     sudo bash deploy/setup.sh [your-domain]
# Without a domain it uses <server-ip>.sslip.io, a free name that points at
# the server, so HTTPS works from day one.
# Running it again is safe: it updates the code and keeps the data and keys
# (see update_app.sh).
set -euo pipefail

[ "$(id -u)" -eq 0 ] || { echo "Run with sudo."; exit 1; }
SRC="$(cd "$(dirname "$0")/.." && pwd)"
[ -f "$SRC/backend/main.py" ] || { echo "Run this from the unpacked bundle (backend/ not found)."; exit 1; }

APP=/opt/visualizer
DATA=/var/lib/visualizer
ENV_FILE=/etc/visualizer.env

DOMAIN="${1:-}"
if [ -z "$DOMAIN" ]; then
  IP="$(curl -4fsS https://api.ipify.org || hostname -I | awk '{print $1}')"
  DOMAIN="${IP//./-}.sslip.io"
fi
echo "==> Address: https://$DOMAIN"

# The automatic cabinet outline needs about 2 GB of memory at its peak.
# A swap file keeps a small server from crashing when two run at once.
if [ ! -f /swapfile ] && [ "$(awk '/MemTotal/{print $2}' /proc/meminfo)" -lt 7000000 ]; then
  echo "==> Adding a 2 GB swap file"
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

echo "==> Installing system packages"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq python3-venv python3-pip caddy ufw unattended-upgrades >/dev/null

id viz >/dev/null 2>&1 || useradd --system --home "$APP" --shell /usr/sbin/nologin viz
mkdir -p "$APP" "$DATA/visualizer" "$DATA/office" "$DATA/catalog"

echo "==> Installing Python packages (a few minutes the first time)"
[ -d "$APP/venv" ] || python3 -m venv "$APP/venv"
"$APP/venv/bin/pip" install -q --upgrade pip
"$APP/venv/bin/pip" install -q -r "$SRC/backend/requirements.txt"

echo "==> Copying the app"
# Stopped, so nothing is saved into the old folder meanwhile. If anything fails
# from here on, the app is started again instead of being left off.
trap 'echo "Setup stopped early; starting the app again."; systemctl start visualizer 2>/dev/null || true' ERR
systemctl stop visualizer 2>/dev/null || true
bash "$SRC/deploy/update_app.sh" "$SRC/backend" "$APP"
# The starting price list (assets/catalog), read by backend/catalog.py: without it
# the price list and every quote fail. Each company's own prices are in the data folder.
if [ -d "$SRC/assets" ]; then
  rm -rf "$APP/assets" && cp -r "$SRC/assets" "$APP/assets" && chmod -R a+rX "$APP/assets"
else
  echo "Warning: no assets folder in the bundle, so quotes will have no prices. Make the bundle again." >&2
fi

if [ ! -f "$ENV_FILE" ]; then
  cat > "$ENV_FILE" <<EOF
# Settings for Static Trace. Edit with: sudo nano $ENV_FILE
# then restart with: sudo systemctl restart visualizer
VISUALIZE_DATA_DIR=$DATA
VISUALIZE_PROJECTS_DIR=$DATA/visualizer
STATIC_TRACE_DATA_DIR=$DATA/office
CATALOG_STORE_DIR=$DATA/catalog
STATIC_TRACE_LOGIN=everything
VIZ_SECURE_COOKIE=1
# Picture engines: paste a key after the = sign to turn one on.
OPENAI_API_KEY=
GEMINI_API_KEY=
EOF
fi
# A server set up before the whole system went online: add what it needs now.
for setting in "STATIC_TRACE_DATA_DIR=$DATA/office" "CATALOG_STORE_DIR=$DATA/catalog" "STATIC_TRACE_LOGIN=everything"; do
  grep -q "^${setting%%=*}=" "$ENV_FILE" || echo "$setting" >> "$ENV_FILE"
done
chmod 600 "$ENV_FILE"
chown -R viz:viz "$APP" "$DATA"
chmod 700 "$DATA"

# viz-admin: the account tool with the server's settings loaded.
cat > /usr/local/bin/viz-admin <<EOF
#!/bin/sh
set -a; . $ENV_FILE; set +a
cd $APP/backend && exec sudo -E -u viz $APP/venv/bin/python visualize_admin.py "\$@"
EOF
chmod 755 /usr/local/bin/viz-admin

cp "$SRC/deploy/visualizer.service" /etc/systemd/system/visualizer.service
sed "s/{DOMAIN}/$DOMAIN/" "$SRC/deploy/Caddyfile" > /etc/caddy/Caddyfile

echo "==> Firewall: only SSH and web open"
ufw allow OpenSSH >/dev/null && ufw allow 80/tcp >/dev/null && ufw allow 443/tcp >/dev/null
ufw --force enable >/dev/null

# Nightly copy of logins, clients, quotes and price lists, last 14 kept.
cat > /etc/cron.daily/visualizer-backup <<EOF
#!/bin/sh
mkdir -p /var/backups/visualizer
tar -czf /var/backups/visualizer/data-\$(date +%F).tgz -C $DATA .
find /var/backups/visualizer -name 'data-*.tgz' -mtime +14 -delete
EOF
chmod 755 /etc/cron.daily/visualizer-backup

systemctl daemon-reload
systemctl enable -q visualizer caddy
systemctl restart visualizer caddy
trap - ERR

echo "==> Checking it started"
for _ in $(seq 1 30); do
  curl -fsS http://127.0.0.1:8000/health >/dev/null 2>&1 && break
  sleep 1
done
if curl -fsS http://127.0.0.1:8000/health >/dev/null 2>&1; then
  echo
  echo "Done. Open https://$DOMAIN"
  echo "(The first visit can take a minute while the HTTPS certificate is made.)"
  echo
  echo "Next: make the first company and login:"
  echo "  sudo viz-admin add-company <id> \"<Company name>\" --quota 100"
  echo "  sudo viz-admin add-user <id> <email> --name \"<Name>\" --admin"
else
  echo "The app did not start. See: sudo journalctl -u visualizer -n 50"
  exit 1
fi
