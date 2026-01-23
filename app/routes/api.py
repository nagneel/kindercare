"""
API Routes
Handles validation, sync operations, and downloads.
"""

import json
from pathlib import Path

from flask import Blueprint, Response, current_app, jsonify, request, send_file

from ..services.kindercare_client import KinderCareClient
from ..services.download_manager import DownloadManager
from ..services.media_processor import MediaProcessor

api_bp = Blueprint("api", __name__)


@api_bp.route("/api/validate", methods=["POST"])
def validate_credentials():
    """
    Validate the session cookie and child ID.

    Request Body: {"cookie": "...", "child_id": "..."}
    Response: {"valid": true/false, "message": "...", "error": "..."}
    """
    data = request.get_json()

    if not data:
        return jsonify({
            "valid": False,
            "error": "missing_data",
            "message": "No data provided"
        }), 400

    cookie = data.get("cookie", "").strip()
    child_id = data.get("child_id", "").strip()

    if not cookie:
        return jsonify({
            "valid": False,
            "error": "missing_cookie",
            "message": "Session cookie is required"
        }), 400

    if not child_id:
        return jsonify({
            "valid": False,
            "error": "missing_child_id",
            "message": "Child ID is required"
        }), 400

    # Validate credentials
    client = KinderCareClient(cookie, child_id)
    valid, error_code, message = client.validate_credentials()

    return jsonify({
        "valid": valid,
        "error": error_code,
        "message": message
    })


@api_bp.route("/api/start-sync", methods=["POST"])
def start_sync():
    """
    Start a download job.

    Request Body: {
        "cookie": "...",
        "child_id": "...",
        "add_caption": false
    }
    Response: {"session_id": "uuid"}
    """
    data = request.get_json()

    if not data:
        return jsonify({"error": "No data provided"}), 400

    cookie = data.get("cookie", "").strip()
    child_id = data.get("child_id", "").strip()
    add_caption = data.get("add_caption", False)
    max_items = data.get("max_items", 100)  # Default to 100 items

    if not cookie or not child_id:
        return jsonify({"error": "Cookie and child ID are required"}), 400

    # Create the job (output directory will be created inside downloads_dir)
    downloads_dir = Path(current_app.config["DOWNLOADS_DIR"])

    session_id = DownloadManager.create_job(
        session_cookie=cookie,
        child_id=child_id,
        downloads_base_dir=downloads_dir,
        add_caption=add_caption,
        max_items=max_items
    )

    # Start the job
    DownloadManager.start_job(session_id)

    return jsonify({"session_id": session_id})


@api_bp.route("/api/progress/<session_id>")
def progress_stream(session_id):
    """
    SSE endpoint for real-time progress updates.

    Events:
      - progress: {"current": 5, "total": 100, "filename": "...", "percent": 5}
      - complete: {"download_url": "/download/uuid"}
      - error: {"message": "..."}
    """
    def generate():
        for update in DownloadManager.get_progress_generator(session_id):
            data = {
                "status": update.status,
                "current": update.current,
                "total": update.total,
                "filename": update.filename,
                "message": update.message,
                "percent": round((update.current / update.total * 100) if update.total > 0 else 0),
            }

            if update.error:
                data["error"] = update.error
            if update.download_url:
                data["download_url"] = update.download_url

            yield f"data: {json.dumps(data)}\n\n"

            if update.status in ("complete", "error", "cancelled"):
                break

    return Response(
        generate(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no"
        }
    )


@api_bp.route("/api/cancel/<session_id>", methods=["POST"])
def cancel_sync(session_id):
    """Cancel an ongoing download."""
    success = DownloadManager.cancel_job(session_id)
    return jsonify({"success": success})


@api_bp.route("/api/status/<session_id>")
def get_status(session_id):
    """Get the current status of a download job."""
    job = DownloadManager.get_job(session_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404

    return jsonify({
        "session_id": session_id,
        "status": job.status
    })


@api_bp.route("/download/<session_id>")
def download_zip(session_id):
    """Download the completed ZIP file."""
    zip_path = DownloadManager.get_zip_path(session_id)

    if not zip_path or not zip_path.exists():
        return jsonify({"error": "Download not found"}), 404

    return send_file(
        zip_path,
        as_attachment=True,
        download_name=f"kindercare_photos_{session_id[:8]}.zip",
        mimetype="application/zip"
    )


@api_bp.route("/api/check-ffmpeg")
def check_ffmpeg():
    """Check if ffmpeg is available."""
    available = MediaProcessor.check_ffmpeg()
    return jsonify({
        "available": available,
        "message": "ffmpeg is available" if available else "ffmpeg is not installed. Video downloads will fail."
    })
