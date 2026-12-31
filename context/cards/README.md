---
title: "README \u2014 the bamr87 context engine"
repo: bamr87/README
category: project-card
kind: tooling
status: active
generated: true
generated_by: context_engine 1.0.0
enrichment: heuristic
source_fingerprint: 3c04ff4ba9876af8
tags:
  - ai
  - automation
  - bash
  - context-engine
  - documentation
  - knowledge-base
  - mcp
  - python
  - quality-assurance
  - retrieval
---

# README — the bamr87 context engine

> Fleet context engine: crawls every project's documentation, distills it into cards, facts and one consolidated README, and serves it to AI agents over a read-only MCP server, a CLI and a searchable site. README's direction is to become the ultimate open home for all things fleet knowledge and project context: data, tools, resources and transparency, with crawlers, distillers and MCP so every project's docs stay queryable, for everyone (constitution §1).

| | |
|---|---|
| Repository | [bamr87/README](https://github.com/bamr87/README) |
| Kind | tooling |
| Status | active |
| Branch | main |
| Corpus | `docs/README` - 30 docs |
| External | no |

## Signals

- carries its own SCHEMA.md pyramid
- has CLAUDE.md agent guidance
- has AGENTS.md operating manual
- has a contribution guide
- keeps a changelog
- has a security policy
- ~47,984 words across 30 indexed documents
- code samples in: bash, plaintext, yaml, json, python, mermaid, markdown, console

## Navigation

30 published pages in 5 sections (max depth 2) — [browse the full map](../../docs/browse/README-repo.md) · [tree as JSON](../nav/README.json)

- **Context eval** (2 pages)
- **Context-engine hooks** (2 pages)
- **Documentation Processing Scripts** (2 pages)
- **MCP server — query the context engine** (2 pages)
- **Notes** (2 pages)

## Key documents

- [`README.md`](../../docs/README/README.md)
- [`AGENTS.md`](../../docs/README/AGENTS.md)
- [`SCHEMA.md`](../../docs/README/SCHEMA.md)
- [`CONTRIBUTING.md`](../../docs/README/CONTRIBUTING.md)
- [`scripts/README.md`](../../docs/README/scripts/README.md)
- [`MKDOCS.md`](../../docs/README/MKDOCS.md)
- [`mcp/README.md`](../../docs/README/mcp/README.md)
- [`OPERATIONS.md`](../../docs/README/OPERATIONS.md)

## Query this context

```bash
python3 -m scripts.context_engine query README
python3 -m scripts.context_engine facts README
python3 -m scripts.context_engine nav README
```

MCP: `get_project` with `{"name": "README"}` (server: `mcp/server.py`, registered in `.mcp.json`).
