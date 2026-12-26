---
title: "Bashcrawl"
repo: bamr87/bashcrawl
category: project-card
kind: game
status: active
generated: true
generated_by: context_engine 1.0.0
enrichment: ai:local
enrichment_model: qwen3.5-9b@3885219b6810
source_fingerprint: 7782bea89db41195
tags:
  - bash
  - education
  - game
---

# Bashcrawl

> Bashcrawl is an interactive shell-scripting tutorial that invites users to learn Bash by exploring a fantasy dungeon within their terminal. The project contains 86 pages of documentation and courses, offering a browser-based trainer built from the same content to make terminal education accessible to everyone. Developers should open this repository to access its comprehensive learning materials, architecture details, and the tools required to run the game.

| | |
|---|---|
| Repository | [bamr87/bashcrawl](https://github.com/bamr87/bashcrawl) |
| Kind | game |
| Status | active |
| Branch | default |
| Corpus | `docs/bashcrawl` - 86 docs |
| External | no |

## Signals

- has CLAUDE.md agent guidance
- has AGENTS.md operating manual
- keeps a changelog
- has a security policy
- ~58,372 words across 86 indexed documents
- code samples in: bash, plaintext, js, text, json, yaml

## Navigation

86 published pages in 16 sections (max depth 3) — [browse the full map](../../docs/browse/bashcrawl.md) · [tree as JSON](../nav/bashcrawl.json)

- **Repository & tooling** (2 pages)
- **Courses** (31 pages)
- **Documentation** (41 pages)
- **🚪 Welcome to the Entrance - Your Terminal Adventure Begins Here** (3 pages)

## Key documents

- [`README.md`](../../docs/bashcrawl/README.md)
- [`CLAUDE.md`](../../docs/bashcrawl/CLAUDE.md)
- [`AGENTS.md`](../../docs/bashcrawl/AGENTS.md)
- [`CHANGELOG.md`](../../docs/bashcrawl/CHANGELOG.md)
- [`SECURITY.md`](../../docs/bashcrawl/SECURITY.md)
- [`docs/ARCHITECTURE.md`](../../docs/bashcrawl/docs/ARCHITECTURE.md)
- [`docs/walkthrough.md`](../../docs/bashcrawl/docs/walkthrough.md)
- [`docs/deploy.md`](../../docs/bashcrawl/docs/deploy.md)

## Query this context

```bash
python3 -m scripts.context_engine query bashcrawl
python3 -m scripts.context_engine facts bashcrawl
python3 -m scripts.context_engine nav bashcrawl
```

MCP: `get_project` with `{"name": "bashcrawl"}` (server: `mcp/server.py`, registered in `.mcp.json`).
