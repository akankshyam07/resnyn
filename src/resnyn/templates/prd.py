"""PRD template - conventional Product Requirements Document."""

SECTIONS = [
    {
        "name": "Document Metadata",
        "fields": ["summary"],
        "instruction": (
            "Write a metadata block for a PRD. Include Owner, Status, Last Updated, "
            "and Related Docs. Use placeholders like <Owner>, Draft, <YYYY-MM-DD>, "
            "and <Related Docs> when the source material does not provide values. "
            "Do not include a section heading - just the content."
        ),
    },
    {
        "name": "Overview",
        "fields": ["summary", "problem_statement"],
        "instruction": (
            "Write a PRD Overview in 3-6 clear sentences. Explain what is being built, "
            "why it matters now, and the expected product outcome. Keep it product-focused, "
            "not implementation-heavy. Do not include a section heading - just the content."
        ),
    },
    {
        "name": "Problem Statement",
        "fields": ["problem_statement", "target_users"],
        "instruction": (
            "Explain the user or customer problem clearly. Name who is affected, what pain "
            "they experience, and what happens if the problem is not solved. Mark unknowns "
            "with placeholders instead of guessing. Do not include a section heading."
        ),
    },
    {
        "name": "Goals",
        "fields": ["summary", "target_users"],
        "instruction": (
            "List the primary outcomes this feature or product should achieve. Use concise, "
            "measurable bullets where possible. Separate outcomes from implementation tasks. "
            "Do not include a section heading."
        ),
    },
    {
        "name": "Non-Goals",
        "fields": ["open_questions", "summary"],
        "instruction": (
            "List what is intentionally out of scope for this version. For each non-goal, "
            "state a short rationale such as deferred, owned by another team, too risky, "
            "or not needed for launch. Do not include a section heading."
        ),
    },
    {
        "name": "Target Users",
        "fields": ["target_users"],
        "instruction": (
            "Describe the user personas, customer types, or internal teams affected. For each, "
            "state their need, context, and desired outcome. Do not invent personas not supported "
            "by the source material. Do not include a section heading."
        ),
    },
    {
        "name": "Use Cases",
        "fields": ["target_users", "technical_approach"],
        "instruction": (
            "Describe the main workflows or scenarios the product must support. Include primary "
            "and secondary use cases. Keep each use case practical and user-facing. "
            "Do not include a section heading."
        ),
    },
    {
        "name": "User Stories",
        "fields": ["target_users", "summary"],
        "instruction": (
            "Write user stories using the format: 'As a <user>, I want <capability>, "
            "so that <benefit>.' Include only stories implied by the research. "
            "Do not include a section heading."
        ),
    },
    {
        "name": "Functional Requirements",
        "fields": ["technical_approach", "key_components"],
        "instruction": (
            "List what the system must do. Each requirement should be specific, testable, "
            "and scoped to one behavior. Add P0/P1/P2 priority labels when possible. "
            "Do not include a section heading."
        ),
    },
    {
        "name": "Non-Functional Requirements",
        "fields": ["technical_approach", "external_dependencies"],
        "instruction": (
            "Cover performance, reliability, scalability, usability, security, compliance, "
            "and availability. Use concrete targets when available; otherwise use placeholders "
            "like <latency target> or <availability target>. Do not include a section heading."
        ),
    },
    {
        "name": "User Experience Requirements",
        "fields": ["target_users", "technical_approach"],
        "instruction": (
            "Describe expected UX behavior, UI states, empty states, error states, permission "
            "states, and accessibility needs. Keep this distinct from backend requirements. "
            "Do not include a section heading."
        ),
    },
    {
        "name": "Data Requirements",
        "fields": ["technical_approach", "external_dependencies"],
        "instruction": (
            "Describe inputs, outputs, schemas, stored data, retention, audit needs, and data "
            "ownership. Use placeholders for missing schema or retention details. "
            "Do not include a section heading."
        ),
    },
    {
        "name": "Success Metrics",
        "fields": ["summary", "target_users", "technical_approach"],
        "instruction": (
            "Define measurable outcomes. For each metric, include metric name, baseline if known, "
            "target, and how it will be measured. Do not include a section heading."
        ),
    },
    {
        "name": "Dependencies",
        "fields": ["external_dependencies", "key_components"],
        "instruction": (
            "List internal systems, APIs, teams, vendors, permissions, and infrastructure required. "
            "Call out blockers separately from normal dependencies. Do not include a section heading."
        ),
    },
    {
        "name": "Risks and Mitigations",
        "fields": ["open_questions", "technical_approach", "external_dependencies"],
        "instruction": (
            "Describe known product, technical, security, operational, and adoption risks. "
            "For each risk, include impact, likelihood if known, and mitigation. "
            "Do not include a section heading."
        ),
    },
    {
        "name": "Rollout Plan",
        "fields": ["technical_approach", "external_dependencies"],
        "instruction": (
            "Explain launch phases, feature flags, migration needs, beta users, monitoring, "
            "rollback, and communication plan. Use placeholders where launch details are unknown. "
            "Do not include a section heading."
        ),
    },
    {
        "name": "Open Questions",
        "fields": ["open_questions"],
        "instruction": (
            "List unresolved questions that block or influence implementation. For each question, "
            "state the owner if known and the decision it affects. Do not include a section heading."
        ),
    },
]
