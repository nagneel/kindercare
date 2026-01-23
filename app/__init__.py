"""
KinderCare Sync Web Application
Flask application factory.
"""

from flask import Flask
from pathlib import Path

from .config import Config


def create_app(config_class=None):
    """Create and configure the Flask application."""
    app = Flask(__name__)

    # Load configuration
    app.config.from_object(config_class or Config)

    # Ensure downloads directory exists
    downloads_dir = Path(app.config["DOWNLOADS_DIR"])
    downloads_dir.mkdir(exist_ok=True)

    # Register blueprints
    from .routes.main import main_bp
    from .routes.api import api_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(api_bp)

    # Check for ffmpeg on startup
    from .services.media_processor import MediaProcessor
    if not MediaProcessor.check_ffmpeg():
        app.logger.warning(
            "ffmpeg not found - video conversion will fail. "
            "Install ffmpeg: brew install ffmpeg (macOS) or apt install ffmpeg (Linux)"
        )

    return app
