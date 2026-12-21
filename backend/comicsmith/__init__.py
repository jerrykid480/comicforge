"""ComicSmith backend package."""

import os

# Docker builds set this from the Git release tag or development package version.
# Keep a useful value for local source checkouts that do not set the environment.
__version__ = os.environ.get("COMICSMITH_VERSION", "1.1.0-dev").strip() or "1.1.0-dev"
