#!/bin/sh
set -eu

PUID="${PUID:-99}"
PGID="${PGID:-100}"
UMASK="${UMASK:-002}"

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

umask "$UMASK"
exec gosu "$PUID:$PGID" "$@"
