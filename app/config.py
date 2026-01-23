"""
Application Configuration
"""

import os
from pathlib import Path


class Config:
    """Base configuration."""

    SECRET_KEY = os.environ.get("SECRET_KEY", os.urandom(24).hex())
    BASE_DIR = Path(__file__).parent.parent
    DOWNLOADS_DIR = BASE_DIR / "downloads"
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max request size
    PORT = int(os.environ.get("PORT", 5001))
    DEBUG = os.environ.get("DEBUG", "false").lower() == "true"

    # Download settings
    DOWNLOAD_CHUNK_SIZE = 8192
    SESSION_TIMEOUT_HOURS = 24
