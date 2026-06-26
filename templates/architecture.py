"""Architecture template - conventional technical architecture document."""

SECTIONS = [
    {
        "name": "Document Metadata",
        "fields": ["summary"],
        "instruction": (
            "Write a metadata block for an architecture document. Include Owner, Status, "
            "Last Updated, and Related Docs. Use placeholders when values are missing. "
            "Do not include a section heading - just the content."
        ),
    },
    {
        "name": "Overview",
        "fields": ["summary", "technical_approach"],
        "instruction": (
            "Summarize the system, its purpose, and the main architectural idea. Keep it concise "
            "and technical enough for engineers and reviewers. Do not include a section heading."
        ),
    },
    {
        "name": "Context",
        "fields": ["problem_statement", "target_users", "existing_solutions"],
        "instruction": (
            "Explain where this system fits in the larger product, platform, or ecosystem. "
            "Mention upstream and downstream systems if known. Use placeholders for unknown context. "
            "Do not include a section heading."
        ),
    },
    {
        "name": "Goals and Constraints",
        "fields": ["summary", "technical_approach", "open_questions"],
        "instruction": (
            "List design goals, technical constraints, business constraints, and assumptions. "
            "Separate facts, assumptions, and open constraints. Do not include a section heading."
        ),
    },
    {
        "name": "High-Level Architecture",
        "fields": ["technical_approach", "key_components"],
        "instruction": (
            "Describe the major components and how they relate. If a diagram is available in the "
            "context, reference it. Include a concise end-to-end flow. Do not include a section heading."
        ),
    },
    {
        "name": "Component Breakdown",
        "fields": ["key_components", "technical_approach", "external_dependencies"],
        "instruction": (
            "For each major component, document responsibility, inputs, outputs, dependencies, "
            "and failure modes. Use a table if it improves clarity. Do not include a section heading."
        ),
    },
    {
        "name": "Data Flow",
        "fields": ["technical_approach", "key_components"],
        "instruction": (
            "Explain how data moves through the system from start to finish. Include ingress, "
            "processing, storage, external calls, outputs, and error paths. Do not include a heading."
        ),
    },
    {
        "name": "API Design",
        "fields": ["technical_approach", "external_dependencies"],
        "instruction": (
            "Document APIs, request and response shapes, authentication, error handling, versioning, "
            "and rate limits where known. Use placeholders for missing endpoint details. "
            "Do not include a section heading."
        ),
    },
    {
        "name": "Data Model",
        "fields": ["technical_approach", "key_components"],
        "instruction": (
            "Describe entities, tables, objects, indexes, relationships, retention, and ownership. "
            "Clearly mark inferred or missing details. Do not include a section heading."
        ),
    },
    {
        "name": "Infrastructure",
        "fields": ["external_dependencies", "technical_approach"],
        "instruction": (
            "Cover cloud services, compute, storage, networking, queues, secrets, and deployment "
            "topology. Include environment variables and permissions when relevant. "
            "Do not include a section heading."
        ),
    },
    {
        "name": "Security Architecture",
        "fields": ["technical_approach", "external_dependencies", "key_components"],
        "instruction": (
            "Summarize authentication, authorization, encryption, secrets, IAM, isolation, audit logs, "
            "and data boundaries. Include security assumptions and risks. Do not include a heading."
        ),
    },
    {
        "name": "Scalability and Performance",
        "fields": ["technical_approach", "external_dependencies"],
        "instruction": (
            "Describe expected load, bottlenecks, caching, rate limits, concurrency, and scaling strategy. "
            "Use concrete numbers when available and placeholders otherwise. Do not include a heading."
        ),
    },
    {
        "name": "Reliability and Failure Handling",
        "fields": ["technical_approach", "open_questions", "external_dependencies"],
        "instruction": (
            "Cover retries, timeouts, idempotency, fallbacks, partial failures, disaster recovery, "
            "and operational failure modes. Do not include a section heading."
        ),
    },
    {
        "name": "Observability",
        "fields": ["technical_approach", "key_components"],
        "instruction": (
            "Define logs, metrics, traces, alerts, dashboards, and audit events. Include what should "
            "be monitored during rollout and steady state. Do not include a section heading."
        ),
    },
    {
        "name": "Alternatives Considered",
        "fields": ["existing_solutions", "technical_approach", "external_dependencies", "open_questions"],
        "instruction": (
            "Explain rejected designs, competing approaches, and tradeoffs. Separate source-backed "
            "facts, assumptions, and recommendations. Do not include a section heading."
        ),
    },
    {
        "name": "Migration or Rollout Plan",
        "fields": ["technical_approach", "external_dependencies"],
        "instruction": (
            "Describe how the architecture will be introduced safely, including migration, compatibility, "
            "feature flags, rollback, and validation. Do not include a section heading."
        ),
    },
    {
        "name": "Open Questions",
        "fields": ["open_questions"],
        "instruction": (
            "List unresolved technical decisions. For each, explain what decision it blocks and who "
            "should resolve it if known. Do not include a section heading."
        ),
    },
]
