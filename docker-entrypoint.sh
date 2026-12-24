#!/bin/sh
set -eu

PUID="${PUID:-99}"
PGID="${PGID:-100}"
UMASK="${UMASK:-002}"
DATA_DIR="/config"

case "$PUID" in
  ''|*[!0-9]*) echo "PUID must be a non-negative integer." >&2; exit 1 ;;
esac

case "$PGID" in
  ''|*[!0-9]*) echo "PGID must be a non-negative integer." >&2; exit 1 ;;
esac

case "$UMASK" in
  [0-7][0-7][0-7]|[0-7][0-7][0-7][0-7]) ;;
  *) echo "UMASK must be a three- or four-digit octal value." >&2; exit 1 ;;
esac

# Persistent state must live on the explicitly mapped /config volume.
if [ -L "$DATA_DIR" ]; then
  echo "The application data mount must not be a symbolic link." >&2
  exit 1
fi
if ! awk -v mount="$DATA_DIR" '$5 == mount { found=1 } END { exit !found }' /proc/self/mountinfo; then
  echo "Persistent application data mount is missing at $DATA_DIR. Map your host appdata directory there before starting ComicForge." >&2
  exit 1
fi

# /config is dedicated to this application's persistent data.
mkdir -p "$DATA_DIR"
chown -R "$PUID:$PGID" "$DATA_DIR"

umask "$UMASK"
exec gosu "$PUID:$PGID" "$@"
