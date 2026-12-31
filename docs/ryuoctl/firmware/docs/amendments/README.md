---
source_file: firmware/docs/amendments/README.md
source_repo: bamr87/ryuoctl
source_url: https://github.com/bamr87/ryuoctl/blob/main/firmware/docs/amendments/README.md
title: Amendments — sensor-mesh
---
# Amendments — sensor-mesh

> The append-only log of changes to [the constitution](../constitution.md), one numbered record per amendment.

Process: constitution § 8.

- File name: `NNNN-kebab-slug.md`, next free number, never reused. Copy [0000-template.md](0000-template.md).
- Status: `proposed` → `ratified` (PR merged) | `rejected` | `withdrawn` | `superseded`.
- Validate: `python3 <bamr87/bamr87>/tools/governance_lint.py check .`

| # | Title | Status | Affects |
| --- | --- | --- | --- |
| [0001](0001-ratify-constitution.md) | Ratify the constitution | ratified on merge | whole constitution |
| [0002](0002-mission-statement.md) | Missions | proposed | constitution §1; PRD §1.1; feature SMESH-008 |
