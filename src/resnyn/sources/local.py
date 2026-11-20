"""Local files as sources: a text, Markdown, HTML or PDF file, or a folder of them.

Only document-like extensions are read, so a mistaken or injected path can't pull key
files or binaries into a run. Text extraction is shared with the HTTP fetcher.
"""

from pathlib import Path

from resnyn.sources.fetch import MAX_BYTES, FetchedPage, FetchError, _to_page

CONTENT_TYPES = {
    ".txt": "text/plain", ".md": "text/plain", ".markdown": "text/plain",
    ".rst": "text/plain", ".tex": "text/plain",
    ".html": "text/html", ".htm": "text/html",
    ".pdf": "application/pdf",
}
MAX_FILES = 200


class LocalError(ValueError):
    """A local path can't be used as a source; the message says why."""


def collect(path: str) -> tuple[list[Path], bool]:
    """Resolve `path` to the files to read: (files, truncated).

    A folder is walked recursively in name order, skipping hidden entries, symlinks and
    unsupported extensions, and stops at MAX_FILES.
    """
    root = Path(path).expanduser()
    if not root.exists():
        raise LocalError(f"no such file or folder: {path}")
    root = root.resolve()
    if root.is_file():
        if root.suffix.lower() not in CONTENT_TYPES:
            raise LocalError(
                f"unsupported file type {root.suffix!r}; use one of {', '.join(CONTENT_TYPES)}")
        return [root], False
    files = [
        p for p in sorted(root.rglob("*"))
        if p.suffix.lower() in CONTENT_TYPES and p.is_file() and not p.is_symlink()
        and not any(part.startswith(".") for part in p.relative_to(root).parts)
    ]
    return files[:MAX_FILES], len(files) > MAX_FILES


def read(path: Path) -> FetchedPage:
    """Extract the text of one supported file; the page url is its file:// URI."""
    try:
        if path.stat().st_size > MAX_BYTES:
            raise LocalError(f"larger than {MAX_BYTES // 1_048_576} MB")
        body = path.read_bytes()
    except OSError as exc:
        raise LocalError(f"can't read: {exc.strerror or type(exc).__name__}") from exc
    try:
        page = _to_page(path.as_uri(), body, CONTENT_TYPES[path.suffix.lower()], "utf-8")
    except FetchError as exc:
        raise LocalError(str(exc)) from exc
    except Exception as exc:  # pypdf raises its own error types on damaged PDFs
        raise LocalError(f"can't extract text: {type(exc).__name__}") from exc
    page["title"] = page["title"] or path.name
    return page
