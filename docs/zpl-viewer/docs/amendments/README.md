---
source_file: docs/amendments/README.md
source_repo: bamr87/zpl-viewer
source_url: https://github.com/bamr87/zpl-viewer/blob/main/docs/amendments/README.md
title: Amendments — label-studio
---
# Amendments — label-studio

> The append-only log of changes to [the constitution](../constitution.md).

Process: constitution § 8.

- File name: `NNNN-kebab-slug.md`, next free number, never reused. Copy [0000-template.md](0000-template.md).
- Status: `proposed` → `ratified` (PR merged) | `rejected` | `withdrawn` | `superseded`.
- Validate: `python3 <bamr87/bamr87>/tools/governance_lint.py check .`

| # | Title | Status | Affects |
| --- | --- | --- | --- |
| [0001](0001-ratify-constitution.md) | Ratify the constitution | ratified on merge | whole constitution |
| [0002](0002-mission-statement.md) | Missions | proposed | constitution §1; PRD §1.1; ZPL-013 |
| [0003](0003-repository-label-studio.md) | The repository is bash-365/label-studio | proposed | constitution title |
