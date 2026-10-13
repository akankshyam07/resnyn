"""Research template - conventional research report."""

SECTIONS = [
    {
        "name": "Document Metadata",
        "fields": ["summary"],
        "instruction": (
            "Write a metadata block for a research report. Include Owner, Status, Last Updated, "
            "and Related Docs. Use placeholders for missing values. Do not include a section heading."
        ),
    },
    {
        "name": "Executive Summary",
        "fields": ["summary", "problem_statement"],
        "instruction": (
            "Summarize the most important findings and recommendation in 2-4 concise paragraphs. "
            "Separate evidence-based findings from judgment. Do not include a section heading."
        ),
    },
    {
        "name": "Research Question",
        "fields": ["problem_statement", "summary"],
        "instruction": (
            "State the question this research is trying to answer. Include the decision or action "
            "the research should support. Do not include a section heading."
        ),
    },
    {
        "name": "Scope",
        "fields": ["summary", "open_questions"],
        "instruction": (
            "Define what was researched and what was not. Include time, source, vendor, product, "
            "or technical boundaries where relevant. Do not include a section heading."
        ),
    },
    {
        "name": "Methodology",
        "fields": ["sources", "open_questions"],
        "instruction": (
            "Explain how information was collected and evaluated. Mention source types, primary-source "
            "preference, follow-up search for evidence gaps, and any limitations in the research process. "
            "Do not include a section heading."
        ),
    },
    {
        "name": "Key Findings",
        "fields": ["summary", "technical_approach", "external_dependencies"],
        "instruction": (
            "List the most important findings with supporting evidence. Clearly mark uncertainty. "
            "Include citations or source references where available in the context. Do not include a heading."
        ),
    },
    {
        "name": "Detailed Analysis",
        "fields": ["technical_approach", "key_components", "external_dependencies", "open_questions"],
        "instruction": (
            "Break down the topic into logical analysis sections. Explain mechanisms, tradeoffs, "
            "dependencies, constraints, practical implications, and unresolved assumptions. "
            "Do not include a section heading."
        ),
    },
    {
        "name": "Comparison Table",
        "fields": ["existing_solutions", "external_dependencies"],
        "instruction": (
            "Compare options, vendors, tools, architectures, or approaches. Use a table with useful "
            "criteria such as strengths, weaknesses, cost, complexity, maturity, and fit. "
            "Do not include a section heading."
        ),
    },
    {
        "name": "Pros and Cons",
        "fields": ["existing_solutions", "technical_approach"],
        "instruction": (
            "Summarize strengths and weaknesses of the main option or options. Keep pros and cons "
            "balanced and evidence-based. Do not include a section heading."
        ),
    },
    {
        "name": "Risks and Limitations",
        "fields": ["open_questions", "technical_approach", "sources"],
        "instruction": (
            "Describe uncertainty, gaps, outdated information, weak evidence, security risks, operational "
            "risks, and research limitations. Do not include a section heading."
        ),
    },
    {
        "name": "Recommendation",
        "fields": ["summary", "technical_approach", "existing_solutions"],
        "instruction": (
            "Give a clear recommendation and explain why. Include conditions, caveats, and what would "
            "change the recommendation. Do not include a section heading."
        ),
    },
    {
        "name": "Implementation Considerations",
        "fields": ["technical_approach", "external_dependencies", "key_components"],
        "instruction": (
            "Mention what would be needed to act on the research: dependencies, teams, APIs, tests, "
            "migration, rollout, security review, and operational needs. Do not include a heading."
        ),
    },
    {
        "name": "Sources",
        "fields": ["sources"],
        "instruction": (
            "List links, papers, docs, articles, videos, and notes used as sources. Keep source references "
            "clear and do not invent missing URLs. Do not include a section heading."
        ),
    },
    {
        "name": "Open Questions",
        "fields": ["open_questions"],
        "instruction": (
            "List areas needing follow-up research. For each question, explain why it remains open "
            "and what evidence would resolve it. Do not include a section heading."
        ),
    },
]
