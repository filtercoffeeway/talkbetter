#!/usr/bin/env bash
# Deploy TalkBetter to a Pi from your laptop, in one go.
#
#   ./deploy/pi/deploy.sh            # deploys to the ssh host "echo"
#   ./deploy/pi/deploy.sh mypi       # any other ssh host / alias
#
#   Step 1  pull the latest main here, copy it to the Pi, run install.sh there
#   Step 2  you type the API keys into /etc/talkbetter/env (nano opens on the Pi)
#   Step 3  restart the service, check it is healthy, show the HTTPS address
#
# Rerun it for every update. On updates, answer "n" at step 2 to keep your keys.
# Needs: ssh access to the Pi with sudo there. The Pi does not need GitHub access.
# Written for the macOS default bash 3.2, so no bash 4 features.
set -euo pipefail

HOST="${1:-echo}"
REPO="$(cd "$(dirname "$0")/../.." && pwd)"

say() { printf '\n\033[1m==> %s\033[0m\n' "$*"; }

say "Step 1/3  Update code and install on $HOST"
cd "$REPO"
if [[ -n "$(git status --porcelain)" ]]; then
  echo "Local changes in $REPO; commit or stash them first."; exit 1
fi
git checkout -q main
git pull -q --ff-only
echo "    main @ $(git log -1 --format='%h %s')"

ssh "$HOST" true || { echo "Cannot ssh to $HOST."; exit 1; }
rsync -az --delete \
  --exclude .git --exclude backend/.venv --exclude backend/.env \
  --exclude frontend/node_modules --exclude frontend/dist --exclude data/ \
  "$REPO/" "$HOST:talkbetter/"
git rev-parse HEAD | ssh "$HOST" 'cat > talkbetter/REVISION'
# If install.sh fails, still go on to the keys: step 3 re-checks health and shows the logs.
ssh -t "$HOST" "cd ~/talkbetter && sudo ./deploy/pi/install.sh" || echo "    (installer reported a problem; continuing to the keys step)"

say "Step 2/3  API keys"
echo "    Opens /etc/talkbetter/env on $HOST in nano. Set, one per line, no comments after values:"
echo "      GROQ_API_KEY=gsk_...   ANTHROPIC_API_KEY=sk-ant-..."
echo "      AZURE_SPEECH_KEY=...   AZURE_SPEECH_REGION=eastus"
echo "    Save: Ctrl+O, Enter. Exit: Ctrl+X."
printf '    Edit keys now? [Y/n] '
read -r answer
case "$answer" in
  [nN]*) echo "    Keeping the existing keys." ;;
  *)     ssh -t "$HOST" 'sudo nano /etc/talkbetter/env' ;;
esac

say "Step 3/3  Restart and check"
# Sent as the command (not on stdin) so ssh -t gives sudo a terminal.
REMOTE_SCRIPT="$(cat <<'REMOTE'
set -u
sudo systemctl restart talkbetter
PORT="$(sudo grep -E '^APP_PORT=' /etc/talkbetter/env | cut -d= -f2 | tr -d ' ')"
PORT="${PORT:-8300}"
ok=0
for _ in $(seq 1 20); do
  if curl -fsS "http://127.0.0.1:$PORT/api/health" >/dev/null 2>&1; then ok=1; break; fi
  sleep 1
done
if [ "$ok" -ne 1 ]; then
  echo "    Service is not healthy. Last log lines:"
  sudo journalctl -u talkbetter -n 30 --no-pager
  exit 1
fi
echo "    Service healthy on 127.0.0.1:$PORT"
sudo journalctl -u talkbetter -n 30 --no-pager | grep -E "Phase [123]" | tail -3 | sed 's/^.*\(Phase\)/    \1/'
if command -v tailscale >/dev/null 2>&1; then
  if ! sudo tailscale serve status 2>/dev/null | grep -q "127.0.0.1:$PORT"; then
    sudo timeout 120 tailscale serve --bg "$PORT" || {
      echo "    'tailscale serve' did not finish: open the link above (or enable HTTPS"
      echo "    certificates in the Tailscale admin console, DNS page), then rerun."
      exit 0
    }
  fi
  name="$(tailscale status --json | python3 -c 'import json,sys; print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))')"
  echo "    Open https://$name (Tailscale on, allow the microphone)."
fi
REMOTE
)"
ssh -t "$HOST" "$REMOTE_SCRIPT"
echo
echo "Done. Logs: ssh $HOST 'sudo journalctl -u talkbetter -n 50 --no-pager'"
