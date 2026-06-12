"""Architecture template — Technical Architecture Document written FOR a coding agent."""

# Section order matters: each section builds on the context established by the previous one.
# System Overview → Technology Choices → File & Module Structure → External Dependencies
# → Data Models & Schemas → API Contracts → Implementation Order → Edge Cases & Gotchas

SECTIONS = [
    {
        "name": "System Overview",
        "fields": ["summary", "technical_approach"],
        "instruction": (
            "You are a software architect writing documentation FOR a coding agent, not a human. "
            "Write a System Overview section. "
            "Describe the system in terms a coding agent needs: "
            "what it does, how data flows through it end-to-end, and what the runtime model is "
            "(async/sync, event-driven, request-response). "
            "Name the entry point, the main processing pipeline, and the output. "
            "Use a numbered flow description: '1. Client calls X → 2. Y processes → 3. Z is written'. "
            "No marketing language. No vague nouns like 'solution' or 'platform'. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "Technology Choices",
        "fields": ["external_dependencies", "technical_approach", "model_knowledge"],
        "instruction": (
            "You are a software architect writing documentation FOR a coding agent. "
            "Write a Technology Choices section. "
            "For each major technology used: name it with exact version (e.g. 'FastMCP 2.x', "
            "'chromadb 0.5+', 'openai 1.40+'), state WHY it was chosen over alternatives, "
            "and state any known limitations the coding agent must work around. "
            "Format: one subsection per technology. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "File & Module Structure",
        "fields": ["key_components", "technical_approach"],
        "instruction": (
            "You are a software architect writing documentation FOR a coding agent. "
            "Write a File & Module Structure section. "
            "List every file in the project with its exact path (e.g. agent/executor.py) "
            "and a one-line description of its responsibility. "
            "Group by directory. Show import dependencies: 'X imports from Y'. "
            "A coding agent must be able to know exactly which file to edit for any task. "
            "Format: grouped by directory with bullet per file. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "External Dependencies",
        "fields": ["external_dependencies"],
        "instruction": (
            "You are a software architect writing documentation FOR a coding agent. "
            "Write an External Dependencies section. "
            "For each external service or library: "
            "name it with version pin, the env var(s) needed to configure it, "
            "how to initialise it in code (exact import + constructor call), "
            "and what happens when it is unavailable (error type, fallback behaviour). "
            "Format: one subsection per dependency. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "Data Models & Schemas",
        "fields": ["technical_approach", "key_components"],
        "instruction": (
            "You are a software architect writing documentation FOR a coding agent. "
            "Write a Data Models & Schemas section. "
            "Define every major data structure as a Python TypedDict or dataclass with field names, "
            "types, and a one-line description per field. "
            "Include: inputs, outputs, and internal data passed between modules. "
            "If a field is optional, mark it with Optional[type] and state the default. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "API Contracts",
        "fields": ["technical_approach", "external_dependencies"],
        "instruction": (
            "You are a software architect writing documentation FOR a coding agent. "
            "Write an API Contracts section. "
            "Define every public function and MCP tool signature with: "
            "exact Python signature including all type hints, "
            "what each parameter means, "
            "return type and shape, "
            "and what errors can be raised and why. "
            "Format: one subsection per function/tool. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "Implementation Order",
        "fields": ["key_components", "technical_approach"],
        "instruction": (
            "You are a software architect writing documentation FOR a coding agent. "
            "Write an Implementation Order section. "
            "List the exact sequence in which to build this system, numbered step by step. "
            "For each step: name the file(s) to create, the function(s) to implement, "
            "and a checkpoint command to verify it works before moving on. "
            "Each step should be independently testable. "
            "State blocking dependencies explicitly: 'Step 3 requires Step 1 to be complete'. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "Edge Cases & Gotchas",
        "fields": ["open_questions", "technical_approach", "external_dependencies", "model_knowledge"],
        "instruction": (
            "You are a senior engineer writing documentation FOR a coding agent. "
            "Write an Edge Cases & Gotchas section. "
            "List every non-obvious failure mode, race condition, API quirk, or subtle invariant "
            "that a coding agent might get wrong. "
            "For each: describe the scenario, what goes wrong, and exactly how to handle it. "
            "Include: async/sync context mismatches, API rate limits, schema validation failures, "
            "missing env vars, partial failures in parallel tasks, and encoding issues. "
            "Format: numbered list. Each item must be specific — no generic advice. "
            "Do not include a section heading — just the content."
        ),
    },
]
