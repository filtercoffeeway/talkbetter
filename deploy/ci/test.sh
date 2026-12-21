#!/usr/bin/env bash
# Backend tests for CI: the deploy pipeline on the PiFleet runner (delta) and the pull-request check on GitHub.
# The venv is kept between runs, one per requirements.txt, so an unchanged run is just pytest.
set -euo pipefail
cd "$(dirname "$0")/../../backend"
hash=$(sha256sum requirements.txt | cut -c1-16)
cache=${TALKBETTER_CI_CACHE:-$HOME/.cache/talkbetter-ci}
venv=$cache/venv-$hash
if [ ! -e "$venv/.complete" ]; then
  rm -rf "$venv"
  python3 -m venv "$venv"
  "$venv/bin/pip" install -q --upgrade pip
  "$venv/bin/pip" install -q -r requirements.txt
  touch "$venv/.complete"
fi
find "$cache" -mindepth 1 -maxdepth 1 -name 'venv-*' ! -name "venv-$hash" -exec rm -rf {} +
"$venv/bin/python" -m pytest -q
