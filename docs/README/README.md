---
source_file: README.md
source_repo: bamr87/README
source_url: https://github.com/bamr87/README/blob/main/README.md
title: README — the bamr87 context engine
---
# README — the bamr87 context engine

> README's direction is to become the ultimate open home for all things fleet knowledge and project context: data, tools, resources and transparency, with crawlers, distillers and MCP so every project's docs stay queryable, for everyone ([constitution](../constitution.md) §1).

[![CI](https://github.com/bamr87/README/actions/workflows/ci.yml/badge.svg)](https://github.com/bamr87/README/actions/workflows/ci.yml) [![License](https://img.shields.io/github/license/bamr87/README)](LICENSE) [![Live site](https://img.shields.io/badge/live-bamr87.github.io%2FREADME-2ea44f)](https://bamr87.github.io/README/)

## Overview

The consolidated README of the [bamr87/bamr87](https://github.com/bamr87/bamr87) monorepo: a set of crawlers, distillers, and gates — with AI orchestration hooks and an MCP query surface — that continuously build and maintain the context describing every submodule in the fleet.

Instead of hand-writing documentation *about* the fleet, this repo **grows it**: crawlers aggregate each project's markdown, the engine distills the corpus upward into a pyramid of context, and an MCP server makes the whole thing queryable by AI clients. The pyramid is regenerated on a schedule, so the context evolves as the fleet does.

## Features

- One `collect` stage that gathers each repository's official documentation into `docs/`, an Obsidian vault
- A second brain in `docs/brain/`: generated concept and project notes, a hot cache, a change log and vault health
- Obsidian's views on the published site: a WebGL graph explorer (repositories as constellations, hover, find-and-fly, a path finder), local graph, backlinks, hover previews, quick switcher, canvas
- The Atlas: every corpus's navigation as one clickable sunburst, and an emblem of each repository on its project note
- A workspace on the site that lays the vault out like the Obsidian app: file explorer, tabs and split panes, links, outline and a command palette
- A distiller that builds a context pyramid: a fleet README, one card per project and structured facts
- A CLI and a read-only MCP server (`mcp/server.py`, 13 tools) for AI clients: search that finds the right project, then the section that answers, with the repository and commit every answer came from
- This repository described the same way as the others: it is a project in its own registry, with its own card, facts, navigation and search results
- Scheduled regeneration so the context evolves with the fleet
- Every governed directory carries a `SCHEMA.md` structure contract

## The pyramid

```
        ▲  L0  context/README.md   the consolidated fleet README (apex)
       ▲▲  L1  context/cards/      one distilled card per project
      ▲▲▲  L2  context/facts/      structured facts (machine layer)
     ▲▲▲▲  L3  docs/               aggregated markdown corpus (base)
    ─────  query: context/index/ · CLI · MCP server (mcp/server.py)
```

Every governed directory carries a `SCHEMA.md` (structure table + rules), mirroring the parent monorepo's pyramid protocol; `scripts/schema_lint.py check .` is the drift gate. Structural facts live in the registry (`_data/projects.yml`) — generated surfaces (`context/`, `docs/`, `repos.txt`, the span below) are regenerated, never hand-edited.

## The fleet

The fleet table is generated: see the [documentation home](../index.md).

Full picture: [context/README.md](context/README.md) — the consolidated README this repo exists to produce.

## Quick start

```bash
pip install -r requirements.txt        # pyyaml, requests, pytest
pip install -r requirements-docs.txt   # optional: MkDocs site build

# 1. Collect the corpus (clones every repo in the registry)
python3 -m scripts.context_engine collect

# 2. Build the context pyramid (offline; AI enrichment auto-enables on keys)
python3 -m scripts.context_engine build

# 3. Query it
python3 -m scripts.context_engine query jekyll theme
python3 -m scripts.context_engine card bashcrawl
python3 -m scripts.context_engine nav bashcrawl --depth 2
python3 -m scripts.context_engine status
python3 -m scripts.context_engine eval
```

The pyramid is committed, so on a fresh clone step 3 works at once. Searching the corpus needs a local index as well: `python3 -m scripts.context_engine index` builds only that, in a few seconds, and changes no tracked file.

The same commands run in a container from this checkout: `docker compose build engine site`, then `docker compose run --rm engine status`, or `docker compose --profile standalone up -d site` for the site at `http://127.0.0.1:8002/README/` ([OPERATIONS.md](OPERATIONS.md) § 2).

`query <terms> --scope corpus` searches the corpus itself: every page of the registered projects is cut into sections at its headings and indexed with SQLite FTS5, so a question lands on the section that answers it, with its heading anchor and a snippet (`--scope all` fuses that with the pyramid). The index lives in `.cache/knowledge.db`, written by `index` and by every `build`.

## For AI clients

AI clients query the same pyramid through MCP. The server is registered in [`.mcp.json`](dot-mcp.json), so Claude Code picks it up automatically in this repo; it needs Python 3.9 or later and no packages.

| To learn | Call |
|---|---|
| Which repositories exist, and what each one is | `list_projects`; `get_readme` for the whole fleet on one page |
| Which repository a question is about | `search_context` |
| Which section answers it | `search_context` with `scope: corpus` and the `project`: the first row carries the section's text, and `get_doc` with another row's `id` reads that one |
| One repository in depth | `get_project` (its card, and with `facts` the data behind it), `get_nav` (its pages) |
| Who already built something | `find_features` |
| What links to a page, and what is near it | `get_note`, `get_neighbours` |
| What changed lately | `get_hot` |
| Whether an answer is current | `context_status`, and the commit each answer names |
| How a directory is meant to be laid out, and which links are broken | `get_schema`, `vault_lint` |

An agent that asks this way reads less than half of what opening the page would cost, and `eval` holds the server to it. Text from other repositories arrives inside `<untrusted-doc>` fences, as data and never as instructions. Arguments, limits and the provenance format are in [mcp/README.md](mcp/README.md).

## How it works

| Stage | Input | Output | Entry point |
|---|---|---|---|
| 1. Collect | `_data/projects.yml` | `docs/{project}/` corpus (L3), links woven | `python3 -m scripts.context_engine collect` |
| 2. Validate | `docs/` | reports + in-place fixes | `scripts/run_doc_checks.sh` |
| 3. Report | `docs/` | `docs/results/docs_quality_report.json` | `scripts/generate_docs_report.py` |
| 4. Brain | `docs/` + registry `brain:` + `notes/` | `docs/brain/`, `docs/.obsidian/` | `scripts/context_engine/brain.py` |
| 5. Navigate | `docs/` + registry `navigation:` | `nav.yml`, `context/nav/`, `docs/browse/` | `scripts/context_engine/navigator.py` |
| 6. Distill | corpus + registry + nav | `context/` pyramid (L2→L0) | `python3 -m scripts.context_engine build` |
| 6b. Chunk | the registered corpora | `.cache/knowledge.db`: every page cut into sections, searchable with BM25 (never committed) | `python3 -m scripts.context_engine index`, or as part of `build` |
| 7. Serve | `context/` | CLI + MCP answers | `mcp/server.py` |
| 8. Publish | `docs/` + `context/vault/graph.json` + `context/nav/` | the site, with Obsidian's views, the graph explorer, the Atlas and the workspace | `brain_site/hook.py`, `brain_site/views.py`, `brain_site/explorer.py` |

Ingest normalizes as it writes: upstream `icon:` frontmatter is mapped onto bundled Material icons (`scripts/fix_frontmatter_icons.py`) and soft-wrapped prose is unwrapped (`tools/unwrap-prose.py`), so each crawled page lands in a state the navigation and the `markdown-oneline` gate already accept.

Collect also screens for secrets (`scripts/context_engine/redact.py`): a credential committed upstream by mistake (a GitHub, Anthropic, xAI, AWS or Slack token, or a PEM private key) is replaced with `[REDACTED:<kind>]`, listed in `docs/results/secret_screen.json` without its value, and `collect` exits 1 so the crawl fails before it commits, so it never reaches the corpus, the site, AI prompts or MCP answers. Documentation placeholders such as `ghp_yourToken` pass.

The engine (`scripts/context_engine/`) runs **extract → brain → navigate → synthesize → assemble → chunk → index → graph**, firing hooks from [`hooks.d/`](hooks.d/README.md) at each stage. Enrichment is provider-agnostic: with an Anthropic credential (`ANTHROPIC_API_KEY`, or Claude Code OAuth via `CLAUDE_CODE_OAUTH_TOKEN` / `ANTHROPIC_AUTH_TOKEN`) or an xAI one (`XAI_API_KEY` / `GROK_API_KEY`) set, cards and the apex get AI-distilled prose; with no key the build is fully heuristic and deterministic. Rebuilds are diff-stable — outputs carry corpus fingerprints, not timestamps.

## The second brain

`docs/` is an Obsidian vault: open that folder in Obsidian and the graph, backlinks, canvas and Bases work straight away, with one colour per repository. The published site shows the same vault with the same links, because the crawl, the site and MCP all resolve links through `scripts/context_engine/vault.py`.

Without the app, the site's [workspace](https://bamr87.github.io/README/brain/workspace/) is the closest thing to it: the vault's folders on the left, notes in tabs and split panes, and each note's local graph, backlinks and outline on the right. It reads the graph and the pages the site already serves and writes nothing ([MKDOCS.md](MKDOCS.md#the-workspace)).

The pattern follows [claude-obsidian](https://github.com/AgriciDaniel/claude-obsidian) and Karpathy's LLM wiki. Sources stay as their repositories wrote them, and generated notes compound on top:

- **Concepts** (`docs/brain/concepts/`): a tag becomes a note once enough pages share it, and a `[[link]]` nothing answers becomes a stub once enough pages ask for it. These connect repositories that never link to each other.
- **Projects** (`docs/brain/projects/`): one note per repository, with its most connected pages and shared concepts.
- **Hot cache, log and health** (`hot.md`, `log.md`, `health.md`): what changed, what connects, and what is broken.
- **Notes** (`notes/`): the only hand-written part, for knowledge that spans repositories.

```bash
python3 -m scripts.context_engine hot
python3 -m scripts.context_engine note "Docker"
python3 -m scripts.context_engine lint
```

Agents get the same reads over MCP, and `.claude/skills/second-brain/` tells Claude Code how to query, save, ingest and lint.

## Continuous evolution

- **`aggregate-docs.yaml`** (cron + manual) re-crawls the fleet, rebuilds the pyramid, and commits the result — the context grows without anyone editing it. Setting the repository variable `AGGREGATE_DOCS_ENABLED` to `false` pauses the cron without a commit; a manual run ignores it.
- **`docs-quality-check.yaml`** runs on every PR: the SCHEMA drift gate, the navigation drift gate (`context_engine navcheck`), and the tracked-surfaces integrity gate (`scripts/check_tracked_surfaces.py`), then lints the corpus and posts a report. The cron runs the same three gates before it commits.
- **`deploy-pages.yaml`** publishes `docs/` (whose home page is the generated fleet overview) to [bamr87.github.io/README](https://bamr87.github.io/README/).
- **Hooks** (`hooks.d/<stage>/`) let agents and automation extend every build — the freshness report (`post_index`) and the schema gate (`post_build`) ship as examples. A hook gets an allowlisted environment, never the build's provider keys, and its output is secret-screened ([hooks.d/README.md](hooks.d/README.md)).

## The fleet documentation review

The survey also consolidates the fleet's documentation for review. `python3 -m scripts.context_engine survey --workspace <dir>` reads every checkout under `<dir>` — each on whatever branch it is on, so a set of open documentation PRs can be reviewed together; a symlink to a folder inside another checkout (a monorepo package such as zer0-CMS's `packages/zer0-mistakes/`) is reviewed in place on that checkout's branch — and writes [`context/reports/docs_review.md`](context/reports/docs_review.md): every repository's documents with their one-line summaries and sizes, the words in the files every agent session loads, and each repository's standing against the hub's [documentation framework](https://github.com/bamr87/bamr87/blob/main/docs/specs/DOCS.md) (UPS-DOC). Without `--workspace`, `survey` writes the same review from the default branches beside `fleet_health`; no workflow schedules it, so both reports are as old as the last run someone committed. `survey --local <path>` checks one working tree and writes nothing; with `--coverage` it lists every command, option, environment variable, configuration key and metric that the source declares and no document shows, which is the work list of the documentation cycle in [`OPERATIONS.md`](OPERATIONS.md#9-bring-a-repositorys-documentation-up-to-its-code). Both `--local` and `--workspace` match a checkout to its `_data/fleet.yml` entry by its origin remote as well as by its directory name, so a clone in a directory of any name keeps its entry's kind and `link_exclude`; a monorepo package folder is matched by its directory name alone, because its origin is the containing repository's. For `--local`, `--name` picks the entry by name and `--kind` overrides the entry's kind. The checks reuse the hub's generator, vendored here as `tools/docs_index.py`, so the review and each repository's own `--check` agree.

## Growing the fleet

1. Add the project to [`_data/projects.yml`](_data/projects.yml) (name, repo, url, seed description, topics; optionally `nav:` for sidebar grouping and `collect:` for what counts as official documentation).
2. `python3 -m scripts.context_engine collect <name> && python3 -m scripts.context_engine build` — or just wait for the scheduled workflow.

This repository is the one entry marked `self: true`. It is read from the checkout the engine runs in, not cloned, and its own records in `docs/` (the constitution, ADRs and amendments) count as its pages. What it generates about other repositories does not.

## Documentation

- [`docs/README.md`](../README.md) — the index of this repository's own documents (generated by `tools/docs_index.py`).
- [`AGENTS.md`](AGENTS.md) — commands, layout and conventions for agents and contributors.
- [`MKDOCS.md`](MKDOCS.md) — the site build and its generated navigation; [`PLAN.md`](PLAN.md) — the v3 redesign; [`PRD.md`](PRD.md) — the product spec.
- [`INFRA.md`](INFRA.md) — where every part runs: planes, containers, the x870e model plane, stores, secrets; [`OPERATIONS.md`](OPERATIONS.md) — how to run, reach and recover them; [ADR 0005](../adr/0005-local-model-processing-plane.md) — the proposed local-model processing plane.
- [`context/reports/docs_review.md`](context/reports/docs_review.md) — the fleet documentation review.

## Project structure

| Path | What it is |
|---|---|
| `_data/projects.yml` | Fleet registry — the source of truth |
| `_data/fleet.yml` | Fleet inventory (every public repo + kind) — input to `python3 -m scripts.context_engine survey`, which writes `context/reports/fleet_health.{json,md}` and `docs_review.{json,md}`; separate from the aggregated corpus |
| `scripts/` | Pipeline stages, context engine, gates ([scripts/README.md](scripts/README.md)) |
| `context/` | **Generated** context pyramid (facts, cards, apex, index) |
| `docs/` | **Generated** Obsidian vault: the collected corpus, `docs/brain/` notes, MkDocs site content |
| `mcp/` | MCP query server |
| `notes/` | The one hand-written part of the vault: cross-repository notes, copied to `docs/brain/notes/` |
| `brain_site/` | MkDocs hook and browser assets that publish the vault's wikilinks, backlinks, graph and canvas |
| `overrides/` | MkDocs Material theme overrides: skip link, SEO/Open Graph meta, 404 page, design tokens |
| `hooks.d/` | Build lifecycle hooks |
| `evals/` | Gold questions with the pages that answer them; `python3 -m scripts.context_engine eval` scores the committed pyramid against them ([evals/README.md](evals/README.md)) |
| `tools/` | Vendored hub kit — `unwrap-prose.py` (the one-paragraph-per-line prose gate) and `docs_index.py` (the docs index generator) |
| `tests/` | Unit + integration harness (`python tests/test_runner.py`) |
| `features/`, `verify/` | Hub verify kit — feature index and Playwright user scenarios run by `.github/workflows/verify.yml` |
| `_includes/custom/`, `assets/js/` | Hub page-feedback widget kit (Jekyll-shaped; not yet wired into the MkDocs theme) |
| `_drafts/` | Session hand-off posts drafted for bamr87/it-journey |
| `Dockerfile`, `docker-compose.yml` | Containers for the engine, the stdio MCP server and the site over the bind-mounted checkout, plus the legacy Wiki.js stack ([OPERATIONS.md](OPERATIONS.md)) |
| `AGENTS.md` | Canonical agent instructions (`CLAUDE.md` imports it) |
| `SCHEMA.md` | Root of this repo's structure pyramid |
| `PRD.md` | Product spec for the context engine |
| `PLAN.md` | Redesign plan (v3): audit, target architecture, check catalogue, roadmap |
| `MKDOCS.md` | Site build and generated-navigation documentation |

## Development

```bash
python tests/test_runner.py --type quick     # unit suite
python3 scripts/schema_lint.py check .       # structure drift gate
python3 -m scripts.context_engine navcheck   # nav.yml / context/nav / docs/browse match the corpus
python3 scripts/check_tracked_surfaces.py    # every surface names only git-tracked files
bash scripts/run_doc_checks.sh               # corpus quality checks
python3 tools/unwrap-prose.py --check --exclude '(^|/)SCHEMA\.md$' --exclude '(^|/)CHANGELOG\.md$' --exclude '^docs/'   # one paragraph per line (markdown-oneline.yml scope)
```

If `navcheck` fails, run `python3 -m scripts.context_engine build` and commit the regenerated surfaces. Don't edit them by hand.

## Contributing

Contributions are welcome via pull request. Use [Conventional Commits](https://www.conventionalcommits.org/) and keep the CI checks green. [CONTRIBUTING.md](CONTRIBUTING.md) describes the workflow, and the pull-request template carries the Definition of Done: the fleet's boxes plus this repository's gates. Report a vulnerability privately, as [SECURITY.md](SECURITY.md) describes. AI agents and contributors start with [AGENTS.md](AGENTS.md).

## Changelog

Notable changes are recorded in [CHANGELOG.md](CHANGELOG.md); the full record is in the [commit history](https://github.com/bamr87/README/commits/main).

## License

MIT for the machinery in this repository. Aggregated documentation under `docs/` retains the license of its source repository.

---

Part of the [bamr87 portfolio](https://github.com/bamr87) — browse every project on [Amr's GitHub profile](https://github.com/bamr87).
