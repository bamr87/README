---
title: "\u2699 GitFactory"
repo: bamr87/gitorio
category: project-card
kind: app
status: active
generated: true
generated_by: context_engine 1.0.0
enrichment: ai:local
enrichment_model: qwen3.5-9b@3885219b6810
source_fingerprint: 5083d4d8a88be4b1
tags:
  - ai-agents
  - automation
  - event-sourcing
  - git
  - github
  - github-actions
  - governance
  - json-schema
  - llm-judges
  - prompt-injection
  - release-engineering
  - semver
---

# ⚙ GitFactory

> Gitorio is an active Factorio-style factory builder for GitHub automation that compiles visual blueprints into auditable Actions workflows running Claude Code. The repository contains 145 pages of documentation organized into sections like specs, packages, and examples, providing a comprehensive guide to its spec-driven development approach and governance model. Developers should open this project to explore its visual blueprint system, inspect the source for transparency, or contribute to the open home for GitHub automation tools.

| | |
|---|---|
| Repository | [bamr87/gitorio](https://github.com/bamr87/gitorio) |
| Kind | app |
| Status | active |
| Branch | default |
| Corpus | `docs/gitorio` - 145 docs |
| External | no |

## Signals

- has CLAUDE.md agent guidance
- has AGENTS.md operating manual
- has a contribution guide
- keeps a changelog
- has a security policy
- ~154,171 words across 145 indexed documents
- code samples in: bash, plaintext, yaml, diff, mermaid, jsonc, text, json

## Navigation

145 published pages in 37 sections (max depth 5) — [browse the full map](../../docs/browse/gitorio.md) · [tree as JSON](../nav/gitorio.json)

- **Docs** (6 pages)
- **Documentation** (19 pages)
- **Examples — reference compiler output** (4 pages)
- **Packages** (50 pages)
- **Seeds — the bootstrap-era build plan (historical)** (9 pages)
- **Specs — spec-driven development for GitFactory** (46 pages)

## Key documents

- [`README.md`](../../docs/gitorio/README.md)
- [`CLAUDE.md`](../../docs/gitorio/CLAUDE.md)
- [`AGENTS.md`](../../docs/gitorio/AGENTS.md)
- [`CONTRIBUTING.md`](../../docs/gitorio/CONTRIBUTING.md)
- [`CHANGELOG.md`](../../docs/gitorio/CHANGELOG.md)
- [`SECURITY.md`](../../docs/gitorio/SECURITY.md)
- [`docs/DECISIONS.md`](../../docs/gitorio/docs/DECISIONS.md)
- [`docs/ARCHITECTURE.md`](../../docs/gitorio/docs/ARCHITECTURE.md)

## Query this context

```bash
python3 -m scripts.context_engine query gitorio
python3 -m scripts.context_engine facts gitorio
python3 -m scripts.context_engine nav gitorio
```

MCP: `get_project` with `{"name": "gitorio"}` (server: `mcp/server.py`, registered in `.mcp.json`).
