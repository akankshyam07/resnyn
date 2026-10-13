"""Feature ticket template - conventional implementation-ready ticket."""

SECTIONS = [
    {
        "name": "Document Metadata",
        "fields": ["summary"],
        "instruction": (
            "Write a metadata block for a feature ticket. Include Owner, Status, Last Updated, "
            "and Related Docs. Use placeholders for missing values. Do not include a section heading."
        ),
    },
    {
        "name": "Summary",
        "fields": ["summary", "problem_statement"],
        "instruction": (
            "Write one short paragraph describing the work. Include what needs to be built and "
            "the expected outcome. Do not include a section heading."
        ),
    },
    {
        "name": "Background",
        "fields": ["problem_statement", "target_users"],
        "instruction": (
            "Explain why this work is needed. Include user/customer context and any relevant prior "
            "research or decision context. Do not include a section heading."
        ),
    },
    {
        "name": "User Story",
        "fields": ["target_users", "summary"],
        "instruction": (
            "Write one or more user stories using: 'As a <user>, I want <capability>, so that <benefit>.' "
            "Use placeholders when the user type or benefit is unknown. Do not include a heading."
        ),
    },
    {
        "name": "Requirements",
        "fields": ["technical_approach", "key_components"],
        "instruction": (
            "List specific functional requirements. Keep each item concrete, testable, and scoped to "
            "one behavior. Do not include a section heading."
        ),
    },
    {
        "name": "Acceptance Criteria",
        "fields": ["summary", "technical_approach", "open_questions"],
        "instruction": (
            "Write clear pass/fail criteria using 'Given <context>, when <action>, then <expected result>.' "
            "Include happy path, error path, and permission or edge cases where relevant. "
            "Do not include a section heading."
        ),
    },
    {
        "name": "Technical Notes",
        "fields": ["technical_approach", "external_dependencies", "key_components"],
        "instruction": (
            "Mention implementation hints, APIs, schemas, services, migrations, dependencies, constraints, "
            "and risks. Keep it helpful but do not turn the ticket into a full architecture document. "
            "Do not include a section heading."
        ),
    },
    {
        "name": "UX Notes",
        "fields": ["target_users", "technical_approach"],
        "instruction": (
            "Mention design, copy, UI states, accessibility, frontend behavior, and empty/error states "
            "if applicable. Use placeholders for missing designs. Do not include a heading."
        ),
    },
    {
        "name": "Edge Cases",
        "fields": ["open_questions", "technical_approach"],
        "instruction": (
            "List important edge cases and expected behavior. Include malformed input, permission denied, "
            "partial failure, retries, empty data, and timeout cases when relevant. Do not include a heading."
        ),
    },
    {
        "name": "Dependencies",
        "fields": ["external_dependencies", "key_components"],
        "instruction": (
            "Mention blockers, related tickets, APIs, permissions, migrations, vendors, and infrastructure. "
            "Separate blockers from normal dependencies. Do not include a section heading."
        ),
    },
    {
        "name": "Testing Requirements",
        "fields": ["technical_approach", "open_questions"],
        "instruction": (
            "List unit, integration, API, UI, security, and regression tests needed. Each test should "
            "describe what behavior it verifies. Do not include a section heading."
        ),
    },
    {
        "name": "Definition of Done",
        "fields": ["summary", "technical_approach"],
        "instruction": (
            "Describe what must be true before the ticket is complete. Include implementation, tests, "
            "review, documentation, monitoring, and rollout checks where relevant. Do not include a heading."
        ),
    },
]
