"""Backend package version metadata."""

import os

# Build metadata is deployment identity, not product identity.
__version__ = os.environ.get("APP_BUILD_VERSION", "1.1.0-dev").strip() or "1.1.0-dev"
