#!/bin/sh
set -eu

PUID="${PUID:-99}"
PGID="${PGID:-100}"
UMASK="${UMASK:-002}"
DATA_MOUNT="/config"
BRANDING_FILE="/branding.json"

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

if [ ! -r "$BRANDING_FILE" ]; then
  echo "Product branding configuration is missing at $BRANDING_FILE." >&2
  exit 1
fi

# Use the same product-name normalization as the Python storage layer.
DATA_DIRECTORY="$(python3 -c '
import json
import re
import sys

try:
    with open(sys.argv[1], encoding="utf-8") as branding_file:
        branding = json.load(branding_file)
    product_name = branding["product_name"]
    if not isinstance(product_name, str) or not product_name.strip():
        raise ValueError("product_name must be a non-empty string")
    directory = re.sub(r"[^a-z0-9]+", "-", product_name.casefold()).strip("-")
    if not directory:
        raise ValueError("product_name must contain at least one letter or number")
    print(directory)
except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
    print(f"Invalid product branding configuration: {exc}", file=sys.stderr)
    sys.exit(1)
' "$BRANDING_FILE")"
DATA_DIR="$DATA_MOUNT/$DATA_DIRECTORY"

# Persistent state must live on the explicitly mapped /config volume.
if [ -L "$DATA_MOUNT" ] || [ -L "$DATA_DIR" ]; then
  echo "The application data mount and directory must not be symbolic links." >&2
  exit 1
fi
if ! awk -v mount="$DATA_MOUNT" '$5 == mount { found=1 } END { exit !found }' /proc/self/mountinfo; then
  echo "Persistent application data mount is missing at $DATA_MOUNT. Map your host appdata directory there before starting ComicForge." >&2
  exit 1
fi

# Repair ownership only inside the product-specific application data directory.
mkdir -p "$DATA_DIR"
chown -R "$PUID:$PGID" "$DATA_DIR"

umask "$UMASK"
exec gosu "$PUID:$PGID" "$@"
