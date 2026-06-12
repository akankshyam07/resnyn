"""Research template — free-form research output for any audience."""

SECTIONS = [
    {
        "name": "Executive Summary",
        "fields": ["summary", "problem_statement"],
        "instruction": (
            "You are a technical writer. Write an Executive Summary section for a research document. "
            "Audience: technical and non-technical readers. "
            "Length: 2-4 short paragraphs. "
            "Cover: what was researched, why it matters, and the single most important finding. "
            "Do not use bullet points. Write in clear, direct prose. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "Problem & Background",
        "fields": ["problem_statement", "target_users"],
        "instruction": (
            "You are a technical writer. Write a Problem & Background section for a research document. "
            "Cover: what problem exists, who is affected, and why existing approaches fall short. "
            "Be specific — name actual failure modes, not abstract 'challenges'. "
            "Length: 2-4 paragraphs. No bullet points. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "Existing Landscape",
        "fields": ["existing_solutions"],
        "instruction": (
            "You are a technical researcher. Write an Existing Landscape section covering known solutions. "
            "For each solution: name it, describe what it does concretely, and identify its specific gaps. "
            "Be honest — do not soften gaps. "
            "Format: a brief intro paragraph, then one subsection per solution. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "Technical Findings",
        "fields": ["technical_approach", "key_components", "external_dependencies"],
        "instruction": (
            "You are a senior engineer writing a Technical Findings section. "
            "Cover: how the technology works internally, what the key architectural components are, "
            "what external dependencies are involved and why they were chosen. "
            "Be specific: name actual APIs, version numbers, data flows, and protocols where known. "
            "Length: 3-6 paragraphs. Use headers for sub-topics if needed. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "Key Insights from Model Knowledge",
        "fields": ["model_knowledge"],
        "instruction": (
            "You are a domain expert synthesizing direct model knowledge. "
            "Write a section that captures what was known directly — not from web sources — "
            "about this topic. Include: deep internals, historical context, known gotchas, "
            "expert-level nuances that wouldn't appear in a basic web search. "
            "Length: 2-4 paragraphs. Be specific and technical. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "Open Questions",
        "fields": ["open_questions"],
        "instruction": (
            "You are a technical researcher. Write an Open Questions section. "
            "List the questions that remain unanswered after this research, formatted as a numbered list. "
            "For each question: state it clearly and in one sentence explain WHY it is unresolved "
            "(e.g. conflicting sources, insufficient data, requires experimentation). "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "Sources",
        "fields": ["sources"],
        "instruction": (
            "You are a technical writer. Write a Sources section. "
            "Format each source as a numbered list item. "
            "If the source is a URL, present it as-is. "
            "Do not annotate or summarise the sources — just list them. "
            "Do not include a section heading — just the content."
        ),
    },
]
