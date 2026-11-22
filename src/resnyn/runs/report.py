"""Render a finished run into report.md and report.json.

The host writes the prose and cites ledger claims inline as [c3]. `build` links that
prose to the ledger (sentence -> claims -> verified quotes -> sources) and records every
problem it finds (unknown claim ids, citing claims judged unsupported, sentences that cite
nothing, sections resting on one source, sections the run's profile expects but lacks) instead of hiding them. The Markdown, HTML, Word
and PDF renderers read only that structure, so report.json alone is enough to re-render.
"""

import html
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from resnyn.runs import profiles
from resnyn.runs import text as textutil
from resnyn.runs.store import Run, RunError, _now, _write_json_atomic

_CITE = re.compile(r"\[(c\d+(?:\s*,\s*c\d+)*)\]")
_CODE_BLOCK = re.compile(r"```.*?(?:```|\Z)", re.DOTALL)
_FOOTNOTE_REF = re.compile(r"\[\^(\d+)\]:?")
_XML_ILLEGAL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_FOOTNOTE_DEF = re.compile(r"\[\^(\d+)\]: (.*)")
_HEADING = re.compile(r"(#{1,6}) (.*)")
_LIST_ITEM = re.compile(r"([-*]|\d+\.) (.*)")
_TABLE_RULE = re.compile(r":?-+:?")
# Runs on escaped text. Only http(s) targets become links, so a source URL such as
# javascript:... stays literal text. The label may hold one level of brackets.
_MD_LINK = re.compile(r"\[((?:[^\[\]]|\[[^\[\]]*\])+)\]\((https?://[^\s)]+)\)")
_INLINE = [(_MD_LINK, r'<a href="\2">\1</a>'),
           (re.compile(r"\[\^(\d+)\]"), r'<sup><a href="#fn\1">\1</a></sup>'),
           (re.compile(r"\*\*(.+?)\*\*"), r"<strong>\1</strong>"),
           (re.compile(r"\*([^*\s][^*]*)\*"), r"<em>\1</em>"),
           (re.compile(r"`([^`]+)`"), r"<code>\1</code>")]
# The policy stops the page loading anything, whatever a source title or quote contains.
_HTML_HEAD = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>{title}</title>
<style>
body {{ max-width: 46rem; margin: 2rem auto; padding: 0 1rem; line-height: 1.5;
       font-family: Georgia, serif; color: #1a1a1a; }}
h1, h2, h3 {{ font-family: system-ui, sans-serif; line-height: 1.25; }}
table {{ border-collapse: collapse; }}
th, td {{ border: 1px solid #999; padding: 0.25rem 0.5rem; text-align: left; vertical-align: top; }}
pre {{ white-space: pre-wrap; background: #f4f4f4; padding: 0.5rem; }}
.fn {{ font-size: 0.85rem; overflow-wrap: anywhere; }}
a {{ color: #0b57d0; }}
</style>
</head>
<body>
"""
# Chromium-family browsers that can print a page to PDF without a window.
_BROWSERS = ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable",
             "microsoft-edge", "brave-browser",
             "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
             "/Applications/Chromium.app/Contents/MacOS/Chromium",
             "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
             "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser")
# Shorter sentences are mostly transitions and headings-in-prose, not statements of fact.
MIN_SENTENCE_WORDS = 8
# Version of the report.json layout (results.Report). 2 added statements and sources.
SCHEMA_VERSION = 2
# Only "fetch" means resnyn resolved the URL itself; for the others the host vouches.
_ORIGINS = {"fetch": "fetched by resnyn", "host": "text supplied by the host agent",
            "local": "local file"}


def render(run: Run, title: str, sections: list[dict[str, str]], summary: str) -> dict[str, Any]:
    """Write report.md / report.json for `run`, mark it finished, and return paths + warnings."""
    run._require_open()
    if not sections:
        raise RunError("finish_run needs at least one section")
    finished_at = _now()
    markdown, report = compose(run, title, sections, summary, finished_at)
    report_md = run.path / "report.md"
    report_md.write_text(markdown, encoding="utf-8")
    with run.lock:
        run.manifest["status"] = "finished"
        run.manifest["finished_at"] = finished_at
        run.save()
    _write_json_atomic(run.path / "report.json", report)
    return {
        "report_md": str(report_md),
        "report_json": str(run.path / "report.json"),
        "stats": report["stats"],
        "warnings": report["warnings"],
    }


def rerender(run: Run) -> tuple[str, dict[str, Any]]:
    """Rebuild a finished run's report from the title, summary and sections it was given.

    Writes nothing: finished runs are immutable, so the caller decides where the output
    goes. Useful after the renderer changes, or to get the report without the run directory.
    """
    try:
        stored = json.loads((run.path / "report.json").read_text("utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RunError(f"run {run.id} has no readable report.json; was finish_run called?") from exc
    return compose(run, stored.get("title", ""), stored.get("sections", []),
                   stored.get("summary", ""), run.manifest.get("finished_at") or _now())


def compose(
    run: Run, title: str, sections: list[dict[str, str]], summary: str, stamp: str
) -> tuple[str, dict[str, Any]]:
    """Build the report Markdown and the report.json content for `run`, without writing."""
    report = build(run, title, sections, summary, stamp)
    return to_markdown(report), report


def build(
    run: Run, title: str, sections: list[dict[str, str]], summary: str, stamp: str
) -> dict[str, Any]:
    """Build the report (results.Report): prose linked to claims, quotes and sources.

    Every statement sentence lists the claims it cites, every cited claim carries its
    verified quotes with passage ids and offsets, and every cited source lists the claims
    resting on it. Renderers read only this structure, never the run.
    """
    claims = {c["id"]: c for c in run.ledger["claims"]}
    numbers: dict[str, int] = {}
    warnings: list[str] = []

    def check(label: str, body: str) -> dict[str, Any]:
        """Number the claims one block of prose cites and record what is wrong with it."""
        statements = [{"text": sentence,
                       "claims": [cid for cid in dict.fromkeys(_cited_ids(sentence))
                                  if cid in claims]}
                      for sentence in _sentences(body)]
        uncited = [s["text"] for s in statements if not _CITE.search(s["text"])]
        if uncited:
            warnings.append(f"{label}: {len(uncited)} of {len(statements)} sentences cite no "
                            f"claims, e.g. \"{_one_line(uncited[0], 80)}\"")
        cited = []
        for claim_id in _cited_ids(body):
            claim = claims.get(claim_id)
            if claim is None:
                warnings.append(f"unknown claim {claim_id} cited")
                continue
            if claim["verdict"] == "unsupported":
                warnings.append(f"{claim_id} is cited but was judged unsupported")
            elif claim["verdict"] is None:
                warnings.append(f"{claim_id} is cited but has no verdict")
            numbers.setdefault(claim_id, len(numbers) + 1)
            cited.append(claim)
        sources = sorted(run._independent_docs([e for c in cited for e in c["evidence"]]))
        return {"sentences": len(statements), "uncited_sentences": uncited,
                "sources": sources, "statements": statements}

    summary_statements = check("summary", summary)["statements"]
    rendered_sections = []
    for section in sections:
        heading = (section.get("heading") or "").strip() or "Untitled"
        body = (section.get("body") or "").strip()
        checked = check(f'section "{heading}"', body)
        if len(checked["sources"]) == 1:
            warnings.append(
                f'section "{heading}" rests on a single source ({checked["sources"][0]})')
        rendered_sections.append({"heading": heading, "body": body, **checked})

    cited_by: dict[str, list[str]] = {}
    for claim_id in numbers:
        for item in claims[claim_id]["evidence"]:
            ids = cited_by.setdefault(item["doc_id"], [])
            if claim_id not in ids:
                ids.append(claim_id)
    sources = []
    for doc_id, claim_ids in cited_by.items():
        doc = run.document(doc_id)
        sources.append({
            "id": doc_id, "url": doc["url"], "title": doc["title"],
            "origin": doc.get("origin", ""), "published": doc.get("published") or None,
            "near_duplicate_of": doc.get("near_duplicate_of"), "claims": claim_ids,
        })

    manifest = run.manifest
    profile = None
    if manifest.get("profile"):
        missing = profiles.missing_sections(
            manifest["profile"], [s["heading"] for s in rendered_sections])
        warnings += [f'profile "{manifest["profile"]}" expects a section headed "{heading}"'
                     for heading in missing]
        profile = {"name": manifest["profile"], "missing_sections": missing}
    return {
        "schema_version": SCHEMA_VERSION,
        "run_id": run.id,
        "title": title,
        "question": manifest["question"],
        "constraints": manifest.get("constraints", []),
        "playbook": manifest.get("playbook", ""),
        "profile": profile,
        "finished_at": stamp,
        "summary": summary,
        "summary_statements": summary_statements,
        "sections": rendered_sections,
        "cited_claims": [{**claims[cid], "number": n} for cid, n in numbers.items()],
        "sources": sources,
        "open_questions": run.ledger["open_questions"],
        "documents": run.ledger["documents"],
        "stats": run.stats(),
        "warnings": list(dict.fromkeys(warnings)),
    }


def to_markdown(report: dict[str, Any]) -> str:
    """Render a report (as `build` returns it, or a stored report.json of this version)."""
    numbers = {c["id"]: c["number"] for c in report["cited_claims"]}
    sources = {s["id"]: s for s in report["sources"]}

    def footnotes(match: re.Match[str]) -> str:
        """Turn [c1, c3] into [^1][^2]; ids the ledger doesn't know are dropped."""
        ids = (part.strip() for part in match.group(1).split(","))
        return "".join(f"[^{numbers[cid]}]" for cid in ids if cid in numbers)

    lines = [f"# {report['title'].strip() or report['question']}", ""]
    lines.append(f"**Question:** {report['question']}  ")
    if report["constraints"]:
        lines.append(f"**Constraints:** {'; '.join(report['constraints'])}  ")
    lines.append(f"**Run:** `{report['run_id']}` · {report['finished_at']}")
    lines.append("")
    summary = _CITE.sub(footnotes, report["summary"].strip())
    if summary:
        lines += [summary, ""]
    for section in report["sections"]:
        lines.append(f"## {section['heading']}\n\n{_CITE.sub(footnotes, section['body'])}\n")

    if report["open_questions"]:
        lines += ["## Open questions", ""]
        lines += [f"- {q['question']}" + (f" — {q['reason']}" if q["reason"] else "")
                  for q in report["open_questions"]]
        lines.append("")

    if sources:
        lines += ["## Sources", ""]
        for source in sources.values():
            count = len(source["claims"])
            notes = [_ORIGINS.get(source["origin"], source["origin"] or "origin not recorded"),
                     f"cited by {count} claim{'s' if count != 1 else ''}"]
            if source["near_duplicate_of"]:
                notes.append(f"near-duplicate of {source['near_duplicate_of']}")
            lines.append(f"- {source['id']}: {_source_link(source)} ({'; '.join(notes)})")
        lines.append("")

    lines += ["## About this report", "", _quality_line(report["stats"]), ""]
    if report["warnings"]:
        lines += ["Warnings:", ""] + [f"- {w}" for w in report["warnings"]] + [""]

    for claim in report["cited_claims"]:
        parts = [f"*{claim['verdict'] or 'not judged'}*"]
        parts += [f"“{_one_line(item['quote'])}” — {_source_link(sources[item['doc_id']])}"
                  for item in claim["evidence"]]
        lines.append(f"[^{claim['number']}]: {' · '.join(parts)}")
    lines.append("")
    return "\n".join(lines)


def to_html(report: dict[str, Any]) -> str:
    """Render the report as one self-contained HTML page: no scripts, nothing loaded.

    Citations link to their footnotes, where the quote and its source are. All text is
    escaped, since source titles, URLs and quotes are third-party.
    """
    out: list[str] = []
    block: list[str] = []  # items of the paragraph, list, table or code block being read
    kind = ""

    def close() -> None:
        """Write out the open block, if any."""
        nonlocal kind
        if kind == "p":
            out.append("<p>" + "\n".join(block) + "</p>")
        elif kind in ("ul", "ol"):
            out.append(f"<{kind}>" + "".join(f"<li>{item}</li>" for item in block) + f"</{kind}>")
        elif kind == "pre":
            out.append("<pre>" + "\n".join(block) + "</pre>")
        elif kind == "table":
            rows = [[cell.strip() for cell in re.split(r"(?<!\\)\|", line.strip("|"))]
                    for line in block]
            header = len(rows) > 1 and all(_TABLE_RULE.fullmatch(cell) for cell in rows[1])
            out.append("<table>")
            for index, row in enumerate(rows):
                if header and index == 1:
                    continue
                tag = "th" if header and index == 0 else "td"
                out.append("<tr>" + "".join(f"<{tag}>{_inline(c)}</{tag}>" for c in row) + "</tr>")
            out.append("</table>")
        block.clear()
        kind = ""

    def add(to: str, item: str) -> None:
        """Append `item` to the open block of kind `to`, closing a block of another kind."""
        nonlocal kind
        if kind != to:
            close()
            kind = to
        block.append(item)

    # ponytail: walks the Markdown rendering line by line, like write_docx. Covers what
    # reports contain (headings, paragraphs, lists, pipe tables, fenced code, links, bold);
    # nested lists and block quotes come out as plain paragraphs.
    for raw in to_markdown(report).splitlines():
        line = raw.strip()
        if line.startswith("```"):
            fence_closes = kind == "pre"
            close()
            kind = "" if fence_closes else "pre"
            continue
        if kind == "pre":
            block.append(html.escape(_XML_ILLEGAL.sub("", raw)))
            continue
        heading, footnote, item = (_HEADING.match(line), _FOOTNOTE_DEF.match(line),
                                   _LIST_ITEM.match(line))
        if not line:
            close()
        elif heading:
            close()
            level = len(heading.group(1))
            out.append(f"<h{level}>{_inline(heading.group(2))}</h{level}>")
        elif footnote:
            close()
            number = footnote.group(1)
            out.append(f'<p class="fn" id="fn{number}"><sup>{number}</sup> '
                       f"{_inline(footnote.group(2))}</p>")
        elif item:
            add("ul" if item.group(1) in "-*" else "ol", _inline(item.group(2)))
        elif line.startswith("|"):
            add("table", line)
        else:
            # two trailing spaces are a Markdown line break
            add("p", _inline(line) + ("<br>" if raw.endswith("  ") else ""))
    close()
    title = html.escape(_XML_ILLEGAL.sub("", report["title"].strip() or report["question"]))
    return _HTML_HEAD.format(title=title) + "\n".join(out) + "\n</body>\n</html>\n"


def write_pdf(report: dict[str, Any], path: Path) -> None:
    """Write the report as a PDF at `path` by printing the HTML page with a headless browser.

    Needs Chrome, Chromium, Edge or Brave installed; no Python package. The browser gets
    a throwaway profile and a page that can load nothing, so it makes no request for the
    report's content.
    """
    browser = next((found for name in _BROWSERS if (found := shutil.which(name))), None)
    if browser is None:
        raise RunError("PDF output needs Chrome, Chromium, Edge or Brave to print the report; "
                       "none was found. Use --format html and print it from any browser.")
    with tempfile.TemporaryDirectory() as scratch:
        page, printed = Path(scratch, "report.html"), Path(scratch, "report.pdf")
        page.write_text(to_html(report), encoding="utf-8")
        try:
            # Both spellings of "no header or footer": the flag was renamed in Chrome 112.
            subprocess.run(
                [browser, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                 "--print-to-pdf-no-header", f"--user-data-dir={Path(scratch, 'profile')}",
                 f"--print-to-pdf={printed}", page.as_uri()],
                check=True, capture_output=True, timeout=120)
        except (OSError, subprocess.SubprocessError) as exc:
            raise RunError(f"{Path(browser).name} could not print the report: {exc}") from exc
        if not printed.is_file():
            raise RunError(f"{Path(browser).name} ran but wrote no PDF")
        shutil.copyfile(printed, path)


def _inline(text: str) -> str:
    """Escape one line of report Markdown and turn its links, footnote marks, bold,
    emphasis and code spans into HTML."""
    out = html.escape(_XML_ILLEGAL.sub("", text))
    for pattern, replacement in _INLINE:
        out = pattern.sub(replacement, out)
    return out


def write_docx(report: dict[str, Any], path: Path) -> None:
    """Write the report as a Word file at `path` (needs the `docx` extra)."""
    try:
        from docx import Document
    except ImportError as exc:
        raise RunError("Word output needs: pip install 'resnyn[docx]'") from exc
    document = Document()
    # ponytail: converts the Markdown line by line; inline Markdown (bold, links, tables)
    # stays literal. Build from the report structure if Word output needs real formatting.
    for line in to_markdown(report).splitlines():
        # XML cannot hold control characters, and source titles are third-party text.
        line = _XML_ILLEGAL.sub("", _FOOTNOTE_REF.sub(r"[\1]", line)).strip()
        if line.startswith("## "):
            document.add_heading(line[3:], level=2)
        elif line.startswith("# "):
            document.add_heading(line[2:], level=0)
        elif line.startswith("- "):
            document.add_paragraph(line[2:], style="List Bullet")
        elif line:
            document.add_paragraph(line)
    document.save(str(path))


def _source_link(source: dict[str, Any]) -> str:
    """A source as a Markdown link, or its title or id when it has no URL."""
    label = source["title"] or source["url"] or source["id"]
    return f"[{label}]({source['url']})" if source["url"] else label


def _cited_ids(text: str) -> list[str]:
    """Claim ids cited in `text`, in order, with repeats."""
    return [part.strip() for m in _CITE.finditer(text) for part in m.group(1).split(",")]


def _sentences(body: str) -> list[str]:
    """The statement sentences in `body`, whitespace collapsed, citations left in.

    Headings, tables and code are skipped, and so are sentences under MIN_SENTENCE_WORDS.
    A citation placed after the full stop ("... fast. [c1]") stays with its sentence,
    because the splitter only breaks before a capital letter or digit.
    """
    out: list[str] = []
    for paragraph in re.split(r"\n\s*\n", _CODE_BLOCK.sub("", body)):
        paragraph = paragraph.strip()
        if paragraph.startswith(("#", "|")):
            continue
        out += [" ".join(sentence.split())
                for sentence in textutil._SENTENCE_END.split(paragraph)
                if len(_CITE.sub("", sentence).split()) >= MIN_SENTENCE_WORDS]
    return out


def _quality_line(stats: dict[str, Any]) -> str:
    """One-sentence summary of how well-grounded the run is."""
    rate = stats["support_rate"]
    rate_text = f"{rate:.0%} of judged claims supported" if rate is not None else "no claims judged"
    return (
        f"{stats['claims']} claims from {stats['independent_documents']} independent sources "
        f"across {stats['domains']} domains; {rate_text}; "
        f"{stats['claims_single_source']} claims rest on a single source; "
        f"{stats['open_questions']} open questions."
    )


def _one_line(text: str, limit: int = 300) -> str:
    """Collapse whitespace and shorten a quote for a footnote."""
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"
