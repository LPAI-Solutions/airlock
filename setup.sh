#!/usr/bin/env bash
# One-time setup for a fresh clone: local venv (.venv) with the pinned packages,
# and .env from .env.example if there is none yet. Installs nothing system-wide.
#   ./setup.sh            uses uv if present, else python3 -m venv + pip
#   ./setup.sh --dev      also installs pytest and httpx for the test suite
set -euo pipefail
cd "$(dirname "$0")"

DEV=0
for arg in "$@"; do
  case "$arg" in
    --dev) DEV=1 ;;
    -h|--help) sed -n 2,5p "$0"; exit 0 ;;
    *) echo "unknown option: $arg" >&2; exit 5 ;;
  esac
done

PKGS=(-r requirements.txt)
[[ $DEV -eq 1 ]] && PKGS+=(pytest httpx)

if command -v uv >/dev/null 2>&1; then
  [[ -x .venv/bin/python ]] || uv venv .venv
  uv pip install --python .venv/bin/python "${PKGS[@]}"
else
  [[ -x .venv/bin/python ]] || python3 -m venv .venv
  .venv/bin/pip install "${PKGS[@]}"
fi

if [[ ! -f .env ]]; then
  cp .env.example .env
  chmod 600 .env
  echo "created .env from .env.example (no keys yet: cloud and voice show a visible 'not configured')"
fi
echo "setup done. start with: ./start.sh"
