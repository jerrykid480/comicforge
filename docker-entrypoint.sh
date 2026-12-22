#!/bin/sh
set -eu

PUID="${PUID:-99}"
PGID="${PGID:-100}"
UMASK="${UMASK:-002}"
DATA_DIR="${ARCHIVE_MANAGER_DATA_DIR:-/config/archive-manager}"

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

# The application cache may have been created by an older root-running
# container. Repair ownership only inside its private data directory.
if [ -L "$DATA_DIR" ]; then
  echo "ARCHIVE_MANAGER_DATA_DIR must not be a symbolic link." >&2
  exit 1
fi
mkdir -p "$DATA_DIR"
chown -R "$PUID:$PGID" "$DATA_DIR"

umask "$UMASK"
exec gosu "$PUID:$PGID" "$@"
