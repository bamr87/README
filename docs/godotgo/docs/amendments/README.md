---
source_file: docs/amendments/README.md
source_repo: bamr87/godotgo
source_url: https://github.com/bamr87/godotgo/blob/main/docs/amendments/README.md
title: Amendments — godotgo
---
# Amendments — godotgo

> The append-only log of numbered amendments to godotgo's constitution, with each record's status and what it affects.

The append-only log of changes to [the constitution](../constitution.md). Process: constitution § 8.

- File name: `NNNN-kebab-slug.md`, next free number, never reused. Copy [0000-template.md](0000-template.md).
- Status: `proposed` → `ratified` (PR merged) | `rejected` | `withdrawn` | `superseded`.
- Validate: `python3 <bamr87/bamr87>/tools/governance_lint.py check .`

| # | Title | Status | Affects |
| --- | --- | --- | --- |
| [0001](0001-ratify-constitution.md) | Ratify the constitution | ratified on merge | whole constitution |
| [0002](0002-mission-statement.md) | Missions | proposed | constitution §1; PRD §1.1; GODOTGO-008 |
| [0003](0003-authored-and-ai-assets.md) | Allow authored and AI-generated art in games | proposed | §2; PRD non-goals, FR4 |
