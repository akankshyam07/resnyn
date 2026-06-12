"""PRD template — Product Requirements Document for human stakeholders."""

SECTIONS = [
    {
        "name": "Overview",
        "fields": ["summary", "problem_statement"],
        "instruction": (
            "You are a senior product manager. Write an Overview section for a PRD. "
            "Audience: executive stakeholders and engineering leads. "
            "Cover: what this product/feature does, the core problem it solves, and why now. "
            "Length: 2-3 paragraphs. No jargon. No bullet points. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "Problem Statement",
        "fields": ["problem_statement", "target_users"],
        "instruction": (
            "You are a senior product manager. Write a Problem Statement section for a PRD. "
            "Be concrete: name who is affected, quantify the pain where possible, "
            "and describe the cost of NOT solving this. "
            "Length: 1-3 paragraphs. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "Target Users & Jobs-to-be-Done",
        "fields": ["target_users"],
        "instruction": (
            "You are a senior product manager. Write a Target Users & Jobs-to-be-Done section. "
            "For each user type: name them, describe their core job-to-be-done in one sentence, "
            "and state what outcome they need from this product. "
            "Format: short intro paragraph, then a bullet per user type. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "Success Metrics",
        "fields": ["summary", "target_users", "technical_approach"],
        "instruction": (
            "You are a senior product manager. Write a Success Metrics section for a PRD. "
            "Define 3-5 specific, measurable metrics that indicate this product is succeeding. "
            "For each metric: state the metric, its current baseline (or 'unknown'), "
            "and the target threshold. "
            "Format: a numbered list. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "Functional Requirements",
        "fields": ["technical_approach", "key_components"],
        "instruction": (
            "You are a senior product manager. Write a Functional Requirements section for a PRD. "
            "List what the system MUST do. Each requirement should be: "
            "testable (can be verified by a QA engineer), "
            "scoped (no 'and' requirements — one thing per item), "
            "and prioritised (P0/P1/P2). "
            "Format: numbered list with priority label. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "Non-Functional Requirements",
        "fields": ["technical_approach", "external_dependencies"],
        "instruction": (
            "You are a senior product manager. Write a Non-Functional Requirements section. "
            "Cover: performance targets, scalability limits, reliability (uptime SLA), "
            "security requirements, and compliance constraints. "
            "Be specific with numbers: '< 2s p95 latency', 'supports 10k concurrent users'. "
            "Format: bullet list grouped by category. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "Out of Scope",
        "fields": ["open_questions", "summary"],
        "instruction": (
            "You are a senior product manager. Write an Out of Scope section. "
            "List things that are explicitly NOT included in this version. "
            "For each item, add a one-sentence rationale (deferred, different team, too risky). "
            "Format: bullet list. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "Open Questions",
        "fields": ["open_questions"],
        "instruction": (
            "You are a senior product manager. Write an Open Questions section for a PRD. "
            "List unresolved questions that must be answered before or during implementation. "
            "For each question: state it, identify who owns the answer, and note the deadline impact. "
            "Format: numbered list. "
            "Do not include a section heading — just the content."
        ),
    },
]
