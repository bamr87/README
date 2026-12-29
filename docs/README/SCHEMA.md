---
coverage: listed
schema: '0.1'
source_file: SCHEMA.md
source_repo: bamr87/README
source_url: https://github.com/bamr87/README/blob/main/SCHEMA.md
title: SCHEMA — README context engine
---

# SCHEMA — README context engine

> Consolidated-context submodule of the `bamr87/bamr87` monorepo: crawlers,
> distillers, and an MCP server that turn the fleet's repositories into a
> queryable, continuously regenerated README pyramid.

## Conventions

- Structural facts live in the registry (`_data/projects.yml`); generated
  surfaces (`context/`, the README `AUTO:projects` span, `repos.txt`,
  `.kilocodeignore`, `docs/index.md`, build output) are regenerated, never
  hand-edited.
- The context pyramid distills upward: `docs/` corpus (L3) → `context/facts/`
  (L2) → `context/cards/` (L1) → `context/README.md` apex (L0). Rebuild with
  `python3 -m scripts.context_engine build`.
- Navigation is derived, never curated: the corpus folder hierarchy plus the
  `navigation:` contract in `_data/projects.yml` is rendered by the engine's
  navigator into `context/nav/` (frontend-agnostic), `nav.yml` (the site's
  sidebar), and `docs/browse/` (human content maps). Regroup a sidebar by
  editing the registry, never the nav.
- `docs/*` mirrors independent repos: the pyramid stops at their boundary
  (`terminal`); each fleet project carries its own pyramid in its own repo.
- `docs/` is an Obsidian vault. `scripts/context_engine/vault.py` defines what a
  note and a link are; `docs/brain/` is generated from the corpus, and `notes/`
  is the only hand-written source of vault content.
- Validate with `python3 scripts/schema_lint.py check .` — wired into the
  docs quality gate.

## Structure

| entry | kind | purpose | rules |
|---|---|---|---|
| `.claude/` | dir | Hub verify kit for Claude Code: `verifier` agent + `verify-feature` skill | terminal |
| `.github/` | dir | Actions control plane (aggregation cron, quality gate, pages deploy, standard CI caller), issue forms, and the PR template that carries the Definition of Done | terminal |
| `_data/` | dir | Registries — projects.yml is the source of truth for the fleet | required |
| `_drafts/` | dir | Session hand-off posts drafted for bamr87/it-journey; deleted once published | terminal |
| `_includes/` | dir | Hub feedback kit: `custom/fleet-feedback.html` widget include (Jekyll-shaped; not yet wired into MkDocs) | terminal |
| `brain_site/` | dir | MkDocs hook, build-time views (layout, Atlas) and browser assets: wikilinks, callouts, backlinks, the WebGL graph, Atlas, canvas, previews, quick switcher, and the vault workspace | required terminal |
| `assets/` | dir | Hub feedback kit: `js/fleet-feedback.js` + `js/fleet-feedback-capture.js` | terminal |
| `context/` | dir | The context pyramid: facts, cards, apex, query index (rebuilt by the engine) | generated |
| `docs/` | dir | The Obsidian vault: L3 corpus collected from fleet repos, plus the generated notes in `docs/brain/`; also holds the hub's vendored page-bridge payload, `assets/js/fleet-assist.js` | generated |
| `features/` | dir | Hub verify kit: `features.yml`, the feature index graded by the hub | terminal |
| `evals/` | dir | Gold questions and the sample agent trace for the context eval gate | required |
| `hooks.d/` | dir | Lifecycle hooks the engine runs at each build stage | required |
| `notes/` | dir | Hand and agent-written notes, copied into the vault at `docs/brain/notes/` | required |
| `mcp/` | dir | MCP server exposing the pyramid to AI clients | required |
| `overrides/` | dir | MkDocs Material theme overrides (`theme.custom_dir`): skip link, SEO/Open Graph meta, custom 404, design tokens, the development-only page bridge mount | required |
| `scripts/` | dir | Pipeline stages, context engine, gates, and utilities | required |
| `tests/` | dir | Unit + integration harness (`python tests/test_runner.py`) | required |
| `tools/` | dir | Vendored hub kit: `unwrap-prose.py` (the one-paragraph-per-line prose gate run by CI and at ingest) and `docs_index.py` (the docs index generator the survey's framework checks reuse) | required terminal |
| `verify/` | dir | Hub verify kit: `verify.yml` (how to serve the site), `runner.mjs`, `scenarios/*.yml` | terminal |
| `.dockerignore` | file | Keeps the image build context to the requirements files the `Dockerfile` copies | |
| `.editorconfig` | file | Editor defaults (standardization baseline) | |
| `.kilocodeignore` | file | What a code index skips: the corpus copies of fleet repositories (indexed from their own checkouts) and the surfaces derived from them, regenerated from _data/projects.yml by `sync` | generated |
| `.env.example` | file | Environment template: AI provider keys, the local model plane (planned, ADR 0005), container ports and user, Wiki.js settings | |
| `.gitignore` | file | Ignore rules for temp/, site/, .cache/, backups/, venvs | |
| `.mcp.json` | file | MCP server registration for Claude Code and other clients | required |
| `.pre-commit-config.yaml` | file | Local hooks mirroring CI (whitespace, yaml/json, private keys); skips generated and vendored surfaces | |
| `.release-please-manifest.json` | file | release-please version manifest (release kit) | |
| `AGENTS.md` | file | Canonical agent guidance, including the SCHEMA protocol | required |
| `CLAUDE.md` | file | Pointer that imports `AGENTS.md` for Claude Code | required |
| `LICENSE` | file | MIT license | |
| `CHANGELOG.md` | file | Notable changes, in Keep a Changelog format | |
| `CODE_OF_CONDUCT.md` | file | Code of conduct, seeded from the hub's community kit | |
| `Dockerfile` | file | One image, two targets: `engine` (the engine CLI and the stdio MCP server) and `site` (`mkdocs serve`); the toolchain only, the checkout is bind-mounted | |
| `CONTRIBUTING.md` | file | How to contribute: branches, commits, local gates and pull requests (community kit) | |
| `INFRA.md` | file | Where every part runs: planes, components, environment, containers, the x870e model plane, stores, networks, secrets, hub-side registrations, degradation | |
| `MKDOCS.md` | file | Site build documentation | |
| `OPERATIONS.md` | file | Procedures: containers, reaching the x870e model plane, processing runs, backups and retention, troubleshooting | |
| `PLAN.md` | file | v3 redesign plan — five-stage platform, check catalogue, roadmap | |
| `PRD.md` | file | Product requirements — context engine spec (v2) | |
| `README.md` | file | Repo README — AUTO:projects span regenerated by the engine | required |
| `SCHEMA.md` | file | This file — apex of the repo's structure pyramid | required |
| `SECURITY.md` | file | Security policy: supported versions, private reporting and the 7-day response window (community kit) | |
| `WIKIJS-QUICKSTART.md` | file | Wiki.js quickstart guide | |
| `docker-compose.yml` | file | Profiled services over the bind-mounted checkout: `engine` and `mcp` (`tools`), `site` (`standalone`), legacy Wiki.js + Postgres (`wikijs`) and pgAdmin (`wikijs-admin`) | |
| `mkdocs.yml` | file | MkDocs Material config — pulls the generated nav in with `INHERIT`; `extra.fleet_assist` switches the page bridge on with `FLEET_ASSIST=1` | required |
| `nav.yml` | file | Published navigation: MkDocs `nav` + `exclude_docs`, rendered by the engine's navigator | generated |
| `pyproject.toml` | file | Tool config only (no package): ruff lint rules and the pytest config | |
| `release-please-config.json` | file | release-please configuration (release kit) | |
| `repos.txt` | file | Readable list of aggregated repositories, regenerated from _data/projects.yml | generated |
| `requirements-docs.txt` | file | Python deps for the MkDocs build | |
| `requirements.txt` | file | Python deps for pipeline + engine | |

## Placement

- New fleet project → `_data/projects.yml`, then `python3 -m scripts.context_engine sync`
- New pipeline stage or utility → `scripts/`, registered in `scripts/SCHEMA.md` and `scripts/README.md`
- New engine build hook → `hooks.d/<stage>/NN-name` (executable), stages listed in `hooks.d/SCHEMA.md`
- New MCP tool → `mcp/server.py` + `mcp/README.md`
- New registry → `_data/`, registered in `_data/SCHEMA.md`
- New sidebar grouping → a project's `nav.groups` in `_data/projects.yml`, then rebuild

## Forbidden

- No hand edits to generated surfaces: `context/`, `docs/`, `repos.txt`,
  `.kilocodeignore`, `nav.yml`, `site/`, or the README `AUTO:projects` span — fix the registry,
  the source repo, or the engine instead.
- No `nav:` key in `mkdocs.yml` — it would shadow the generated one and the
  sidebar would silently stop tracking the corpus.
- No local edits to `tools/` — it is vendored verbatim from the hub
  (`tools/fanout.sh --kit prose`, and `tools/docs_index.py` copied from the
  hub's `tools/`); fix it there and re-vendor, or the conformance checker
  reports the copy as drifted.
- No local edits to `docs/assets/js/fleet-assist.js` — it is the page-bridge
  payload, vendored verbatim from the hub's assistant kit
  (`tools/fanout.sh --kit assist`) and held byte-identical to it; it is mounted
  from `overrides/main.html`, which is the file to edit.
- No fleet-project source code here — it belongs in the project's own repo;
  this repo only carries distilled context about it.
