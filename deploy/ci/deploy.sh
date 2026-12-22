#!/usr/bin/env bash
# Ship this checkout to the Pi through the PiFleet deploy gate. The pipeline's deploy step (.github/workflows/
# deploy.yml); from a workstation whose key the gate knows it works the same: deploy/ci/deploy.sh pifleet-deploy@echo
#
#   1  copy the tree into the gate's write-only staging dir (talkbetter/)
#   2  talkbetter-host backup, install <sha> (venv + web UI, as the app user), restart (health-checked)
#
# The gate allows only those, so nothing here can touch the unit, the API keys or anything else as root:
# that is PiFleet's deploy-gate/install.sh, run by hand. First install and key edits: deploy/pi/deploy.sh.
set -euo pipefail
TARGET=${1:?usage: deploy.sh <ssh target, e.g. echo or pifleet-deploy@echo> [sha]}
cd "$(dirname "$0")/../.."
SHA=${2:-$(git rev-parse HEAD)}
[ $# -ge 2 ] || [ -z "$(git status --porcelain)" ] || SHA=$SHA-dirty

say() { printf '==> %s\n' "$*"; }
gate() { ssh -o BatchMode=yes "$TARGET" talkbetter-host "$@"; }

say "live on $TARGET: $(gate revision)"
say "staging ${SHA:0:7}"
rsync -rtz --delete \
  --exclude /.git --exclude /.github --exclude /data --exclude /backend/.venv --exclude /backend/.env \
  --exclude /frontend/node_modules --exclude /frontend/dist --exclude __pycache__ --exclude .pytest_cache \
  ./ "$TARGET:talkbetter/"
say "backup";  gate backup
say "install"; gate install "$SHA"
say "restart"; gate restart
say "live on $TARGET: $(gate revision)"
