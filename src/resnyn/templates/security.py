"""Security template - conventional security review and threat model."""

SECTIONS = [
    {
        "name": "Document Metadata",
        "fields": ["summary"],
        "instruction": (
            "Write a metadata block for a security review. Include Owner, Status, Last Updated, "
            "and Related Docs. Use placeholders for missing values. Do not include a section heading."
        ),
    },
    {
        "name": "Overview",
        "fields": ["summary", "technical_approach"],
        "instruction": (
            "Summarize the feature or system and why it needs security review. Keep the language direct "
            "and practical for security and engineering reviewers. Do not include a section heading."
        ),
    },
    {
        "name": "Scope",
        "fields": ["summary", "open_questions"],
        "instruction": (
            "Define what is included and excluded from the review. Include explicit exclusions and "
            "assumptions. Do not include a section heading."
        ),
    },
    {
        "name": "Assets",
        "fields": ["technical_approach", "external_dependencies", "key_components"],
        "instruction": (
            "List sensitive assets such as user data, credentials, tokens, secrets, models, prompts, "
            "logs, files, and infrastructure. Classify criticality where possible. Do not include a heading."
        ),
    },
    {
        "name": "Actors",
        "fields": ["target_users", "external_dependencies"],
        "instruction": (
            "Identify users, admins, services, third parties, attackers, and internal operators. "
            "State each actor's expected access or capability. Do not include a section heading."
        ),
    },
    {
        "name": "Trust Boundaries",
        "fields": ["technical_approach", "external_dependencies", "key_components"],
        "instruction": (
            "Describe where data or control crosses between users, services, accounts, networks, "
            "third parties, or privilege levels. Do not assume internal systems are trusted. "
            "Do not include a section heading."
        ),
    },
    {
        "name": "Data Classification",
        "fields": ["technical_approach", "external_dependencies"],
        "instruction": (
            "Classify data by sensitivity and explain storage, transmission, retention, and access. "
            "Use a table if clear. Do not include a section heading."
        ),
    },
    {
        "name": "Authentication",
        "fields": ["technical_approach", "external_dependencies"],
        "instruction": (
            "Describe identity verification, sessions, tokens, API keys, SSO, and service identities. "
            "Call out missing or assumed auth details. Do not include a section heading."
        ),
    },
    {
        "name": "Authorization",
        "fields": ["technical_approach", "key_components"],
        "instruction": (
            "Describe permissions, roles, access control, least privilege, and enforcement points. "
            "Include privilege escalation risks. Do not include a section heading."
        ),
    },
    {
        "name": "Secrets Management",
        "fields": ["technical_approach", "external_dependencies"],
        "instruction": (
            "Explain how secrets are stored, accessed, rotated, logged, and protected. Include risks "
            "around environment variables, local files, CI, and third-party services. Do not include a heading."
        ),
    },
    {
        "name": "Threat Model",
        "fields": ["summary", "technical_approach", "key_components"],
        "instruction": (
            "Use STRIDE: Spoofing, Tampering, Repudiation, Information disclosure, Denial of service, "
            "and Elevation of privilege. For each category, list concrete threats and affected assets. "
            "For AI or agent systems, include prompt injection, tool abuse, data exfiltration, identity "
            "chaining, and excessive permissions. Do not include a section heading."
        ),
    },
    {
        "name": "Security Controls",
        "fields": ["technical_approach", "external_dependencies"],
        "instruction": (
            "List preventive, detective, and corrective controls. Map each control to the risk or threat "
            "it reduces. Do not include a section heading."
        ),
    },
    {
        "name": "Logging and Auditability",
        "fields": ["technical_approach", "key_components"],
        "instruction": (
            "Define security logs, audit events, retention, alerting, and sensitive-data redaction. "
            "State what must not be logged. Do not include a section heading."
        ),
    },
    {
        "name": "Abuse Cases",
        "fields": ["technical_approach", "open_questions"],
        "instruction": (
            "Describe how the system could be misused by legitimate users, attackers, compromised services, "
            "or automated agents. Include expected mitigations. Do not include a section heading."
        ),
    },
    {
        "name": "Third-Party and Supply Chain Risk",
        "fields": ["external_dependencies", "existing_solutions"],
        "instruction": (
            "Mention vendors, packages, APIs, MCP servers, cloud services, dependency risks, and update "
            "or pinning concerns. Do not include a section heading."
        ),
    },
    {
        "name": "Residual Risk",
        "fields": ["open_questions", "technical_approach"],
        "instruction": (
            "Explain what risk remains after controls. Separate accepted risk, unresolved risk, and risk "
            "requiring leadership or security approval. Do not include a section heading."
        ),
    },
    {
        "name": "Security Test Plan",
        "fields": ["technical_approach", "open_questions"],
        "instruction": (
            "Include tests for authentication, permissions, injection, SSRF, secrets leakage, logging, "
            "dependency risk, and abuse paths. Make each test actionable. Do not include a section heading."
        ),
    },
    {
        "name": "Open Security Questions",
        "fields": ["open_questions"],
        "instruction": (
            "List unresolved security decisions. For each, state the risk it affects and who should resolve it. "
            "Do not include a section heading."
        ),
    },
]
