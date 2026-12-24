#!/bin/sh
set -eu

PUID="${PUID:-99}"
PGID="${PGID:-100}"
UMASK="${UMASK:-002}"
DATA_MOUNT="/config"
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

# Persistent state must live beneath the explicitly mapped /config directory.
# Refuse to silently create databases or settings in the container layer.
case "$DATA_DIR" in
  "$DATA_MOUNT"/*) ;;
  *) echo "ARCHIVE_MANAGER_DATA_DIR must be inside $DATA_MOUNT." >&2; exit 1 ;;
esac
case "$DATA_DIR" in
  *"/../"*|*/..|*"/./"*|*/.) echo "ARCHIVE_MANAGER_DATA_DIR must not contain relative path segments." >&2; exit 1 ;;
esac
if [ -L "$DATA_MOUNT" ] || [ -L "$DATA_DIR" ]; then
  echo "The application data mount and directory must not be symbolic links." >&2
  exit 1
fi
if ! awk -v mount="$DATA_MOUNT" '$5 == mount { found=1 } END { exit !found }' /proc/self/mountinfo; then
  echo "Persistent application data mount is missing at $DATA_MOUNT. Map your host appdata directory there before starting ComicForge." >&2
  exit 1
fi

# Repair ownership only inside the private application data directory.
if [ -L "$DATA_DIR" ]; then
  echo "ARCHIVE_MANAGER_DATA_DIR must not be a symbolic link." >&2
  exit 1
fi
mkdir -p "$DATA_DIR"
chown -R "$PUID:$PGID" "$DATA_DIR"

umask "$UMASK"
exec gosu "$PUID:$PGID" "$@"
