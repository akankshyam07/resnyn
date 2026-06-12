"""Frontend Spec template — specification for designers and frontend developers."""

SECTIONS = [
    {
        "name": "Product Overview",
        "fields": ["summary", "problem_statement"],
        "instruction": (
            "You are a product designer. Write a Product Overview section for a frontend spec. "
            "Audience: frontend engineers and UX designers. "
            "Cover: what the product does, the core user problem it solves, and the key UX principle. "
            "Length: 2 paragraphs. No jargon. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "User Flows",
        "fields": ["target_users", "technical_approach"],
        "instruction": (
            "You are a product designer. Write a User Flows section. "
            "For each user type: describe the primary flow as a numbered sequence of steps "
            "(e.g. 1. User opens dashboard → 2. Clicks 'New Research' → ...). "
            "Include happy path and at least one error/edge case path per flow. "
            "Keep steps concrete — name specific UI elements, not abstract actions. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "Screen Inventory",
        "fields": ["key_components", "technical_approach"],
        "instruction": (
            "You are a frontend architect. Write a Screen Inventory section. "
            "List every screen/page/view in the application. "
            "For each: name it, state its purpose in one sentence, and list its primary UI elements. "
            "Format: a bulleted list with sub-bullets for UI elements. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "Component Hierarchy",
        "fields": ["key_components"],
        "instruction": (
            "You are a frontend architect. Write a Component Hierarchy section. "
            "Define the React/Vue/framework component tree. "
            "Show parent-child relationships using indented list notation. "
            "For each component: name it (PascalCase), and describe its responsibility in 3-5 words. "
            "Example:\n"
            "- App\n"
            "  - Layout\n"
            "    - Sidebar (navigation tree)\n"
            "    - MainPanel (content area)\n"
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "State Management",
        "fields": ["technical_approach", "key_components"],
        "instruction": (
            "You are a frontend architect. Write a State Management section. "
            "Cover: what state management approach is used (Redux/Zustand/Context/etc.), "
            "what global state exists vs local component state, "
            "how async data fetching is handled (React Query, SWR, custom hooks), "
            "and how state is persisted across sessions if applicable. "
            "Be specific — name the library and describe the store shape. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "API Contracts",
        "fields": ["external_dependencies", "technical_approach"],
        "instruction": (
            "You are a frontend engineer. Write an API Contracts section. "
            "List every backend endpoint the frontend consumes. "
            "For each: method + path, request shape (key fields), response shape (key fields), "
            "auth mechanism, and error states the UI must handle. "
            "Format: one subsection per endpoint. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "Accessibility Requirements",
        "fields": ["target_users"],
        "instruction": (
            "You are a frontend engineer. Write an Accessibility Requirements section. "
            "Target standard: WCAG 2.1 AA. "
            "List specific requirements: keyboard navigation, screen reader support, "
            "colour contrast ratios, focus management, ARIA labelling. "
            "For each: state the requirement, the component it applies to, and how to verify it. "
            "Format: bullet list. "
            "Do not include a section heading — just the content."
        ),
    },
    {
        "name": "Open Design Questions",
        "fields": ["open_questions"],
        "instruction": (
            "You are a product designer. Write an Open Design Questions section. "
            "List unresolved design and UX questions. "
            "For each: state the question, the design decision it blocks, and who should resolve it. "
            "Format: numbered list. "
            "Do not include a section heading — just the content."
        ),
    },
]
