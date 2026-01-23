"""
KinderCare API Client
Handles all communication with the KinderCare/Himama API.
"""

import json
import sys
from typing import Generator, Optional, Tuple

import requests


def debug(msg):
    """Print debug message to stderr with flush."""
    print(f"[DEBUG] {msg}", file=sys.stderr, flush=True)


class KinderCareClient:
    """Client for interacting with the KinderCare classroom API."""

    API_URL = "https://classroom.kindercare.com/accounts/{child_id}/journal_api?page={page}"

    def __init__(self, session_cookie: str, child_id: str):
        """
        Initialize the client with authentication credentials.

        Args:
            session_cookie: The _himama_session cookie value
            child_id: The child's account ID from KinderCare
        """
        self.child_id = child_id
        self.session = self._create_session(session_cookie)

    def _create_session(self, cookie_value: str) -> requests.Session:
        """Create an authenticated requests session."""
        session = requests.Session()
        session.headers.update({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.114 Safari/537.36"
        })
        session.cookies.set("_himama_session", cookie_value, domain="classroom.kindercare.com")
        return session

    def validate_credentials(self) -> Tuple[bool, Optional[str], str]:
        """
        Validate the cookie and child_id by attempting to fetch page 1.

        Returns:
            Tuple of (is_valid, error_code, message)
        """
        try:
            response = self.session.get(
                self.API_URL.format(child_id=self.child_id, page=1),
                timeout=30
            )

            if response.status_code == 401:
                return (False, "invalid_cookie",
                        "Session cookie is invalid or expired. Please get a fresh cookie from your browser.")

            if response.status_code == 404:
                return (False, "invalid_child_id",
                        "Child ID not found. Please check the ID from your KinderCare account URL.")

            if response.status_code == 429:
                return (False, "rate_limited",
                        "Too many requests. Please wait a few minutes and try again.")

            response.raise_for_status()

            # Verify we got valid JSON with expected structure
            data = response.json()
            if "intervals" not in data:
                return (False, "invalid_response",
                        "Unexpected API response. The API format may have changed.")

            # Count total media items on first page for validation feedback
            count = self._count_activities(data)
            return (True, None, f"Credentials validated successfully. Found media on your account.")

        except requests.exceptions.ConnectionError:
            return (False, "connection_error",
                    "Unable to connect to KinderCare. Please check your internet connection.")
        except requests.exceptions.Timeout:
            return (False, "timeout",
                    "Connection timed out. Please try again.")
        except json.JSONDecodeError:
            return (False, "invalid_json",
                    "Invalid response from server. Your session may have expired.")
        except requests.exceptions.RequestException as e:
            return (False, "request_error", f"Request failed: {str(e)}")

    def _count_activities(self, data: dict) -> int:
        """Count activities in an API response."""
        count = 0
        for interval in data.get("intervals", []):
            for item in interval:
                if "activity" in item:
                    count += 1
        return count

    def fetch_page(self, page: int) -> Optional[dict]:
        """
        Fetch a single page of journal entries.

        Args:
            page: Page number (1-indexed)

        Returns:
            JSON response data or None if failed
        """
        try:
            url = self.API_URL.format(child_id=self.child_id, page=page)
            debug(f"Fetching: {url}")
            response = self.session.get(url, timeout=30)
            debug(f"Response status: {response.status_code}")
            response.raise_for_status()
            data = response.json()

            # Save raw response for debugging
            with open(f"/tmp/kindercare_page_{page}.json", "w") as f:
                json.dump(data, f, indent=2)
            debug(f"Saved response to /tmp/kindercare_page_{page}.json")

            intervals = data.get("intervals", [])
            debug(f"Page {page}: Got {len(intervals)} intervals")
            return data
        except (requests.exceptions.RequestException, json.JSONDecodeError) as e:
            debug(f"Error fetching page {page}: {e}")
            return None

    def iter_activities(self) -> Generator[dict, None, None]:
        """
        Generator that yields all activities across all pages.

        Yields:
            Activity dictionaries containing media information
        """
        page = 1
        while True:
            data = self.fetch_page(page)
            if data is None:
                debug(f"iter_activities: No data returned for page {page}")
                break

            intervals = data.get("intervals", {})
            if not intervals:
                debug(f"iter_activities: No intervals on page {page}")
                break

            found_activities = False
            activity_count = 0

            # intervals is a dict like {"Today": [], "Yesterday": [], "August, 2025": [...]}
            if isinstance(intervals, dict):
                for date_label, activity_list in intervals.items():
                    debug(f"Processing interval '{date_label}' with {len(activity_list)} items")

                    if not isinstance(activity_list, list):
                        continue

                    for item in activity_list:
                        if isinstance(item, dict) and "activity" in item:
                            found_activities = True
                            activity_count += 1
                            yield item["activity"]
            else:
                # Fallback for list-based structure (original API format)
                for interval in intervals:
                    if not isinstance(interval, list):
                        continue
                    for item in interval:
                        if isinstance(item, dict) and "activity" in item:
                            found_activities = True
                            activity_count += 1
                            yield item["activity"]

            debug(f"Page {page}: Found {activity_count} activities total")
            if not found_activities:
                break

            page += 1

    def count_all_activities(self) -> int:
        """
        Count total activities across all pages.
        This makes API calls to count, use sparingly.

        Returns:
            Total number of activities
        """
        count = 0
        for _ in self.iter_activities():
            count += 1
        return count

    def download_media(self, url: str) -> Optional[bytes]:
        """
        Download media content from a URL.

        Args:
            url: Media URL to download

        Returns:
            Bytes content or None if failed
        """
        try:
            response = self.session.get(url, stream=True, timeout=60)
            response.raise_for_status()
            return response.content
        except requests.exceptions.RequestException:
            return None

    def download_media_stream(self, url: str) -> Generator[bytes, None, None]:
        """
        Stream download media content from a URL.

        Args:
            url: Media URL to download

        Yields:
            Chunks of bytes
        """
        try:
            response = self.session.get(url, stream=True, timeout=60)
            response.raise_for_status()
            for chunk in response.iter_content(chunk_size=8192):
                yield chunk
        except requests.exceptions.RequestException:
            return
