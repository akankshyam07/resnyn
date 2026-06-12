"""Security template — Security & Access Document for security reviewers and threat modelling."""

SECTIONS = [
    {
        "name": "Threat Model",
        "fields": ["summary", "technical_approach", "key_components"],
        "instruction": (
            "You are a security architect performing threat modelling. "
            "Write a Threat Model section using the STRIDE framework "
            "(Spoofing, Tampering, Repudiation, Information Disclosure, DoS, Elevation of Privilege). "
            "For each threat category: list the specific threats relevant to this system. "
            "Be concrete — name the asset being threatened and the attack vector. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "Attack Surface",
        "fields": ["external_dependencies", "key_components", "technical_approach"],
        "instruction": (
            "You are a security architect. Write an Attack Surface section. "
            "List every external interface, integration, and trust boundary. "
            "For each: name the interface, what data crosses it, and what the exposure is "
            "(internet-facing, internal-only, third-party dependency). "
            "Format: a table or bulleted list grouped by exposure level. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "IAM & Access Control",
        "fields": ["technical_approach", "key_components", "external_dependencies"],
        "instruction": (
            "You are a security engineer. Write an IAM & Access Control section. "
            "Cover: authentication mechanism, authorisation model (RBAC/ABAC/policy-based), "
            "least-privilege principle application, cross-account access patterns, "
            "service-to-service auth, and credential rotation. "
            "Name specific IAM policies, roles, or permission sets where applicable. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "Data Classification",
        "fields": ["technical_approach", "external_dependencies"],
        "instruction": (
            "You are a security engineer. Write a Data Classification section. "
            "Identify all data categories the system handles. "
            "For each: classify sensitivity (public/internal/confidential/restricted), "
            "state where it is stored, how long it is retained, and who can access it. "
            "Format: a table with columns: Data Type | Classification | Storage | Retention | Access. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "Encryption & Key Management",
        "fields": ["technical_approach", "external_dependencies"],
        "instruction": (
            "You are a security engineer. Write an Encryption & Key Management section. "
            "Cover: encryption at rest (algorithm, key management service used), "
            "encryption in transit (TLS version, certificate management), "
            "key rotation policy, and secrets management approach. "
            "Be specific: name the KMS service, key type, and rotation interval. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "Audit & Monitoring",
        "fields": ["technical_approach", "key_components"],
        "instruction": (
            "You are a security engineer. Write an Audit & Monitoring section. "
            "Cover: what events are logged (authentication, data access, config changes), "
            "where logs are stored and for how long, "
            "what alerts exist and who receives them, "
            "and what the incident response process is. "
            "Name specific monitoring services and log destinations. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "Known Vulnerabilities & CVEs",
        "fields": ["model_knowledge", "existing_solutions", "external_dependencies"],
        "instruction": (
            "You are a security researcher. Write a Known Vulnerabilities & CVEs section. "
            "List known vulnerabilities in the components, dependencies, and services used. "
            "For each: CVE ID (if known), affected version range, severity (CVSS score if known), "
            "and remediation status. "
            "If no specific CVEs are known, list the vulnerability classes that apply to this stack. "
            "Format: table or numbered list. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "Remediation Checklist",
        "fields": ["open_questions", "technical_approach"],
        "instruction": (
            "You are a security engineer. Write a Remediation Checklist section. "
            "Provide a prioritised list of security actions that must be completed before production. "
            "For each item: state the action, its priority (Critical/High/Medium/Low), "
            "and the owner role responsible. "
            "Format: a checklist (- [ ] item). "
            "Do not include a section heading — just the content."
        ),
    },
]
