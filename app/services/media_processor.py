"""
Media Processor
Handles image and video processing operations.
"""

import shutil
import subprocess
from pathlib import Path
from typing import Optional

import piexif
from PIL import Image, ImageDraw, ImageFont


class MediaProcessor:
    """Handles processing of downloaded media files."""

    @staticmethod
    def check_ffmpeg() -> bool:
        """Check if ffmpeg is available."""
        return shutil.which("ffmpeg") is not None

    @staticmethod
    def get_safe_filename_timestamp(iso_timestamp: str) -> str:
        """
        Convert an ISO 8601 timestamp to a safe filename component.

        Args:
            iso_timestamp: ISO 8601 formatted timestamp

        Returns:
            Filename-safe timestamp string (YYYYMMDD_HHMMSS)
        """
        if not iso_timestamp:
            return "nodate"
        # Keep only digits from the timestamp
        digits = "".join(filter(str.isdigit, iso_timestamp))
        if len(digits) < 14:
            return "nodate"
        y, m, d, H, M, S = digits[0:4], digits[4:6], digits[6:8], digits[8:10], digits[10:12], digits[12:14]
        return f"{y}{m}{d}_{H}{M}{S}"

    @staticmethod
    def clean_metadata_text(text: str) -> str:
        """
        Clean metadata text by removing boilerplate phrases.

        Args:
            text: Raw text from activity

        Returns:
            Cleaned text
        """
        if not text:
            return ""
        return text.replace("Look what I'm doing today!", "").strip()

    @staticmethod
    def add_exif_metadata(image_path: Path, title: str, description: str) -> bool:
        """
        Add EXIF UserComment metadata to a JPEG image.

        Args:
            image_path: Path to the JPEG file
            title: Activity title
            description: Activity description

        Returns:
            True if successful, False otherwise
        """
        try:
            comment = f"{title}\n{description}"
            exif_dict = {
                "Exif": {
                    piexif.ExifIFD.UserComment: piexif.helper.UserComment.dump(
                        comment, encoding="unicode"
                    )
                }
            }
            exif_bytes = piexif.dump(exif_dict)
            piexif.insert(exif_bytes, str(image_path))
            return True
        except Exception:
            return False

    @staticmethod
    def add_caption_to_image(image_path: Path, caption_text: str, font_size: int = 20) -> bool:
        """
        Add a visual caption to the bottom of an image.

        Args:
            image_path: Path to the image file
            caption_text: Text to add as caption
            font_size: Font size for the caption

        Returns:
            True if successful, False otherwise
        """
        try:
            if not caption_text.strip():
                return True

            img = Image.open(image_path)

            # Load a font
            try:
                font = ImageFont.truetype("Arial.ttf", font_size)
            except IOError:
                font = ImageFont.load_default()

            # Create new image with extra space for caption
            caption_area_height = font_size + 10
            new_img = Image.new(
                "RGB",
                (img.width, img.height + caption_area_height),
                color="white"
            )
            new_img.paste(img, (0, 0))

            # Draw the caption
            draw = ImageDraw.Draw(new_img)
            draw.text((5, img.height + 5), caption_text, fill="black", font=font)

            new_img.save(image_path)
            return True
        except Exception:
            return False

    @staticmethod
    def convert_video_to_mp4(
        input_path: Path,
        output_path: Path,
        title: str = "",
        description: str = ""
    ) -> bool:
        """
        Convert a video file to MP4 format with metadata.

        Args:
            input_path: Path to input video file
            output_path: Path for output MP4 file
            title: Video title for metadata
            description: Video description for metadata

        Returns:
            True if successful, False otherwise
        """
        if not MediaProcessor.check_ffmpeg():
            return False

        try:
            comment = f"{title} - {description}" if title or description else ""
            cmd = [
                "ffmpeg", "-i", str(input_path),
                "-metadata", f"comment={comment}",
                "-y", str(output_path)
            ]
            result = subprocess.run(
                cmd,
                check=True,
                capture_output=True,
                timeout=300  # 5 minute timeout for video conversion
            )
            return True
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            return False

    @staticmethod
    def get_media_info(activity: dict) -> dict:
        """
        Extract media information from an activity.

        Args:
            activity: Activity dictionary from API

        Returns:
            Dictionary with media info (url, is_video, title, description, timestamp, id)
        """
        activity_id = str(activity.get("activity_file_id", ""))
        title = MediaProcessor.clean_metadata_text(activity.get("title", ""))
        description = MediaProcessor.clean_metadata_text(activity.get("description", ""))
        created_at = activity.get("created_at", "")

        # Check for image first, then video
        media_url = activity.get("image", {}).get("big", {}).get("url")
        is_video = False

        if not media_url:
            # Try to get mp4 URL first (pre-converted), then fall back to original video
            video_urls = activity.get("video_urls") or {}
            media_url = video_urls.get("mp4")

            if not media_url:
                media_url = activity.get("video", {}).get("url")

            is_video = True if media_url else False

        timestamp = MediaProcessor.get_safe_filename_timestamp(created_at)

        return {
            "id": activity_id,
            "url": media_url,
            "is_video": is_video,
            "title": title,
            "description": description,
            "timestamp": timestamp,
            "filename": f"{timestamp}.mp4" if is_video else f"{timestamp}.jpg"
        }
