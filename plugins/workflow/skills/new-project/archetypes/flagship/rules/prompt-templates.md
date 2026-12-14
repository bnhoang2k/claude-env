---
paths:
  - "config/prompts/**/*.md"
---
<!-- fill: set `paths:` to this project's prompt-template folder, or delete this file if it has none. -->

# Prompt template rules

- Bump the `version:` frontmatter field on every substantive edit. It is logged with each LLM call.
- Prompts live in versioned template files read at call time. Never hardcode them in source.
- Keep the engine, prompt and identity layers separate. Do not let one leak into another.
