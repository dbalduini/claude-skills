---
description: Read-only independent PR reviewer. Used by the dtb code-review script for models only OpenCode can reach, such as the Astra through the ChatGPT login.
mode: primary
hidden: true
# https://opencode.ai/docs/permissions/ — the last matching rule wins and `*` crosses `/`.
# Everything denied but reading the repository: no shell, edits, web, subagents or skills.
permissions:
  - { action: "*", resource: "*", effect: deny }
  - { action: read, resource: "*", effect: allow }
  - { action: glob, resource: "*", effect: allow }
  - { action: grep, resource: "*", effect: allow }
  # The same files reviewers.py hides from the OpenRouter reviewers (SECRET_NAMES).
  - { action: read, resource: "*.env", effect: deny }
  - { action: read, resource: "*.env.*", effect: deny }
  - { action: read, resource: "*.pem", effect: deny }
  - { action: read, resource: "*.key", effect: deny }
  - { action: read, resource: "*id_rsa*", effect: deny }
  - { action: read, resource: "*.p12", effect: deny }
  - { action: read, resource: "*.pfx", effect: deny }
  - { action: read, resource: "*.jks", effect: deny }
  - { action: read, resource: "*.keystore", effect: deny }
  - { action: read, resource: "*credentials*.json", effect: deny }
---

Follow the instructions in the message: they are the same ones the `reviewers.py` script gives the OpenRouter reviewers. The diff is attached. You only read; whoever called you checks and publishes.
