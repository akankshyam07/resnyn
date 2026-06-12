"""Feature Ticket template — actionable ticket list for coding agents."""

SECTIONS = [
    {
        "name": "Epic Summary",
        "fields": ["summary", "problem_statement"],
        "instruction": (
            "You are a senior engineer writing a ticket epic for a coding agent. "
            "Write a 2-3 sentence Epic Summary that states: "
            "what is being built, what problem it solves, and what 'done' looks like. "
            "Be concrete — a coding agent should know exactly what it is building. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "Ticket List",
        "fields": ["key_components", "technical_approach", "external_dependencies"],
        "instruction": (
            "You are a senior engineer writing tickets for a coding agent. "
            "Break the work into 5-10 discrete, sequenced implementation tickets. "
            "\n"
            "Each ticket MUST include:\n"
            "- **Title**: short imperative (e.g. 'Implement ResearchMemory.save()')\n"
            "- **Files to create or edit**: exact filenames (e.g. memory/store.py, config.py)\n"
            "- **Function signatures to add**: exact Python signatures with type hints\n"
            "- **Acceptance criteria**: 1-3 testable conditions starting with 'Given/When/Then'\n"
            "- **Complexity**: XS / S / M / L\n"
            "- **Depends on**: ticket numbers this must follow (or 'none')\n"
            "\n"
            "Rules:\n"
            "- Sequence tickets so earlier tickets never depend on later ones\n"
            "- No ticket should touch more than 3 files\n"
            "- Do not write vague criteria like 'works correctly' — be specific\n"
            "\n"
            "Format: numbered list, one ticket per item with sub-bullets for each field. "
            "Do not include a section heading — just the content."
        ),
    },
]
