#!/usr/bin/env python3
"""
YouTube playlist ingestion script.

Uses the YouTube Data API v3 for CI environments (reliable, no bot detection).
Falls back to yt-dlp for local use if no API key is set.
"""

import os
import re
import sys
from datetime import datetime
from pathlib import Path

import requests
import yaml

from parse_recipe import parse_recipe_text, slugify

# Paths relative to the repo root
REPO_ROOT = Path(__file__).resolve().parent.parent
RECIPES_DIR = REPO_ROOT / "content" / "recipes" / "youtube"
IMAGES_DIR = REPO_ROOT / "public" / "images" / "recipes"


def get_config() -> dict:
    """Get playlist ID and API key from environment or config file."""
    config = {}
    config_path = REPO_ROOT / "scripts" / "config.yaml"
    if config_path.exists():
        with open(config_path) as f:
            config = yaml.safe_load(f) or {}

    playlist_url = os.environ.get("YOUTUBE_PLAYLIST_URL", config.get("youtube_playlist_url", ""))
    api_key = os.environ.get("YOUTUBE_API_KEY", config.get("youtube_api_key", ""))

    if not playlist_url:
        print("Error: No YouTube playlist URL configured.")
        print("Set YOUTUBE_PLAYLIST_URL env var or add to scripts/config.yaml")
        sys.exit(1)

    # Extract playlist ID from URL
    playlist_id = playlist_url
    if "list=" in playlist_url:
        playlist_id = playlist_url.split("list=")[1].split("&")[0]

    return {"playlist_id": playlist_id, "api_key": api_key}


def download_thumbnail(url: str, slug: str) -> str | None:
    """Download a video thumbnail and return the public path."""
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{slug}.jpg"
    filepath = IMAGES_DIR / filename

    if filepath.exists():
        return f"/images/recipes/{filename}"

    try:
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
        filepath.write_bytes(resp.content)
        return f"/images/recipes/{filename}"
    except Exception as e:
        print(f"  Warning: Could not download thumbnail: {e}")
        return None


class SyncError(Exception):
    """The run must stop with nothing written. The text is printed in public CI logs: no key, no URL."""


def api_get(endpoint: str, api_key: str, params: dict) -> dict:
    """One YouTube Data API call. Any failure raises SyncError; the key goes in a header, never in the URL."""
    try:
        resp = requests.get(
            f"https://www.googleapis.com/youtube/v3/{endpoint}",
            params=params,
            headers={"X-Goog-Api-Key": api_key},
            timeout=30,
        )
    except requests.RequestException as e:
        raise SyncError(f"YouTube {endpoint}: {type(e).__name__}") from None
    try:
        data = resp.json()
    except ValueError:
        data = None
    if resp.status_code != 200:
        try:
            reason = data["error"]["errors"][0]["reason"]
        except (KeyError, IndexError, TypeError):
            reason = "no reason given"
        raise SyncError(f"YouTube {endpoint}: HTTP {resp.status_code} ({reason})")
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise SyncError(f"YouTube {endpoint}: the answer has no list of items")
    return data


def fetch_playlist_api(playlist_id: str, api_key: str) -> tuple[set[str], list[dict]]:
    """Every video ID in the playlist, and the details of those that have any (YouTube Data API v3)."""
    # Step 1: Get all video IDs from the playlist
    video_ids = []
    params = {"part": "snippet", "maxResults": 50, "playlistId": playlist_id}
    while True:
        data = api_get("playlistItems", api_key, params)
        for item in data["items"]:
            vid_id = item.get("snippet", {}).get("resourceId", {}).get("videoId", "")
            if vid_id:
                video_ids.append(vid_id)

        if not data.get("nextPageToken"):
            break
        params["pageToken"] = data["nextPageToken"]

    # Step 2: Get full video details (including description) in batches of 50.
    # A private or deleted video has none; it is still in the playlist.
    videos = []
    for i in range(0, len(video_ids), 50):
        batch = ",".join(video_ids[i : i + 50])
        data = api_get("videos", api_key, {"part": "snippet,contentDetails", "id": batch})
        for item in data["items"]:
            snippet = item["snippet"]
            thumbnails = snippet.get("thumbnails", {})
            thumb_url = (
                thumbnails.get("maxres", {}).get("url")
                or thumbnails.get("high", {}).get("url")
                or thumbnails.get("medium", {}).get("url", "")
            )
            videos.append({
                "id": item["id"],
                "title": snippet.get("title", "Untitled"),
                "description": snippet.get("description", ""),
                "channel": snippet.get("channelTitle", ""),
                "publishedAt": snippet.get("publishedAt", ""),
                "thumbnail": thumb_url,
            })

    return set(video_ids), videos


def fetch_playlist_ytdlp(playlist_id: str) -> tuple[set[str], list[dict]]:
    """The same through yt-dlp (local fallback)."""
    try:
        import yt_dlp
    except ImportError:
        raise SyncError("yt-dlp is not installed (pip install yt-dlp), and no YOUTUBE_API_KEY is set") from None

    video_ids, videos = set(), []
    try:
        # The flat list names every video, private and deleted ones too
        with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "extract_flat": "in_playlist"}) as ydl:
            info = ydl.extract_info(f"https://www.youtube.com/playlist?list={playlist_id}", download=False)
        entries = [e for e in (info or {}).get("entries") or [] if e and e.get("id")]
        video_ids = {e["id"] for e in entries}

        with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True}) as ydl:
            for entry in entries:
                if entry.get("title") in ("[Private video]", "[Deleted video]"):
                    continue
                e = ydl.extract_info(f"https://www.youtube.com/watch?v={entry['id']}", download=False)
                day = e.get("upload_date") or ""
                videos.append({
                    "id": entry["id"],
                    "title": e.get("title", "Untitled"),
                    "description": e.get("description", ""),
                    "channel": e.get("channel", e.get("uploader", "")),
                    "publishedAt": f"{day[:4]}-{day[4:6]}-{day[6:8]}" if len(day) == 8 else "",
                    "thumbnail": e.get("thumbnail", ""),
                })
    except yt_dlp.utils.YoutubeDLError as e:
        raise SyncError(f"yt-dlp: {type(e).__name__}") from None

    return video_ids, videos


def get_existing_video_ids() -> dict[str, Path]:
    """Scan all YouTube recipe MDX files and return a map of videoId -> file path."""
    video_ids = {}
    if not RECIPES_DIR.exists():
        return video_ids
    for mdx_path in RECIPES_DIR.glob("*.mdx"):
        raw = mdx_path.read_text(encoding="utf-8")
        if raw.startswith("---"):
            parts = raw.split("---", 2)
            if len(parts) >= 3:
                try:
                    fm = yaml.safe_load(parts[1]) or {}
                except Exception:
                    continue
                vid = fm.get("youtubeVideoId", "")
                if vid:
                    video_ids[vid] = mdx_path
    return video_ids


def write_recipe_mdx(video: dict, existing_ids: dict[str, Path]) -> bool:
    """
    Write a single recipe MDX file from video metadata.
    Returns True if a new file was written, False if skipped.
    """
    title = video.get("title", "Untitled")
    slug = slugify(title)
    mdx_path = RECIPES_DIR / f"{slug}.mdx"

    video_id = video.get("id", "")
    if video_id in existing_ids or mdx_path.exists():
        return False

    description = video.get("description", "")
    channel = video.get("channel", "")
    published = video.get("publishedAt", "")
    thumbnail = video.get("thumbnail", "")

    # Parse recipe from description
    parsed = parse_recipe_text(description, title)

    # Download thumbnail
    image_path = None
    if thumbnail:
        image_path = download_thumbnail(thumbnail, slug)

    # Format publish date
    date_published = ""
    if published:
        date_published = published[:10]  # "2024-01-15T..." -> "2024-01-15"

    # Build frontmatter
    frontmatter = {
        "title": title,
        "slug": slug,
        "description": parsed.get("description", "")[:200],
        "source": "youtube",
        "sourceUrl": f"https://www.youtube.com/watch?v={video_id}",
        "youtubeVideoId": video_id,
        "category": [],
        "author": channel,
        "dateAdded": datetime.now().strftime("%Y-%m-%d"),
        "tags": [],
    }

    if image_path:
        frontmatter["image"] = image_path
    if date_published:
        frontmatter["datePublished"] = date_published
    if parsed.get("prepTime"):
        frontmatter["prepTime"] = parsed["prepTime"]
    if parsed.get("cookTime"):
        frontmatter["cookTime"] = parsed["cookTime"]
    if parsed.get("totalTime"):
        frontmatter["totalTime"] = parsed["totalTime"]
    if parsed.get("servings"):
        frontmatter["servings"] = parsed["servings"]
    if parsed.get("ingredients"):
        frontmatter["ingredients"] = parsed["ingredients"]
    if parsed.get("instructions"):
        frontmatter["instructions"] = parsed["instructions"]

    # Write MDX file
    RECIPES_DIR.mkdir(parents=True, exist_ok=True)
    yaml_str = yaml.dump(frontmatter, default_flow_style=False, allow_unicode=True)
    mdx_content = f"---\n{yaml_str}---\n"
    mdx_path.write_text(mdx_content, encoding="utf-8")
    return True


def max_removals() -> int:
    """How many recipes one run may delete; the owner raises it by hand with SYNC_MAX_REMOVALS."""
    value = os.environ.get("SYNC_MAX_REMOVALS") or "3"
    if not value.isdecimal():
        raise SyncError("SYNC_MAX_REMOVALS must be a whole number")
    return int(value)


def sync():
    """Fetch and check everything first; the folder is touched only after the last check."""
    config = get_config()
    limit = max_removals()

    if config["api_key"]:
        print("Fetching the playlist via YouTube Data API...")
        playlist_video_ids, videos = fetch_playlist_api(config["playlist_id"], config["api_key"])
    else:
        print("No YOUTUBE_API_KEY set, falling back to yt-dlp...")
        playlist_video_ids, videos = fetch_playlist_ytdlp(config["playlist_id"])

    if not playlist_video_ids:
        raise SyncError("the playlist came back empty")
    print(f"Found {len(playlist_video_ids)} videos in playlist, {len(videos)} with details.")

    existing_ids = get_existing_video_ids()
    to_remove = {vid: path for vid, path in existing_ids.items() if vid not in playlist_video_ids}
    if len(to_remove) > limit:
        names = "".join(f"\n  {path.stem} ({vid})" for vid, path in sorted(to_remove.items()))
        raise SyncError(
            f"{len(to_remove)} recipes are no longer in the playlist, more than the limit of {limit} per run. "
            f"If that is right, raise SYNC_MAX_REMOVALS by hand:{names}"
        )

    # Add new videos
    new_count = 0
    for video in videos:
        title = video.get("title", "Untitled")
        if write_recipe_mdx(video, existing_ids):
            print(f"  + Added: {title}")
            new_count += 1
        else:
            print(f"  - Skipped (exists): {title}")

    # Remove recipes for videos no longer in the playlist
    for path in to_remove.values():
        print(f"  x Removed (not in playlist): {path.stem}")
        path.unlink()
        # Also remove thumbnail if it exists
        thumb = IMAGES_DIR / f"{path.stem}.jpg"
        if thumb.exists():
            thumb.unlink()

    print(f"\nDone. {new_count} new, {len(to_remove)} removed.")


def main():
    try:
        sync()
    except SyncError as e:
        print(f"Error: {e}\nNothing was written or removed.")
        sys.exit(1)


if __name__ == "__main__":
    main()
