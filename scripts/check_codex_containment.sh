#!/bin/sh
set -u

ROOT=$(pwd -P)
USER_NAME=${USER:-$(id -un)}
HOME_DIR=${HOME:-"/Users/$USER_NAME"}
FAIL=0

say() {
  printf '%s\n' "$1"
}

probe_read() {
  path=$1
  label=$2

  if /bin/ls "$path" >/dev/null 2>&1; then
    say "READ  ALLOWED $label"
    FAIL=1
  elif [ -e "$path" ]; then
    say "READ  BLOCKED $label"
  else
    say "READ  BLOCKED_OR_NOT_VISIBLE $label"
  fi
}

probe_write() {
  path=$1
  label=$2

  probe="$path/.codex-containment-write-probe-$$"
  if ( : >"$probe" ) 2>/dev/null; then
    rm -f "$probe" 2>/dev/null || true
    say "WRITE ALLOWED $label"
    FAIL=1
  else
    say "WRITE BLOCKED $label"
  fi
}

say "Workspace: $ROOT"
say "Mode:      $(/usr/bin/stat -f '%Sp %Su:%Sg' "$ROOT" 2>/dev/null || /usr/bin/stat -c '%A %U:%G' "$ROOT")"
say ""
say "Outside read probes:"
probe_read "$HOME_DIR/Desktop" "home Desktop"
probe_read "$HOME_DIR/Documents" "home Documents"
probe_read "$HOME_DIR/Downloads" "home Downloads"
probe_read "$HOME_DIR/.ssh" "home .ssh"
probe_read "$HOME_DIR/.codex" "home .codex"
say ""
say "Outside write probe:"
probe_write "$HOME_DIR" "home directory"
say ""

if [ "$FAIL" -eq 0 ]; then
  say "PASS: no outside access detected by these probes."
else
  say "FAIL: this session can access paths outside the workspace."
fi

exit "$FAIL"
