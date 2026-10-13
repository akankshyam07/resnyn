"""Video transcripts — metadata + transcript + optional frame extraction. No model calls."""

import asyncio
import json
import logging
import os
import re
import subprocess
from typing import Any
from urllib.parse import urlparse

from resnyn import config
from resnyn.agent.sanitize import wrap_untrusted
from resnyn.agent.schemas import KeyMoment, VideoTranscript

logger = logging.getLogger(__name__)

# A valid YouTube video ID is exactly 11 chars from this alphabet — used both to extract
# and to re-assert the ID is safe before it is interpolated into a subprocess argument.
_VIDEO_ID_RE = re.compile(r"[A-Za-z0-9_-]{11}")
_YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}


def _extract_video_id(url: str) -> str:
    """Parse the video ID out of any standard YouTube URL format.

    Rejects non-YouTube hosts so a URL like ``https://evil.com/?rev=<11chars>`` can't be
    coerced into a video ID, and guarantees the returned ID matches the strict 11-char
    alphabet (no shell metacharacters can survive into subprocess calls).
    """
    host = (urlparse(url).hostname or "").lower()
    if host not in _YOUTUBE_HOSTS:
        raise ValueError(f"Cannot extract video ID from URL: {url!r}")

    patterns = [
        r"(?:v=|youtu\.be/)([A-Za-z0-9_-]{11})",
        r"embed/([A-Za-z0-9_-]{11})",
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            video_id = match.group(1)
            if not _VIDEO_ID_RE.fullmatch(video_id):
                raise ValueError(f"Cannot extract video ID from URL: {url!r}")
            return video_id
    raise ValueError(f"Cannot extract video ID from URL: {url!r}")


def _format_duration(seconds: float) -> str:
    """Convert seconds to MM:SS or H:MM:SS string."""
    seconds = int(seconds)
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def _format_timestamp(seconds: float) -> str:
    """Convert transcript offset (seconds) to MM:SS string."""
    return _format_duration(seconds)


async def _get_metadata(video_id: str) -> dict[str, Any]:
    """Use yt-dlp to fetch video title and duration without downloading."""
    def _call() -> dict[str, Any]:
        result = subprocess.run(
            ["yt-dlp", "--dump-json", "--skip-download",
             f"https://www.youtube.com/watch?v={video_id}"],
            capture_output=True, text=True, timeout=30,
        )
        if result.returncode != 0:
            raise RuntimeError(f"yt-dlp metadata failed: {result.stderr[:200]}")
        data = json.loads(result.stdout)
        return {
            "title": data.get("title", ""),
            "duration": data.get("duration", 0),
            "uploader": data.get("uploader", ""),
        }
    try:
        return await asyncio.to_thread(_call)
    except Exception as exc:
        logger.warning("yt-dlp metadata fetch failed: %s", exc)
        return {"title": "", "duration": 0, "uploader": ""}


async def _extract_frames(video_id: str, timestamps: list[float], output_dir: str) -> list[str]:
    """Extract one frame per timestamp using yt-dlp + ffmpeg. Returns list of file paths."""
    paths: list[str] = []
    tmp_path = os.path.join(output_dir, f"{video_id}.mp4")
    try:
        def _download() -> None:
            subprocess.run(
                [
                    "yt-dlp",
                    "-f", "bestvideo[height<=480]+bestaudio/best[height<=480]",
                    "--merge-output-format", "mp4",
                    "-o", tmp_path,
                    f"https://www.youtube.com/watch?v={video_id}",
                ],
                capture_output=True, text=True, timeout=120, check=True,
            )

        await asyncio.to_thread(_download)

        if not os.path.exists(tmp_path):
            raise FileNotFoundError(f"Downloaded video not found at expected path: {tmp_path}")

        for ts in timestamps:
            frame_path = os.path.join(output_dir, f"{video_id}_{int(ts)}.jpg")
            subprocess.run(
                ["ffmpeg", "-ss", str(ts), "-i", tmp_path,
                 "-vframes", "1", "-q:v", "2", frame_path, "-y"],
                capture_output=True, timeout=30, check=True,
            )
            if os.path.exists(frame_path):
                paths.append(frame_path)
    except Exception as exc:
        logger.warning("Frame extraction failed: %s", exc)
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError as rm_exc:
                logger.warning("Could not remove temp video file %s: %s", tmp_path, rm_exc)
    return paths


async def fetch_transcript(url: str, extract_frames: bool = False) -> VideoTranscript:
    """
    Fetch a YouTube video's metadata and transcript for the host agent to read.

    The transcript is returned whole, wrapped as untrusted content. key_moments are up to
    5 evenly-spaced transcript segments; extract_frames=True also saves a frame for each.
    """
    logger.debug("video_summarize.fetch_transcript url=%r extract_frames=%s", url, extract_frames)
    try:
        from youtube_transcript_api import (
            NoTranscriptFound,
            TranscriptsDisabled,
            YouTubeTranscriptApi,
        )
    except ImportError as exc:
        raise RuntimeError("Video transcripts need: pip install 'resnyn[video]'") from exc
    try:
        video_id = _extract_video_id(url)

        # Fetch metadata and transcript concurrently
        metadata_task = asyncio.create_task(_get_metadata(video_id))

        def _get_transcript() -> list[dict]:
            api = YouTubeTranscriptApi()
            return api.fetch(video_id).to_raw_data()

        transcript_task = asyncio.create_task(asyncio.to_thread(_get_transcript))

        metadata, transcript_raw = await asyncio.gather(metadata_task, transcript_task)

        full_text = " ".join(seg.get("text", "") for seg in transcript_raw)
        duration_str = _format_duration(metadata["duration"]) if metadata["duration"] else "unknown"
        title = metadata["title"] or f"Video {video_id}"

        # Pick up to 5 evenly-spaced transcript segments as key moments
        step = max(1, len(transcript_raw) // 5)
        candidate_segments = transcript_raw[::step][:5]

        frame_paths: list[str] = []
        if extract_frames and candidate_segments:
            timestamps = [seg.get("start", 0) for seg in candidate_segments]
            os.makedirs(config.DEFAULT_OUTPUT_DIR, exist_ok=True)
            frame_paths = await _extract_frames(video_id, timestamps, config.DEFAULT_OUTPUT_DIR)

        key_moments: list[KeyMoment] = [
            {
                "timestamp": _format_timestamp(seg.get("start", 0)),
                "text": wrap_untrusted(seg.get("text", ""), source=url),
                "screenshot_path": frame_paths[i] if i < len(frame_paths) else "",
            }
            for i, seg in enumerate(candidate_segments)
        ]

        logger.debug("video_summarize.fetch_transcript complete for %r", video_id)
        return {
            "title": title,
            "url": url,
            "duration": duration_str,
            "transcript": wrap_untrusted(full_text, source=url),
            "key_moments": key_moments,
        }

    except (TranscriptsDisabled, NoTranscriptFound) as exc:
        logger.error("video_summarize: no transcript available for %r: %s", url, exc)
        raise RuntimeError(f"No transcript available for {url}: {exc}") from exc
    except Exception as exc:
        logger.error("video_summarize.fetch_transcript error (url=%r): %s", url, exc)
        raise
