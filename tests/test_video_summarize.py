"""Tests for tools/video_summarize.py — direct coverage of the module."""

import subprocess
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from tools.video_summarize import (
    _extract_video_id,
    _format_duration,
    _format_timestamp,
)

# ── json import is present ────────────────────────────────────────────────────

def test_json_is_importable_from_module():
    """Regression: json must be imported at module level."""
    import json as stdlib_json

    import tools.video_summarize as mod
    assert hasattr(mod, "json"), "json must be imported in video_summarize"
    assert mod.json is stdlib_json


# ── pure helper functions ─────────────────────────────────────────────────────

@pytest.mark.parametrize("url,expected_id", [
    ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ"),
    ("https://youtu.be/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
    ("https://www.youtube.com/embed/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
    ("https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=30s", "dQw4w9WgXcQ"),
])
def test_extract_video_id_valid_urls(url, expected_id):
    assert _extract_video_id(url) == expected_id


def test_extract_video_id_invalid_url_raises():
    with pytest.raises(ValueError, match="Cannot extract video ID"):
        _extract_video_id("https://vimeo.com/123456")


def test_extract_video_id_rejects_non_youtube_host_with_v_param():
    """A non-YouTube host must not be coerced into a video ID via a crafted query string."""
    with pytest.raises(ValueError, match="Cannot extract video ID"):
        _extract_video_id("https://evil.com/?rev=dQw4w9WgXcQ")


@pytest.mark.parametrize("seconds,expected", [
    (0, "0:00"),
    (59, "0:59"),
    (60, "1:00"),
    (90, "1:30"),
    (3600, "1:00:00"),
    (3661, "1:01:01"),
    (7322, "2:02:02"),
])
def test_format_duration(seconds, expected):
    assert _format_duration(seconds) == expected


def test_format_timestamp_delegates_to_format_duration():
    assert _format_timestamp(125.7) == _format_duration(125.7)


# ── _get_metadata fallback ────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_get_metadata_returns_empty_when_ytdlp_fails():
    """yt-dlp failure must not crash — _get_metadata returns safe defaults."""
    from tools.video_summarize import _get_metadata

    with patch("subprocess.run", side_effect=FileNotFoundError("yt-dlp not found")):
        result = await _get_metadata("abc123")

    assert result == {"title": "", "duration": 0, "uploader": ""}


@pytest.mark.asyncio
async def test_get_metadata_returns_empty_on_nonzero_returncode():
    from tools.video_summarize import _get_metadata

    mock_result = MagicMock()
    mock_result.returncode = 1
    mock_result.stderr = "error: video not found"

    with patch("subprocess.run", return_value=mock_result):
        result = await _get_metadata("abc123")

    assert result == {"title": "", "duration": 0, "uploader": ""}


# ── transcript disabled handling ──────────────────────────────────────────────

@pytest.mark.asyncio
async def test_summarize_raises_runtime_error_on_no_transcript():
    """TranscriptsDisabled must surface as a clear RuntimeError, not a raw library error."""
    from youtube_transcript_api import TranscriptsDisabled

    from tools.video_summarize import summarize

    def _raise_disabled(*a, **kw):
        raise TranscriptsDisabled("dQw4w9WgXcQ")

    mock_api = MagicMock()
    mock_api_instance = MagicMock()
    mock_api_instance.fetch.side_effect = _raise_disabled
    mock_api.return_value = mock_api_instance

    with (
        patch("tools.video_summarize.YouTubeTranscriptApi", mock_api),
        patch("tools.video_summarize._get_metadata", new=AsyncMock(return_value={"title": "T", "duration": 60, "uploader": ""})),
    ):
        with pytest.raises(RuntimeError, match="No transcript available"):
            await summarize("https://www.youtube.com/watch?v=dQw4w9WgXcQ")


@pytest.mark.asyncio
async def test_summarize_raises_runtime_error_on_no_transcript_found():
    from youtube_transcript_api import NoTranscriptFound

    from tools.video_summarize import summarize

    mock_api = MagicMock()
    mock_api_instance = MagicMock()
    mock_api_instance.fetch.side_effect = NoTranscriptFound("dQw4w9WgXcQ", [], {})
    mock_api.return_value = mock_api_instance

    with (
        patch("tools.video_summarize.YouTubeTranscriptApi", mock_api),
        patch("tools.video_summarize._get_metadata", new=AsyncMock(return_value={"title": "T", "duration": 60, "uploader": ""})),
    ):
        with pytest.raises(RuntimeError, match="No transcript available"):
            await summarize("https://www.youtube.com/watch?v=dQw4w9WgXcQ")


# ── vision capability check ───────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_annotate_frame_skips_when_supports_vision_false(tmp_path):
    """If the vision provider does not support vision, annotation returns ''."""
    from tools.video_summarize import _annotate_frame

    frame_path = tmp_path / "frame.jpg"
    frame_path.write_bytes(b"\xff\xd8\xff")  # minimal JPEG header

    mock_provider = MagicMock()
    mock_provider.supports_vision = False

    with patch("tools.video_summarize.config") as mock_config:
        mock_config.get_vision_provider.return_value = mock_provider
        annotation = await _annotate_frame(str(frame_path))

    assert annotation == ""
    mock_provider.synthesize_vision.assert_not_called()


@pytest.mark.asyncio
async def test_annotate_frame_returns_empty_on_provider_error(tmp_path):
    """Vision provider errors must be caught and return '' rather than crashing."""
    from tools.video_summarize import _annotate_frame

    frame_path = tmp_path / "frame.jpg"
    frame_path.write_bytes(b"\xff\xd8\xff")

    mock_provider = MagicMock()
    mock_provider.supports_vision = True
    mock_provider.synthesize_vision.side_effect = RuntimeError("model does not support vision")

    with patch("tools.video_summarize.config") as mock_config:
        mock_config.get_vision_provider.return_value = mock_provider
        annotation = await _annotate_frame(str(frame_path))

    assert annotation == ""


# ── temp file cleanup in _extract_frames ─────────────────────────────────────

@pytest.mark.asyncio
async def test_extract_frames_cleans_up_tmp_video_on_ffmpeg_failure(tmp_path):
    """The downloaded .mp4 must be removed even when ffmpeg fails mid-extraction."""
    from tools.video_summarize import _extract_frames

    video_id = "testvid123"
    tmp_video = tmp_path / f"{video_id}.mp4"

    call_count = 0

    def _fake_subprocess_run(cmd, **kwargs):
        nonlocal call_count
        call_count += 1
        if "yt-dlp" in cmd[0]:
            # Simulate successful download by creating the file
            tmp_video.write_bytes(b"fake video data")
            result = MagicMock()
            result.returncode = 0
            return result
        # ffmpeg call — raise an error
        raise subprocess.CalledProcessError(1, cmd)

    with patch("subprocess.run", side_effect=_fake_subprocess_run):
        paths = await _extract_frames(video_id, [1.0, 5.0], str(tmp_path))

    # No frames extracted due to ffmpeg failure
    assert paths == []
    # Temp file must be cleaned up
    assert not tmp_video.exists(), "Downloaded .mp4 must be removed even when ffmpeg fails"


@pytest.mark.asyncio
async def test_extract_frames_cleans_up_tmp_on_download_failure(tmp_path):
    """Even if yt-dlp fails, no tmp file should be left behind."""
    from tools.video_summarize import _extract_frames

    video_id = "failedvid"
    tmp_video = tmp_path / f"{video_id}.mp4"

    with patch("subprocess.run", side_effect=subprocess.CalledProcessError(1, "yt-dlp")):
        paths = await _extract_frames(video_id, [1.0], str(tmp_path))

    assert paths == []
    assert not tmp_video.exists()


# ── json parsing in summarize ─────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_summarize_raises_on_invalid_json_after_retry():
    """If the LLM returns invalid JSON twice, summarize raises RuntimeError (not ParseError)."""
    from tools.video_summarize import summarize

    mock_api = MagicMock()
    mock_api_instance = MagicMock()
    mock_api_instance.fetch.return_value.to_raw_data.return_value = [
        {"text": "Hello world", "start": 0.0, "duration": 5.0}
    ]
    mock_api.return_value = mock_api_instance

    mock_provider = MagicMock()
    mock_provider.synthesize.return_value = "this is not json"

    with (
        patch("tools.video_summarize.YouTubeTranscriptApi", mock_api),
        patch("tools.video_summarize._get_metadata", new=AsyncMock(return_value={"title": "T", "duration": 60, "uploader": ""})),
        patch("tools.video_summarize.config") as mock_config,
    ):
        mock_config.get_smart_provider.return_value = mock_provider
        mock_config.DEFAULT_OUTPUT_DIR = "/tmp"
        with pytest.raises(RuntimeError, match="Video summarizer failed"):
            await summarize("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
