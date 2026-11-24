"""Result shapes of the MCP tools, and of report.json, as TypedDicts.

FastMCP turns each tool's return annotation into its MCP `outputSchema`, so these are the
contract a client validates `structuredContent` against. They stay plain dicts at runtime.
Extra keys are allowed (ledger entries carry source metadata); every key listed here is
always present.
"""

from typing import Any, Literal

# pydantic refuses typing.TypedDict before Python 3.12; typing_extensions arrives with it.
from typing_extensions import TypedDict

Verdict = Literal["supported", "partial", "unsupported"]


class DoctorResult(TypedDict):
    """Configuration report from doctor."""
    checks: dict[str, str]
    extras: dict[str, bool]
    ready: bool


class HistoryEntry(TypedDict):
    """One past v0.1 research run from the memory store."""
    topic: str
    timestamp: str
    summary: str


class ProfileSection(TypedDict):
    """One section a report profile expects."""
    heading: str
    purpose: str


class Profile(TypedDict):
    """A report profile: the section headings finish_run will look for."""
    name: str
    description: str
    sections: list[ProfileSection]


class StartRunResult(TypedDict):
    """A new run and the playbook to follow. profile is null when none was asked for."""
    run_id: str
    run_dir: str
    playbook: str
    profile: Profile | None


class OutlineSection(TypedDict):
    """One report section: a sub-question claims attach to."""
    id: str
    heading: str
    question: str


class WebResult(TypedDict):
    """One web search hit; content is an untrusted snippet."""
    url: str
    title: str
    content: str
    score: float


class DocumentHandle(TypedDict):
    """A stored source: ids, flags and a short untrusted preview, never the whole text."""
    doc_id: str
    title: str
    url: str
    chars: int
    passages: int
    published: str
    duplicate_of: str | None
    near_duplicate_of: str | None
    cached_at: str
    preview: str


class SkippedFile(TypedDict):
    """A local file add_files could not store."""
    path: str
    reason: str


class AddFilesResult(TypedDict):
    """Outcome of add_files."""
    added: list[DocumentHandle]
    skipped: list[SkippedFile]
    truncated: bool


class PassageHit(TypedDict):
    """A ranked passage; text is untrusted and is where quotes are copied from."""
    id: str
    doc_id: str
    start: int
    end: int
    score: float
    text: str


class Evidence(TypedDict):
    """A verified quote: its offsets in the stored document and how it matched."""
    doc_id: str
    passage_id: str | None
    quote: str
    start: int
    end: int
    match: Literal["exact", "normalised"]


class Claim(TypedDict):
    """A ledger claim. verdict is null until record_verdict is called."""
    id: str
    text: str
    evidence: list[Evidence]
    independent_sources: int
    section: str
    verifiable: bool
    stance: str
    contradicts: list[str]
    verdict: Verdict | None
    verdict_note: str
    created_at: str


class SourcedEvidence(Evidence):
    """Evidence with the source it came from, for writing a section."""
    url: str
    title: str


class SectionClaim(Claim):
    """A claim as get_section_evidence returns it."""
    evidence: list[SourcedEvidence]  # type: ignore[misc]


class OpenQuestion(TypedDict):
    """A gap the research could not close."""
    id: str
    question: str
    reason: str


class SectionSufficiency(TypedDict):
    """Whether one outline section has enough evidence to write."""
    id: str
    heading: str
    claims: int
    supported_claims: int
    independent_sources: int
    stances: list[str]
    ready: bool
    missing: list[str]


class SufficiencyResult(TypedDict):
    """check_sufficiency: ready only when every section is."""
    ready: bool
    sections: list[SectionSufficiency]
    claims_without_section: int
    open_questions: int
    note: str


class Stats(TypedDict):
    """Ledger counts and quality metrics. support_rate is null until a claim is judged."""
    support_rate: float | None
    uncited_documents: int
    contradictions: int
    documents: int
    independent_documents: int
    domains: int
    passages: int
    claims: int
    claims_unjudged: int
    claims_single_source: int
    claims_supported: int
    claims_partial: int
    claims_unsupported: int
    open_questions: int


class DocumentSummary(TypedDict):
    """A stored source as get_run lists it."""
    id: str
    title: str
    url: str
    published: str | None
    near_duplicate_of: str | None


class ClaimSummary(TypedDict):
    """A claim as get_run lists it: text, verdict and the documents it cites."""
    id: str
    text: str
    section: str | None
    verdict: Verdict | None
    docs: list[str]


class RunState(TypedDict):
    """Compact state of a run, for resuming."""
    manifest: dict[str, Any]
    outline: list[OutlineSection]
    documents: list[DocumentSummary]
    claims: list[ClaimSummary]
    open_questions: list[OpenQuestion]
    stats: Stats


class RunSummary(TypedDict):
    """One row of list_runs."""
    run_id: str | None
    question: str | None
    status: str | None
    created_at: str | None


class PastEvidence(TypedDict):
    """A quote a past run verified, with its source; quote is untrusted."""
    url: str
    title: str
    quote: str


class PastClaim(TypedDict):
    """A supported or partial claim from a finished run, ranked against a query."""
    run_id: str
    question: str
    claim_id: str
    text: str
    verdict: Verdict
    evidence: list[PastEvidence]
    score: float
    in_run: bool


class PastPassage(TypedDict):
    """The best passage of a source a finished run stored; title and text are untrusted."""
    run_id: str
    question: str
    url: str
    title: str
    passage_id: str
    text: str
    score: float
    in_run: bool


class FinishResult(TypedDict):
    """Paths of the rendered report, final stats and warnings to show the user.

    A dry run writes no report: the paths are empty and `finished` is false.
    """
    report_md: str
    report_json: str
    finished: bool
    stats: Stats
    warnings: list[str]


# ── report.json ──────────────────────────────────────────────────────────────

class ReportStatement(TypedDict):
    """One statement sentence of the prose and the ledger claims it cites (none: uncited)."""
    text: str
    claims: list[str]


class ReportSection(TypedDict):
    """A written section. sources are the independent documents its cited claims rest on."""
    heading: str
    body: str
    sentences: int
    uncited_sentences: list[str]
    sources: list[str]
    statements: list[ReportStatement]


class ReportClaim(Claim):
    """A cited claim with its footnote number; evidence holds the verified quotes."""
    number: int


class ReportSource(TypedDict):
    """A cited document and the claims that quote it. origin "fetch" means resnyn resolved
    the URL itself; "host" and "local" text was supplied to it."""
    id: str
    url: str
    title: str
    origin: str
    published: str | None
    near_duplicate_of: str | None
    claims: list[str]


class ReportProfile(TypedDict):
    """The run's report profile and the headings it expects that no section has."""
    name: str
    missing_sections: list[str]


class Report(TypedDict):
    """report.json: prose -> statements -> claims -> quotes -> sources, plus the checks."""
    schema_version: int
    run_id: str
    title: str
    question: str
    constraints: list[str]
    playbook: str
    profile: ReportProfile | None
    finished_at: str
    summary: str
    summary_statements: list[ReportStatement]
    sections: list[ReportSection]
    cited_claims: list[ReportClaim]
    sources: list[ReportSource]
    open_questions: list[OpenQuestion]
    documents: list[dict[str, Any]]
    stats: Stats
    warnings: list[str]
