#!/usr/bin/env python3

"""
KinderCare Classroom Sync Script
Author: Gemini
Date: 2024-01-14
"""

import argparse
import json
import os
import sys
import shutil
import subprocess
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont
import piexif

# --- Configuration ---
API_URL = "https://classroom.kindercare.com/accounts/{child_id}/journal_api?page={page}"
COOKIES_FILENAME = "cookies.txt"
DB_FILENAME = "id.db"

def setup_argument_parser():
    """Sets up the command-line argument parser."""
    parser = argparse.ArgumentParser(description="Download pictures and videos from the Kindercare website.")
    parser.add_argument("-k", "--child-id", required=True, help="Your child's ID from the Kindercare website.")
    parser.add_argument("-c", "--caption", action="store_true", help="Add metadata as a caption to the bottom of pictures.")
    parser.add_argument("-i", "--ignore-db", action="store_true", help="Ignore the local database; re-download all media.")
    return parser

def check_dependencies():
    """Checks for required external command-line tools."""
    if not shutil.which("ffmpeg"):
        print("Error: ffmpeg is not installed or not in your PATH. Please install it.", file=sys.stderr)
        sys.exit(2)
    print("All external dependencies are satisfied.")

def get_safe_filename_timestamp(iso_timestamp):
    """Converts an ISO 8601 timestamp to a safe filename component."""
    if not iso_timestamp:
        return "nodate"
    # Simplistic and robust: just keep the digits
    digits = "".join(filter(str.isdigit, iso_timestamp))
    y, m, d, H, M, S = digits[0:4], digits[4:6], digits[6:8], digits[8:10], digits[10:12], digits[12:14]
    return f"{y}{m}{d}_{H}{M}{S}"

def load_downloaded_ids(db_path):
    """Loads a set of already downloaded media IDs from the database file."""
    if not db_path.is_file():
        return set()
    with open(db_path, "r") as f:
        return {line.strip() for line in f if line.strip()}

def save_downloaded_ids(db_path, ids):
    """Saves the set of downloaded media IDs to the database file."""
    with open(db_path, "w") as f:
        for item_id in sorted(ids):
            f.write(f"{item_id}\n")

def add_caption_to_image(image_path, caption_text, font_size=20):
    """Adds a caption to the bottom of an image."""
    try:
        img = Image.open(image_path)
        
        # Make sure there is text to add
        if not caption_text.strip():
            return

        # Create a drawing context
        draw = ImageDraw.Draw(img)
        
        # Load a font
        try:
            font = ImageFont.truetype("Arial.ttf", font_size)
        except IOError:
            font = ImageFont.load_default()

        # Create a new image with extra space at the bottom for the caption
        caption_area_height = font_size + 10
        new_img = Image.new('RGB', (img.width, img.height + caption_area_height), color='white')
        new_img.paste(img, (0, 0))

        # Draw the caption text
        draw = ImageDraw.Draw(new_img)
        draw.text((5, img.height + 5), caption_text, fill="black", font=font)

        new_img.save(image_path)
        print(f"Added caption to {image_path.name}")

    except Exception as e:
        print(f"Could not add caption to {image_path.name}: {e}", file=sys.stderr)


def download_media(session, activity, out_dir, args):
    """Downloads and processes a single media item."""
    activity_id = str(activity.get("activity_file_id"))
    print(f"Found new media: {activity_id}")

    title = activity.get("title", "").replace("Look what I'm doing today!", "").strip()
    description = activity.get("description", "").replace("Look what I'm doing today!", "").strip()
    created_at = activity.get("created_at", "")
    
    media_url = activity.get("image", {}).get("big", {}).get("url")
    is_video = False
    if not media_url:
        media_url = activity.get("video", {}).get("url")
        is_video = True

    if not media_url:
        print(f"No media URL found for activity {activity_id}", file=sys.stderr)
        return

    timestamp = get_safe_filename_timestamp(created_at)
    
    try:
        response = session.get(media_url, stream=True)
        response.raise_for_status()

        if is_video:
            # Handle Video
            temp_path = out_dir / f"{timestamp}_temp.mov"
            final_path = out_dir / f"{timestamp}.mp4"
            print(f"Downloading video: {final_path.name}...")
            
            with open(temp_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            print(f"Converting video: {temp_path.name} -> {final_path.name}")
            metadata_comment = f"title={title}\ncomment={description}"
            
            subprocess.run([
                "ffmpeg", "-i", str(temp_path),
                "-metadata", f"comment={title} - {description}",
                "-y", str(final_path)
            ], check=True, capture_output=True)

            temp_path.unlink() # Clean up the temporary file

        else:
            # Handle Image
            final_path = out_dir / f"{timestamp}.jpg"
            print(f"Downloading image: {final_path.name}...")
            with open(final_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)

            # Add EXIF data
            try:
                exif_dict = {"Exif": {
                    piexif.ExifIFD.UserComment: piexif.helper.UserComment.dump(f"{title}\n{description}", encoding="unicode")
                }}
                exif_bytes = piexif.dump(exif_dict)
                piexif.insert(exif_bytes, str(final_path))
                print(f"Added EXIF metadata to {final_path.name}")
            except Exception as e:
                print(f"Could not add EXIF data to {final_path.name}: {e}", file=sys.stderr)

            # Add caption if requested
            if args.caption:
                add_caption_to_image(final_path, f"{title} - {description}")

    except requests.exceptions.RequestException as e:
        print(f"Error downloading {media_url}: {e}", file=sys.stderr)
    except subprocess.CalledProcessError as e:
        print(f"Error converting video {timestamp}: {e.stderr.decode()}", file=sys.stderr)
    except Exception as e:
        print(f"An unexpected error occurred while processing {activity_id}: {e}", file=sys.stderr)


def main():
    """Main function to run the sync process."""
    parser = setup_argument_parser()
    args = parser.parse_args()

    check_dependencies()

    script_dir = Path(__file__).parent.resolve()
    cookies_file = script_dir / COOKIES_FILENAME
    out_dir = script_dir / args.child_id
    db_path = out_dir / DB_FILENAME

    out_dir.mkdir(exist_ok=True)

    if not cookies_file.is_file():
        print(f"Error: {COOKIES_FILENAME} not found at {cookies_file}", file=sys.stderr)
        print("Please export your browser cookies for classroom.kindercare.com and save them there.", file=sys.stderr)
        sys.exit(2)

    downloaded_ids = set()
    if not args.ignore_db:
        downloaded_ids = load_downloaded_ids(db_path)
        print(f"Loaded {len(downloaded_ids)} IDs from the database.")

    # Create a session to persist cookies
    session = requests.Session()
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.114 Safari/537.36"
    })
    # The requests library doesn't directly support loading Netscape cookie files.
    # A common workaround is to pre-process the cookie file.
    # For now, we assume a simple cookie format or that the user has converted it.
    # A more robust solution might involve a library that can parse Netscape cookies.
    try:
        with open(cookies_file, 'r') as f:
            # This is a simplistic way to handle cookies and might need adjustment
            # based on the actual format of cookies.txt
            # For _himama_session, it's often just the value.
            for line in f:
                if "_himama_session" in line:
                    parts = line.strip().split('\t')
                    session.cookies.set(parts[-2], parts[-1])
                    break
    except Exception as e:
        print(f"Could not parse cookies file: {e}")
        sys.exit(1)


    print("Starting the sync process...")
    page = 1
    new_ids = set()
    while True:
        print(f"Fetching page {page}...")
        try:
            response = session.get(API_URL.format(child_id=args.child_id, page=page))
            response.raise_for_status()
            data = response.json()
        except requests.exceptions.RequestException as e:
            print(f"Error fetching data: {e}", file=sys.stderr)
            break
        except json.JSONDecodeError:
            print("Error decoding JSON from API. Maybe the page is empty or there's an issue.", file=sys.stderr)
            break

        intervals = data.get("intervals", [])
        if not intervals:
            print("No more activities found.")
            break

        activities_on_page = []
        for interval in intervals:
            for item in interval:
                if 'activity' in item:
                    activities_on_page.append(item['activity'])

        if not activities_on_page:
            print("No activities on this page.")
            break
        
        found_new = False
        for activity in activities_on_page:
            activity_id = str(activity.get("activity_file_id"))
            if activity_id and activity_id not in downloaded_ids:
                found_new = True
                download_media(session, activity, out_dir, args)
                new_ids.add(activity_id)

        if not found_new and not args.ignore_db:
            print("No new media on this page, stopping.")
            break

        page += 1

    if new_ids:
        print(f"Downloaded {len(new_ids)} new items.")
        if not args.ignore_db:
            all_ids = downloaded_ids.union(new_ids)
            save_downloaded_ids(db_path, all_ids)
            print("Database updated.")
    else:
        print("No new items to download.")

    print("Sync process finished.")

if __name__ == "__main__":
    main()
