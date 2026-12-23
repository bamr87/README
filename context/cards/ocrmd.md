---
title: "ocrmd"
repo: bamr87/ocrmd
category: project-card
kind: tooling
status: active
generated: true
generated_by: context_engine 1.0.0
enrichment: ai:local
enrichment_model: qwen3.5-9b@3885219b6810
source_fingerprint: 0bb3b774bac39419
tags:
---

# ocrmd

> ocrmd is an active tooling project that scans books and pages into cross-checked Markdown by diffing local OCR against a Claude vision read with full-text search. It contains 31 files organized into documentation, examples, and mobile directories, offering a local-first path for document digitization with disagreement flags and a searchable inventory. Developers should open this repository to access its comprehensive documentation, architecture details, and security policies for implementing transparent data digitization workflows.

| | |
|---|---|
| Repository | [bamr87/ocrmd](https://github.com/bamr87/ocrmd) |
| Kind | tooling |
| Status | active |
| Branch | default |
| Corpus | `docs/ocrmd` - 31 docs |
| External | no |

## Signals

- has CLAUDE.md agent guidance
- has AGENTS.md operating manual
- keeps a changelog
- has a security policy
- ~47,707 words across 31 indexed documents
- code samples in: text, sh, plaintext, python, toml, bash, markdown

## Navigation

31 published pages in 4 sections (max depth 3) — [browse the full map](../../docs/browse/ocrmd.md) · [tree as JSON](../nav/ocrmd.json)

- **Documentation** (23 pages)

## Key documents

- [`README.md`](../../docs/ocrmd/README.md)
- [`CLAUDE.md`](../../docs/ocrmd/CLAUDE.md)
- [`AGENTS.md`](../../docs/ocrmd/AGENTS.md)
- [`CHANGELOG.md`](../../docs/ocrmd/CHANGELOG.md)
- [`SECURITY.md`](../../docs/ocrmd/SECURITY.md)
- [`docs/ARCHITECTURE.md`](../../docs/ocrmd/docs/ARCHITECTURE.md)
- [`docs/reference/cli.md`](../../docs/ocrmd/docs/reference/cli.md)
- [`docs/scanning.md`](../../docs/ocrmd/docs/scanning.md)

## Query this context

```bash
python3 -m scripts.context_engine query ocrmd
python3 -m scripts.context_engine facts ocrmd
python3 -m scripts.context_engine nav ocrmd
```

MCP: `get_project` with `{"name": "ocrmd"}` (server: `mcp/server.py`, registered in `.mcp.json`).
