"""
Download Manager
Orchestrates the download process with progress tracking.
"""

import threading
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from queue import Queue
from typing import Callable, Dict, Generator, Optional
import uuid

from .kindercare_client import KinderCareClient
from .media_processor import MediaProcessor


@dataclass
class ProgressUpdate:
    """Represents a progress update during download."""
    status: str  # 'scanning', 'downloading', 'processing', 'packaging', 'complete', 'error', 'cancelled'
    current: int = 0
    total: int = 0
    filename: str = ""
    message: str = ""
    error: Optional[str] = None
    download_url: Optional[str] = None


@dataclass
class DownloadJob:
    """Represents an active download job."""
    session_id: str
    client: KinderCareClient
    output_dir: Path
    add_caption: bool = False
    max_items: int = 0  # 0 means no limit
    progress_queue: Queue = field(default_factory=Queue)
    cancel_event: threading.Event = field(default_factory=threading.Event)
    status: str = "pending"
    thread: Optional[threading.Thread] = None


class DownloadManager:
    """Manages download jobs and orchestrates the download process."""

    _jobs: Dict[str, DownloadJob] = {}

    @classmethod
    def create_job(
        cls,
        session_cookie: str,
        child_id: str,
        downloads_base_dir: Path,
        add_caption: bool = False,
        max_items: int = 0
    ) -> str:
        """
        Create a new download job.

        Args:
            session_cookie: KinderCare session cookie
            child_id: Child's account ID
            downloads_base_dir: Base directory for downloads (job folder will be created inside)
            add_caption: Whether to add captions to images
            max_items: Maximum number of items to download (0 = no limit)

        Returns:
            Session ID for the job
        """
        session_id = str(uuid.uuid4())
        client = KinderCareClient(session_cookie, child_id)

        # Create output directory using session_id
        output_dir = downloads_base_dir / session_id
        output_dir.mkdir(parents=True, exist_ok=True)

        job = DownloadJob(
            session_id=session_id,
            client=client,
            output_dir=output_dir,
            add_caption=add_caption,
            max_items=max_items
        )
        cls._jobs[session_id] = job
        return session_id

    @classmethod
    def start_job(cls, session_id: str) -> bool:
        """
        Start a download job in a background thread.

        Args:
            session_id: The job's session ID

        Returns:
            True if started, False if job not found
        """
        job = cls._jobs.get(session_id)
        if not job:
            return False

        job.status = "running"
        job.thread = threading.Thread(
            target=cls._run_job,
            args=(job,),
            daemon=True
        )
        job.thread.start()
        return True

    @classmethod
    def _run_job(cls, job: DownloadJob) -> None:
        """Execute the download job."""
        try:
            # Phase 1: Scan for activities
            job.progress_queue.put(ProgressUpdate(
                status="scanning",
                message="Scanning for media..."
            ))

            activities = []
            scan_count = 0
            limit_msg = f" (limit: {job.max_items})" if job.max_items > 0 else ""

            for activity in job.client.iter_activities():
                if job.cancel_event.is_set():
                    job.progress_queue.put(ProgressUpdate(
                        status="cancelled",
                        message="Download cancelled by user"
                    ))
                    return

                activities.append(activity)
                scan_count += 1

                # Send progress update every 20 items during scanning
                if scan_count % 20 == 0:
                    job.progress_queue.put(ProgressUpdate(
                        status="scanning",
                        current=scan_count,
                        message=f"Scanning... found {scan_count} items{limit_msg}"
                    ))

                # Stop if we've reached the limit
                if job.max_items > 0 and scan_count >= job.max_items:
                    job.progress_queue.put(ProgressUpdate(
                        status="scanning",
                        current=scan_count,
                        message=f"Reached limit of {job.max_items} items"
                    ))
                    break

            total = len(activities)
            if total == 0:
                job.progress_queue.put(ProgressUpdate(
                    status="complete",
                    message="No media found to download"
                ))
                return

            job.progress_queue.put(ProgressUpdate(
                status="downloading",
                current=0,
                total=total,
                message=f"Found {total} media items"
            ))

            # Phase 2: Download each item
            for i, activity in enumerate(activities):
                if job.cancel_event.is_set():
                    job.progress_queue.put(ProgressUpdate(
                        status="cancelled",
                        message="Download cancelled by user"
                    ))
                    return

                media_info = MediaProcessor.get_media_info(activity)
                if not media_info["url"]:
                    continue

                job.progress_queue.put(ProgressUpdate(
                    status="downloading",
                    current=i + 1,
                    total=total,
                    filename=media_info["filename"],
                    message=f"Downloading {media_info['filename']}"
                ))

                cls._download_single_media(job, media_info)

            # Phase 3: Create ZIP file
            job.progress_queue.put(ProgressUpdate(
                status="packaging",
                message="Creating ZIP file..."
            ))

            zip_path = job.output_dir.parent / f"{job.session_id}.zip"
            cls._create_zip(job.output_dir, zip_path)

            # Complete
            job.status = "complete"
            job.progress_queue.put(ProgressUpdate(
                status="complete",
                current=total,
                total=total,
                message=f"Downloaded {total} media items",
                download_url=f"/download/{job.session_id}"
            ))

        except Exception as e:
            job.status = "error"
            job.progress_queue.put(ProgressUpdate(
                status="error",
                error=str(e),
                message=f"Download failed: {str(e)}"
            ))

    @classmethod
    def _download_single_media(cls, job: DownloadJob, media_info: dict) -> bool:
        """Download and process a single media item."""
        try:
            if media_info["is_video"]:
                return cls._download_video(job, media_info)
            else:
                return cls._download_image(job, media_info)
        except Exception:
            return False

    @classmethod
    def _download_image(cls, job: DownloadJob, media_info: dict) -> bool:
        """Download and process an image."""
        content = job.client.download_media(media_info["url"])
        if not content:
            return False

        file_path = job.output_dir / media_info["filename"]
        with open(file_path, "wb") as f:
            f.write(content)

        # Add EXIF metadata
        MediaProcessor.add_exif_metadata(
            file_path,
            media_info["title"],
            media_info["description"]
        )

        # Add caption if requested
        if job.add_caption:
            caption = f"{media_info['title']} - {media_info['description']}"
            MediaProcessor.add_caption_to_image(file_path, caption)

        return True

    @classmethod
    def _download_video(cls, job: DownloadJob, media_info: dict) -> bool:
        """Download and process a video."""
        content = job.client.download_media(media_info["url"])
        if not content:
            return False

        url = media_info["url"]
        final_path = job.output_dir / media_info["filename"]

        # If URL already points to mp4, save directly
        if url and ("_mp4.mp4" in url or url.endswith(".mp4")):
            with open(final_path, "wb") as f:
                f.write(content)
            return True

        # Otherwise, save as temp file and convert
        temp_path = job.output_dir / f"{media_info['timestamp']}_temp.mov"

        with open(temp_path, "wb") as f:
            f.write(content)

        # Convert to mp4
        success = MediaProcessor.convert_video_to_mp4(
            temp_path,
            final_path,
            media_info["title"],
            media_info["description"]
        )

        # Clean up temp file
        if temp_path.exists():
            temp_path.unlink()

        return success

    @classmethod
    def _create_zip(cls, source_dir: Path, output_path: Path) -> None:
        """Create a ZIP file from all media in the source directory."""
        with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for file_path in source_dir.iterdir():
                if file_path.is_file() and not file_path.name.endswith("_temp.mov"):
                    zf.write(file_path, file_path.name)

    @classmethod
    def get_job(cls, session_id: str) -> Optional[DownloadJob]:
        """Get a job by session ID."""
        return cls._jobs.get(session_id)

    @classmethod
    def cancel_job(cls, session_id: str) -> bool:
        """Cancel a running job."""
        job = cls._jobs.get(session_id)
        if job:
            job.cancel_event.set()
            return True
        return False

    @classmethod
    def get_progress_generator(cls, session_id: str) -> Generator[ProgressUpdate, None, None]:
        """
        Generator that yields progress updates for a job.

        Args:
            session_id: The job's session ID

        Yields:
            ProgressUpdate objects
        """
        job = cls._jobs.get(session_id)
        if not job:
            yield ProgressUpdate(status="error", error="Job not found")
            return

        while True:
            try:
                update = job.progress_queue.get(timeout=30)
                yield update
                if update.status in ("complete", "error", "cancelled"):
                    break
            except Exception:
                # Timeout or other error
                if job.status in ("complete", "error"):
                    break
                yield ProgressUpdate(
                    status="waiting",
                    message="Waiting for updates..."
                )

    @classmethod
    def cleanup_job(cls, session_id: str) -> None:
        """Remove a job and its files."""
        job = cls._jobs.pop(session_id, None)
        if job and job.output_dir.exists():
            import shutil
            shutil.rmtree(job.output_dir, ignore_errors=True)

        # Also remove ZIP file
        zip_path = Path(f"downloads/{session_id}.zip")
        if zip_path.exists():
            zip_path.unlink()

    @classmethod
    def get_zip_path(cls, session_id: str) -> Optional[Path]:
        """Get the path to a job's ZIP file."""
        job = cls._jobs.get(session_id)
        if job:
            zip_path = job.output_dir.parent / f"{session_id}.zip"
            if zip_path.exists():
                return zip_path
        return None
