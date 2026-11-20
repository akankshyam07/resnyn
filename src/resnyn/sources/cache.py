"""Content-addressed cache of fetched response bodies, so runs can be replayed offline.

    <CACHE_DIR>/blobs/<sha256 of body>        raw response bytes, stored once per content
    <CACHE_DIR>/urls/<sha256 of url>.json     final URL, body hash, content type, fetch time

Raw bytes are kept rather than extracted text, so a replay runs the same extraction the
live fetch did and a better extractor can be applied to old pages later. Requested URLs
are stored only as hashes: they may carry tokens that safe_source_url strips from the
final URL.
"""

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import TypedDict

from resnyn import config


class CachedResponse(TypedDict):
    """One cached response: what fetch needs to rebuild the page without the network."""
    url: str
    body: bytes
    content_type: str
    encoding: str
    sha256: str
    fetched_at: str


def cache_dir() -> Path:
    """Directory that holds the fetch cache, created on demand."""
    path = Path(config.CACHE_DIR).expanduser()
    (path / "blobs").mkdir(parents=True, exist_ok=True)
    (path / "urls").mkdir(exist_ok=True)
    return path


def _entry_path(url: str) -> Path:
    """Index file for a requested URL."""
    return cache_dir() / "urls" / f"{hashlib.sha256(url.encode()).hexdigest()}.json"


def _write_atomic(path: Path, data: bytes) -> None:
    """Write via a temp file and rename, so a crash never leaves half an entry."""
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def store(url: str, final_url: str, body: bytes, content_type: str, encoding: str) -> CachedResponse:
    """Cache the response to `url` (which ended at `final_url`) and return the entry."""
    digest = hashlib.sha256(body).hexdigest()
    blob = cache_dir() / "blobs" / digest
    if not blob.exists():
        _write_atomic(blob, body)
    entry = {
        "url": final_url,
        "sha256": digest,
        "content_type": content_type,
        "encoding": encoding,
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    _write_atomic(_entry_path(url), json.dumps(entry, indent=2).encode())
    return CachedResponse(body=body, **entry)


def load(url: str, max_age_hours: float | None = None) -> CachedResponse | None:
    """Return the cached response for `url`, or None on a miss.

    Entries older than `max_age_hours` are a miss (None means any age). A missing,
    unreadable or altered entry is also a miss: the body must still hash to its name.
    """
    try:
        entry = json.loads(_entry_path(url).read_text("utf-8"))
        body = (cache_dir() / "blobs" / entry["sha256"]).read_bytes()
        age = datetime.now(timezone.utc) - datetime.fromisoformat(entry["fetched_at"])
        cached = CachedResponse(
            url=entry["url"], body=body, content_type=entry["content_type"],
            encoding=entry["encoding"], sha256=entry["sha256"], fetched_at=entry["fetched_at"],
        )
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if hashlib.sha256(body).hexdigest() != cached["sha256"]:
        return None
    if max_age_hours is not None and age.total_seconds() > max_age_hours * 3600:
        return None
    return cached


def count() -> int:
    """Number of URLs in the cache."""
    return sum(1 for _ in (cache_dir() / "urls").glob("*.json"))
