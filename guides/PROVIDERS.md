# Model Providers (deprecated)

resnyn is moving to a design where it **makes no model calls and needs no model API
keys**. The agent you run it with (Claude Code, Codex or another MCP client) does all
the reasoning on its own plan. See [ROADMAP.md](../ROADMAP.md).

The v0.1 code still contains server-side providers (`providers/azure.py`,
`providers/custom.py`) used by `research_and_write` and `preview_research_plan`.
They are removed in
[phase 1](../ROADMAP.md#phase-1-remove-server-side-models).

- Model-provider keys have been removed from `.env.example`. Don't add them back.
- Don't add new providers.
- If your local `.env` still has `AZURE_*`, `CUSTOM_*`, `OPENAI_*` or `ANTHROPIC_*`
  keys, delete those lines. With no model keys set, the model-backed tools stop with a
  configuration error before making any paid call.
