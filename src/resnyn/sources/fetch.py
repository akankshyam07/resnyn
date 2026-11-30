"""Keyless HTTP fetch: download a public URL and extract readable text.

Every redirect hop is re-validated against the SSRF rules in tools/deep_read.py, so a
public URL can't bounce the server onto localhost or a cloud metadata endpoint.
HTML is converted with trafilatura when the [extract] extra is installed, otherwise with
a small stdlib extractor; PDFs need the [pdf] extra.

Response bodies are kept in the content-addressed cache (sources/cache.py). A cache hit
makes no request; with RESNYN_OFFLINE set, a miss is an error instead of a download.
"""

import io
import logging
import re
from html.parser import HTMLParser
from typing import NotRequired, TypedDict
from urllib.parse import urljoin

try:
    import httpx
except ImportError:  # fastmcp 4 ships httpx2, a fork with httpx's API, instead of httpx
    import httpx2 as httpx

from resnyn import config
from resnyn.sources import cache
from resnyn.tools.deep_read import _validate_public_http_url
from resnyn.tools.url_safety import safe_source_url

logger = logging.getLogger(__name__)

MAX_BYTES = 15 * 1024 * 1024
MAX_REDIRECTS = 5
TIMEOUT_SECONDS = 30.0
USER_AGENT = "resnyn/0.2 (+https://github.com/akankshyam07/resnyn; research harness)"

_SKIP_TAGS = {"script", "style", "noscript", "svg", "nav", "footer", "header", "aside",
              "form", "button", "iframe", "template"}
_BLOCK_TAGS = {"p", "div", "section", "article", "main", "br", "li", "ul", "ol", "tr",
               "table", "h1", "h2", "h3", "h4", "h5", "h6", "pre", "blockquote", "dd", "dt",
               "figcaption", "hr"}
_VOID_TAGS = {"br", "hr", "img", "input", "meta", "link", "area", "base", "col", "embed",
              "source", "track", "wbr"}


class FetchedPage(TypedDict):
    """Text extracted from a fetched URL."""
    url: str
    title: str
    text: str
    content_type: str
    published: str
    extractor: str
    # The DOI an HTML page declares in its citation metadata, when it declares one.
    doi: NotRequired[str]
    # Set by fetch only: hash of the raw response body, and when a cached body was
    # downloaded ("" for a fresh download).
    body_sha256: NotRequired[str]
    cached_at: NotRequired[str]


class FetchError(RuntimeError):
    """The URL couldn't be fetched or turned into text; the message says why."""


# How much of an error body to read when working out why a site refused us.
_DIAGNOSE_BYTES = 64 * 1024
# An HTML page with fewer words than this that also asks for JavaScript is an app shell,
# not the content the host asked for.
_MIN_SHELL_WORDS = 80
_NEEDS_JS = re.compile(rb"enable javascript|javascript is (?:required|disabled)|<noscript",
                       re.IGNORECASE)
_PAPER_HOSTS = ("sciencedirect.com", "ieeexplore.ieee.org", "ssrn.com", "researchgate.net",
                "springer.com", "wiley.com", "tandfonline.com", "jstor.org", "acm.org",
                "nature.com", "sagepub.com", "academic.oup.com")
_STACK_QUESTION = re.compile(r"^https?://(?:www\.)?(stackoverflow|superuser|serverfault|"
                             r"[a-z]+\.stackexchange)\.com/questions/(\d+)")
# Citation meta tags publishers set for indexers (Highwire/Google Scholar, Dublin Core,
# PRISM, bepress); dc.identifier also carries ISBNs and URLs, hence the DOI pattern.
_DOI_META = {"citation_doi", "dc.identifier", "prism.doi", "bepress_citation_doi"}
_DOI_PATTERN = re.compile(r"\b10\.\d{4,9}/[^\s\"'<>]+")
_BROWSER_HINT = ("open it in your own browser tool (if the host has one) and store the "
                 "text with add_source")


def diagnose_block(url: str, status: int, headers: httpx.Headers, head: bytes) -> str:
    """Explain an HTTP error: who refused the request, and which legitimate route to try next.

    resnyn never disguises itself to get past bot protection; the message points the host
    at an official API, an open-access copy, or its own browser instead.
    """
    lower = head.lower()
    server = headers.get("server", "").lower()
    if "x-datadome" in headers or "datadome" in server or b"datadome" in lower:
        cause = "blocked by DataDome bot protection"
    elif "cf-ray" in headers or server == "cloudflare":
        cause = ("blocked by a Cloudflare browser check" if b"challenge-platform" in lower
                 or b"just a moment" in lower else "refused by Cloudflare")
    elif status in (401, 402):
        cause = "needs a login or subscription"
    elif status == 429:
        cause = "rate limited; wait before retrying"
    elif status == 403:
        cause = "refused (likely bot protection or a paywall)"
    else:
        return f"HTTP {status}"
    if b"captcha" in lower:
        cause += " with a CAPTCHA"
    return f"HTTP {status}: {cause}. Next: {alternative_route(url)}"


def alternative_route(url: str) -> str:
    """The best legitimate next step for a URL whose page can't be fetched directly."""
    host = (httpx.URL(url).host or "").lower()
    stack = _STACK_QUESTION.match(url)
    if stack:
        site = stack.group(1).removesuffix(".stackexchange")
        return (f"fetch the official API instead: https://api.stackexchange.com/2.3/questions/"
                f"{stack.group(2)}/answers?site={site}&filter=withbody&sort=votes; or "
                + _BROWSER_HINT)
    if any(host == h or host.endswith("." + h) for h in _PAPER_HOSTS):
        return ("search_papers with the paper's title or DOI and fetch an open-access "
                "pdf_url (arXiv, PubMed Central, repository copy); or " + _BROWSER_HINT)
    return _BROWSER_HINT


def _require_readable(page: FetchedPage, body: bytes) -> None:
    """Refuse an HTML app shell that only renders its content with JavaScript."""
    if page["content_type"] != "text/html":
        return
    words = len(page["text"].split())
    if words == 0 or (words < _MIN_SHELL_WORDS and _NEEDS_JS.search(body)):
        raise FetchError(f"the page needs JavaScript to show its content ({words} words "
                         f"without it). Next: {alternative_route(page['url'])}")


class _TextExtractor(HTMLParser):
    """Collect visible text from HTML, dropping navigation, scripts and other chrome."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.title = ""
        self.published = ""
        self.doi = ""
        self._skip_depth = 0
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "meta":
            attr = dict(attrs)
            key = (attr.get("property") or attr.get("name") or "").lower()
            if key in {"article:published_time", "date", "citation_publication_date",
                       "dc.date", "citation_date"} and not self.published:
                self.published = (attr.get("content") or "").strip()
            if key in {"og:title", "citation_title"} and not self.title:
                self.title = (attr.get("content") or "").strip()
            if key in _DOI_META and not self.doi:
                found = _DOI_PATTERN.search(attr.get("content") or "")
                self.doi = found[0].rstrip(".,;") if found else ""
        if tag in _VOID_TAGS:
            if tag in _BLOCK_TAGS:
                self.parts.append("\n")
            return
        if tag in _SKIP_TAGS:
            self._skip_depth += 1
        elif tag == "title":
            self._in_title = True
        elif tag in _BLOCK_TAGS:
            self.parts.append("\n\n" if tag in {"p", "h1", "h2", "h3", "h4", "pre"} else "\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in _SKIP_TAGS and self._skip_depth:
            self._skip_depth -= 1
        elif tag == "title":
            self._in_title = False
        elif tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._in_title:
            if not self.title:
                self.title = data.strip()
        elif not self._skip_depth:
            self.parts.append(data)

    def text(self) -> str:
        raw = "".join(self.parts)
        lines = [re.sub(r"[ \t\r\f\v]+", " ", line).strip() for line in raw.split("\n")]
        return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def html_to_text(html: str, extractor: str = "") -> tuple[str, str, str, str, str]:
    """Return (title, text, published, extractor, doi) for an HTML document.

    `extractor="stdlib"` skips trafilatura even when it is installed, so a page first
    read without the extra can be re-extracted the same way. `doi` is "" unless the
    page's citation metadata names one.
    """
    parser = _TextExtractor()
    parser.feed(html)
    title, published, doi = parser.title, parser.published, parser.doi
    if extractor == "stdlib":
        return title, parser.text(), published, "stdlib", doi
    try:
        import trafilatura
    except ImportError:
        return title, parser.text(), published, "stdlib", doi
    extracted = trafilatura.extract(html, include_comments=False, include_tables=True,
                                    favor_recall=True)
    if extracted and len(extracted) > 200:
        return title, extracted, published, "trafilatura", doi
    return title, parser.text(), published, "stdlib", doi


def pdf_to_text(data: bytes) -> tuple[str, str]:
    """Return (title, text) for a PDF; needs the [pdf] extra."""
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise FetchError("PDF sources need: pip install 'resnyn[pdf]'") from exc
    reader = PdfReader(io.BytesIO(data))
    pages = [(page.extract_text() or "").strip() for page in reader.pages]
    title = ""
    if reader.metadata and reader.metadata.title:
        title = str(reader.metadata.title)
    return title, "\n\n".join(p for p in pages if p)


async def fetch(
    url: str, client: httpx.AsyncClient | None = None, refresh: bool = False
) -> FetchedPage:
    """Fetch a public URL and return its readable text.

    A cached response is reused unless `refresh` is set or it is older than
    config.CACHE_MAX_AGE_HOURS. Offline, the cache is the only source at any age.
    """
    if config.OFFLINE or not refresh:
        hit = cache.load(url, None if config.OFFLINE else config.CACHE_MAX_AGE_HOURS)
        if hit:
            page = _to_page(hit["url"], hit["body"], hit["content_type"], hit["encoding"])
            return {**page, "body_sha256": hit["sha256"], "cached_at": hit["fetched_at"]}
        if config.OFFLINE:
            raise FetchError("offline (RESNYN_OFFLINE is set) and this URL is not in the "
                             "fetch cache")
    own_client = client is None
    client = client or httpx.AsyncClient(
        timeout=TIMEOUT_SECONDS, headers={"User-Agent": USER_AGENT}, follow_redirects=False
    )
    try:
        current = url
        for _ in range(MAX_REDIRECTS + 1):
            try:
                _validate_public_http_url(current)
            except ValueError as exc:
                raise FetchError(str(exc)) from exc
            async with client.stream("GET", current) as response:
                if response.is_redirect:
                    location = response.headers.get("location", "")
                    if not location:
                        raise FetchError("redirect without a location")
                    current = urljoin(current, location)
                    continue
                if response.status_code >= 400:
                    head = bytearray()
                    async for chunk in response.aiter_bytes():
                        head.extend(chunk)
                        if len(head) >= _DIAGNOSE_BYTES:
                            break
                    raise FetchError(diagnose_block(current, response.status_code,
                                                    response.headers, bytes(head)))
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    body.extend(chunk)
                    if len(body) > MAX_BYTES:
                        raise FetchError(f"response larger than {MAX_BYTES // 1_048_576} MB")
                content_type = response.headers.get("content-type", "").split(";")[0].lower()
                encoding = response.encoding or "utf-8"
                final_url = safe_source_url(current)
                page = _to_page(final_url, bytes(body), content_type, encoding)
                _require_readable(page, bytes(body))
                # Cached only once extraction worked, so an unreadable body is retried.
                stored = cache.store(url, final_url, bytes(body), content_type, encoding)
                return {**page, "body_sha256": stored["sha256"], "cached_at": ""}
        raise FetchError(f"more than {MAX_REDIRECTS} redirects")
    except httpx.HTTPError as exc:
        raise FetchError(f"{type(exc).__name__}: {exc}") from exc
    finally:
        if own_client:
            await client.aclose()


def _to_page(url: str, body: bytes, content_type: str, encoding: str,
             extractor: str = "") -> FetchedPage:
    """Turn a response body into a FetchedPage based on its content type.

    `extractor` is the HTML extractor to insist on (see html_to_text); replay passes the
    one the run recorded.
    """
    if content_type == "application/pdf" or body[:5] == b"%PDF-":
        title, text = pdf_to_text(body)
        return FetchedPage(url=url, title=title, text=text, content_type="application/pdf",
                           published="", extractor="pypdf")
    decoded = body.decode(encoding, errors="replace")
    if "html" in content_type or decoded.lstrip()[:15].lower().startswith(("<!doctype", "<html")):
        title, text, published, extractor, doi = html_to_text(decoded, extractor)
        page = FetchedPage(url=url, title=title, text=text, content_type="text/html",
                           published=published, extractor=extractor)
        if doi:
            page["doi"] = doi
        return page
    if content_type.startswith("text/") or content_type in {"application/json",
                                                             "application/xml", ""}:
        return FetchedPage(url=url, title="", text=decoded, content_type=content_type,
                           published="", extractor="raw")
    raise FetchError(f"unsupported content type {content_type!r}")
