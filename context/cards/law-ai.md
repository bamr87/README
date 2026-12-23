---
title: "Law AI"
repo: bamr87/law-ai
category: project-card
kind: app
status: active
generated: true
generated_by: context_engine 1.0.0
enrichment: ai:local
enrichment_model: qwen3.5-9b@3885219b6810
source_fingerprint: 31260e10e4be62e3
tags:
  - conditional
  - diagnosis
  - fallacy
  - flaw
  - foundations
  - inference
  - method
  - notation
  - review
  - section-guide
  - strategy
  - strengthen
---

# Law AI

> Law AI is an open legal intelligence platform prototype built with Django, CrewAI agents, and a Neo4j knowledge graph that aims to serve as a transparent home for auditable case law, statutes, and legal study tools. The project contains 309 documentation pages covering its backend, specs, and LawMode.ai interface, offering API-first access and local-first capabilities via Ollama for developers interested in legal data and inference. You should open this repository to explore its spec-driven development approach, review its active status and security policies, or contribute to its vision of making legal resources queryable and accessible to everyone.

| | |
|---|---|
| Repository | [bamr87/law-ai](https://github.com/bamr87/law-ai) |
| Kind | app |
| Status | active |
| Branch | default |
| Corpus | `docs/law-ai` - 309 docs |
| External | no |

## Signals

- has CLAUDE.md agent guidance
- has AGENTS.md operating manual
- keeps a changelog
- has a security policy
- ~395,781 words across 309 indexed documents
- code samples in: bash, plaintext, json, mermaid, python, yaml, sql, cypher

## Navigation

309 published pages in 75 sections (max depth 6) — [browse the full map](../../docs/browse/law-ai.md) · [tree as JSON](../nav/law-ai.json)

- **Documentation** (47 pages)
- **Law AI — Backend** (68 pages)
- **LawMode.ai** (10 pages)
- **Specs — Spec-Driven Development for Law AI** (175 pages)

## Key documents

- [`README.md`](../../docs/law-ai/README.md)
- [`CLAUDE.md`](../../docs/law-ai/CLAUDE.md)
- [`AGENTS.md`](../../docs/law-ai/AGENTS.md)
- [`CHANGELOG.md`](../../docs/law-ai/CHANGELOG.md)
- [`SECURITY.md`](../../docs/law-ai/SECURITY.md)
- [`BACKLOG.md`](../../docs/law-ai/BACKLOG.md)
- [`specs/052-backlog-zero/tasks.md`](../../docs/law-ai/specs/052-backlog-zero/tasks.md)
- [`docs/prd.md`](../../docs/law-ai/docs/prd.md)

## Query this context

```bash
python3 -m scripts.context_engine query law-ai
python3 -m scripts.context_engine facts law-ai
python3 -m scripts.context_engine nav law-ai
```

MCP: `get_project` with `{"name": "law-ai"}` (server: `mcp/server.py`, registered in `.mcp.json`).
