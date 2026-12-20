#!/usr/bin/env bash
# Install or update TalkBetter on a Raspberry Pi (64-bit Pi OS), from a clone
# of this repo. Rerunnable: run it again after `git pull` to deploy an update.
#
#   git clone https://github.com/filtercoffeeway/talkbetter && cd talkbetter
#   sudo ./deploy/pi/install.sh
#
# Layout (same pattern as the other PiFleet apps):
#   code  /opt/talkbetter          (owned by root, read-only to the service)
#   env   /etc/talkbetter/env      (API keys; root:talkbetter 640, never in git)
#   data  /var/lib/talkbetter/     (SQLite DB + optional recordings)
#   unit  talkbetter.service       (uvicorn on 127.0.0.1:$APP_PORT)
# The web UI is published on the tailnet over HTTPS with `tailscale serve`
# (the browser only allows the microphone on HTTPS pages).
set -euo pipefail

[[ $EUID -eq 0 ]] || { echo "Run with sudo."; exit 1; }
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
APP=/opt/talkbetter
ENV_FILE=/etc/talkbetter/env
DATA=/var/lib/talkbetter
PORT_DEFAULT=8300

echo "==> System packages"
apt-get update -qq
apt-get install -y -qq python3-venv ffmpeg nodejs npm rsync ca-certificates >/dev/null
# Azure's speech SDK needs ALSA's library even for file input (renamed in Debian 13).
apt-get install -y -qq libasound2t64 >/dev/null 2>&1 || apt-get install -y -qq libasound2 >/dev/null

echo "==> User and directories"
id talkbetter >/dev/null 2>&1 || useradd --system --home "$DATA" --shell /usr/sbin/nologin talkbetter
install -d -o talkbetter -g talkbetter -m 750 "$DATA"
install -d -o root -g talkbetter -m 750 /etc/talkbetter

echo "==> Code -> $APP"
rsync -a --delete \
  --exclude .git --exclude 'backend/.venv' --exclude 'backend/.env' \
  --exclude 'frontend/node_modules' --exclude 'frontend/dist' --exclude 'data/' \
  "$REPO/" "$APP/"

echo "==> Python packages"
[[ -d $APP/backend/.venv ]] || python3 -m venv "$APP/backend/.venv"
"$APP/backend/.venv/bin/pip" install -q --upgrade pip
"$APP/backend/.venv/bin/pip" install -q -r "$APP/backend/requirements.txt"

echo "==> Web UI build"
(cd "$APP/frontend" && npm ci --no-audit --no-fund --loglevel=error && npm run build --silent)

echo "==> Env file"
if [[ ! -f $ENV_FILE ]]; then
  sed -e "s/^APP_PORT=.*/APP_PORT=$PORT_DEFAULT/" "$APP/backend/.env.example" > "$ENV_FILE"
  chown root:talkbetter "$ENV_FILE"; chmod 640 "$ENV_FILE"
  echo "    Created $ENV_FILE. Add GROQ_API_KEY, ANTHROPIC_API_KEY and AZURE_SPEECH_KEY/REGION,"
  echo "    then: sudo systemctl restart talkbetter"
fi
PORT="$(grep -E '^APP_PORT=' "$ENV_FILE" | cut -d= -f2 | tr -d ' ' || true)"
PORT="${PORT:-$PORT_DEFAULT}"

echo "==> Service"
install -m 644 "$APP/deploy/pi/talkbetter.service" /etc/systemd/system/talkbetter.service
systemctl daemon-reload
systemctl enable -q talkbetter
systemctl restart talkbetter

echo "==> Health check"
for _ in $(seq 1 20); do
  if curl -fsS "http://127.0.0.1:$PORT/api/health" >/dev/null 2>&1; then ok=1; break; fi
  sleep 1
done
if [[ ${ok:-0} -ne 1 ]]; then
  echo "    Not healthy. Logs: journalctl -u talkbetter -n 50"; exit 1
fi
journalctl -u talkbetter -n 20 --no-pager | grep -E "Phase [123]" || true

echo "==> HTTPS on the tailnet"
if command -v tailscale >/dev/null 2>&1; then
  if tailscale serve --bg "$PORT" >/dev/null 2>&1; then
    name="$(tailscale status --json | python3 -c 'import json,sys; print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))')"
    echo "    Open https://$name on any device on your tailnet."
  else
    echo "    'tailscale serve' failed. Enable HTTPS certificates in the Tailscale admin"
    echo "    console (DNS page), then run: sudo tailscale serve --bg $PORT"
  fi
else
  echo "    Tailscale not installed; the app is only on http://127.0.0.1:$PORT"
fi
echo "Done."
