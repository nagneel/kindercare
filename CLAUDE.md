# CLAUDE.md — AI Assistant Guide for KinderCare Sync

## Project Overview

KinderCare Sync is a Python/Flask web application for downloading photos and videos from the KinderCare/Himama classroom platform. It provides a browser-based UI with real-time progress tracking via Server-Sent Events.

## Repository Structure

```
kindercare/
├── run.py                     # Flask app entry point (starts web server on port 5001)
├── requirements.txt           # Python dependencies
├── README.md                  # User-facing documentation
├── .gitignore
│
└── app/                       # Flask application package
    ├── __init__.py            # App factory (create_app)
    ├── config.py              # Configuration (paths, limits, env vars)
    ├── routes/
    │   ├── main.py            # UI routes (serves index.html)
    │   └── api.py             # REST API endpoints (/api/*)
    ├── services/
    │   ├── kindercare_client.py   # KinderCare API client (auth, pagination)
    │   ├── download_manager.py    # Download orchestration (threading, jobs)
    │   └── media_processor.py     # Image/video processing (EXIF, captions, ffmpeg)
    ├── templates/
    │   └── index.html         # Single-page Jinja2 template
    └── static/
        ├── css/style.css      # Application styles
        └── js/app.js          # Frontend SPA logic (KinderCareSync class)
```

## Architecture

**Backend:** Flask with factory pattern (`create_app`), blueprint-based routing, and a service layer.

```
routes/ (HTTP handlers) → services/ (business logic)
  ├── kindercare_client.py    API communication with KinderCare
  ├── download_manager.py     Job orchestration, threading, progress queues
  └── media_processor.py      File I/O, EXIF metadata, ffmpeg calls
```

**Frontend:** Single-page app driven by `KinderCareSync` JS class. Uses Server-Sent Events (SSE) for real-time download progress.

**API Endpoints:**

| Method | Endpoint                    | Purpose                          |
|--------|-----------------------------|----------------------------------|
| POST   | `/api/validate`             | Validate cookie + child_id       |
| POST   | `/api/start-sync`           | Start a download job             |
| GET    | `/api/progress/:session_id` | SSE stream for real-time updates |
| POST   | `/api/cancel/:session_id`   | Cancel a running job             |
| GET    | `/api/status/:session_id`   | Check job status                 |
| GET    | `/download/:session_id`     | Download completed ZIP           |
| GET    | `/api/check-ffmpeg`         | Check ffmpeg availability        |

## Running the App

```bash
pip install -r requirements.txt
python run.py
# Opens browser to http://127.0.0.1:5001
```

## Dependencies

**Python packages** (in `requirements.txt`):
- `Flask` — Web framework
- `requests` — HTTP client for KinderCare API
- `Pillow` — Image processing (resize, caption overlay)
- `piexif` — EXIF metadata embedding

**System-level (optional):**
- `ffmpeg` — Video conversion (MOV → MP4)

## Key Conventions

### Python
- Python 3 with type hints, pathlib, and modern stdlib usage
- Flask factory pattern via `create_app()` in `app/__init__.py`
- Blueprints: `main_bp` (UI), `api_bp` (REST API)
- Services contain all business logic; routes are thin HTTP handlers
- Docstrings with `Args`/`Returns` format on service methods
- Configuration via `app/config.py` with environment variable overrides (`PORT`, `DEBUG`, `SECRET_KEY`)

### JavaScript
- ES6 class-based (`KinderCareSync` class in `app/static/js/app.js`)
- EventSource API for SSE progress streaming
- No build step or transpilation — plain JS served directly

### CSS
- Plain CSS with section comments, no preprocessor
- CSS Grid/Flexbox for layout

## Development Notes

- **No test suite exists.** There are no pytest configs, test directories, or test files.
- **No linter/formatter configured.** No black, flake8, pylint, or pre-commit hooks.
- **No CI/CD pipeline.** No GitHub Actions or similar.
- **No Docker setup.** The app runs directly via `python run.py`.

## Important Details

- The web app stores jobs in memory — restarting the server loses all active sessions.
- Downloads go to `app/downloads/<session_id>/` and are served as ZIP files.
- The `downloads/` directory is gitignored.
- The Flask server runs in threaded mode to support concurrent SSE connections.
- Default port is 5001 (override with `PORT` env var).

## Common Tasks

**Adding a new API endpoint:** Create the route in `app/routes/api.py` under the `api_bp` blueprint, delegate logic to a service in `app/services/`.

**Modifying media processing:** Edit `app/services/media_processor.py` for image/video handling changes (EXIF, captions, format conversion).

**Changing the KinderCare API integration:** Edit `app/services/kindercare_client.py` — handles authentication, pagination, and data fetching from the upstream API.

**Updating the UI:** Edit `app/templates/index.html` for structure, `app/static/css/style.css` for styles, and `app/static/js/app.js` for behavior.
