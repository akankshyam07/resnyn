"""Frontend spec template - conventional UI behavior and state specification."""

SECTIONS = [
    {
        "name": "Document Metadata",
        "fields": ["summary"],
        "instruction": (
            "Write a metadata block for a frontend specification. Include Owner, Status, "
            "Last Updated, and Related Docs. Use placeholders for missing values. "
            "Do not include a section heading - just the content."
        ),
    },
    {
        "name": "Overview",
        "fields": ["summary", "problem_statement"],
        "instruction": (
            "Describe the UI feature, page, or workflow. Explain what users can accomplish and "
            "what problem the interface solves. Do not include a section heading."
        ),
    },
    {
        "name": "User Goals",
        "fields": ["target_users", "problem_statement"],
        "instruction": (
            "Explain what each user type should be able to accomplish. Keep goals outcome-oriented "
            "and separate them from implementation details. Do not include a section heading."
        ),
    },
    {
        "name": "Screens and Routes",
        "fields": ["key_components", "technical_approach"],
        "instruction": (
            "List pages, routes, modals, drawers, tabs, and navigation behavior. For each screen, "
            "state purpose, route if known, entry points, and exit paths. Do not include a heading."
        ),
    },
    {
        "name": "Layout Structure",
        "fields": ["technical_approach", "key_components"],
        "instruction": (
            "Describe page layout, regions, hierarchy, and responsive behavior. Mention desktop, "
            "tablet, and mobile differences where known. Do not include a section heading."
        ),
    },
    {
        "name": "Components",
        "fields": ["key_components", "technical_approach"],
        "instruction": (
            "For each UI component, include purpose, props or data needed, states, events or actions, "
            "and error handling. Use placeholders for unknown props. Do not include a heading."
        ),
    },
    {
        "name": "User Flows",
        "fields": ["target_users", "technical_approach"],
        "instruction": (
            "Describe primary, secondary, and edge-case flows as numbered steps. Name specific UI "
            "elements and transitions when possible. Do not include a section heading."
        ),
    },
    {
        "name": "Data Requirements",
        "fields": ["external_dependencies", "technical_approach"],
        "instruction": (
            "List APIs, fields, loading behavior, polling, caching, refresh behavior, and optimistic "
            "updates if relevant. Clearly mark missing API details. Do not include a heading."
        ),
    },
    {
        "name": "UI States",
        "fields": ["technical_approach", "open_questions"],
        "instruction": (
            "Specify loading, empty, success, error, disabled, permission denied, and partial-data "
            "states. Include expected copy or placeholders where copy is unknown. Do not include a heading."
        ),
    },
    {
        "name": "Validation Rules",
        "fields": ["technical_approach"],
        "instruction": (
            "Document form validation, input constraints, error messages, client/server validation split, "
            "and submit behavior. Use placeholders for missing field limits. Do not include a heading."
        ),
    },
    {
        "name": "Interaction Details",
        "fields": ["technical_approach", "key_components"],
        "instruction": (
            "Describe clicks, hovers, keyboard behavior, filters, sorting, search, pagination, navigation, "
            "and destructive action confirmations. Do not include a section heading."
        ),
    },
    {
        "name": "Accessibility Requirements",
        "fields": ["target_users", "technical_approach"],
        "instruction": (
            "Cover keyboard support, ARIA labels, contrast, focus states, screen reader behavior, "
            "and WCAG expectations. Include how to verify each requirement. Do not include a heading."
        ),
    },
    {
        "name": "Responsive Behavior",
        "fields": ["technical_approach"],
        "instruction": (
            "Explain desktop, tablet, and mobile differences. Include layout changes, navigation changes, "
            "and component behavior at smaller widths. Do not include a section heading."
        ),
    },
    {
        "name": "Analytics and Events",
        "fields": ["summary", "technical_approach"],
        "instruction": (
            "List product analytics events or telemetry. For each event, include trigger, properties, "
            "and why it matters. Use placeholders when event names are unknown. Do not include a heading."
        ),
    },
    {
        "name": "Dependencies",
        "fields": ["external_dependencies", "key_components"],
        "instruction": (
            "Mention design system, icons, API dependencies, feature flags, permissions, and related teams. "
            "Call out blockers separately. Do not include a section heading."
        ),
    },
    {
        "name": "Open Questions",
        "fields": ["open_questions"],
        "instruction": (
            "List unresolved UX, design, data, and product decisions. For each, state the decision it blocks. "
            "Do not include a section heading."
        ),
    },
]
