#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
ROOT=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd -P)
PROFILE="$ROOT/sandbox/codex-workspace.sb"

if [ "$#" -eq 0 ]; then
  set -- /bin/zsh -f
fi

exec /usr/bin/sandbox-exec \
  -f "$PROFILE" \
  -D "WORKSPACE=$ROOT" \
  "$@"
