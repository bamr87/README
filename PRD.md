# PRD — README context engine (v2)

> v2 repurposes this repository from a generic documentation aggregator
> (the v1 MVP, preserved in git history) into the **consolidated README of
> the bamr87/bamr87 monorepo**: a dedicated, continuously evolving context
> engine — MCP- and AI-augmented — that describes every submodule in the
> fleet and can be queried by humans, CI, and AI agents.

**Backlog of record:** https://github.com/bamr87/README/issues (GitHub Issues with the fleet labels). This PRD says what the engine must do; the work itself is tracked as issues, never as a list here.

## 1. Problem

The bamr87 monorepo manages a fleet of independent project repos. Knowledge about the fleet is scattered across dozens of READMEs and doc trees that drift, duplicate, and go stale. Humans can't hold the whole picture; AI agents working on any one repo lack cheap, current context about the others. Hand-maintaining a master README does not scale past a handful of projects.


## 1.1 Missions

README's direction is to become the ultimate open home for all things fleet knowledge and project context — data, tools, resources and transparency, gathered in one place that anyone can inspect and reuse.

1. **Provide data, tools, resources and transparency for all stakeholders, maintainers, documentation practitioners, agent builders and the general public.** Humans who cannot hold the whole fleet in their head, AI agents working in any one repo, and the general public are first-class audiences. The aim is a shared, open commons: the same sources, the same tools, and the same trail of evidence for everyone.
2. **Make knowledge about every project in the fleet cheap, current and queryable, so humans and AI agents can look it up instead of relying on stale or scattered READMEs.** Crawlers and distillers build that context; an MCP interface is one way to serve it. Hand-maintaining a master README does not scale past a handful of projects — the engine exists so it does not have to.
3. **Put that context in every human's and agent's hands, and make reviewing a repository's documentation against the fleet framework effortless and repeatable.** Serve it as a context pyramid and a review path for every repository — an open toolkit for working with all things fleet knowledge and project context.

These missions set the course; they do not claim the work is finished. They serve the existing constitution and PRD problem statement: fleet knowledge is scattered and goes stale; agents lack cheap, current context. The earlier §1 paragraph is absorbed into these three. Every feature must trace to them.

## 2. Vision

A README that is **built, not written**. This repo crawls the fleet, distills what it finds into a pyramid of context, publishes the apex as the consolidated README, and serves the whole pyramid through query interfaces. Because the pipeline reruns on a schedule, the context grows and corrects itself as the fleet evolves.

## 3. Architecture — the pyramid (per the monorepo SCHEMA protocol)

| Layer | Artifact | Audience | Producer |
|---|---|---|---|
| L0 apex | `context/README.md` + root README `AUTO:projects` span + `docs/index.md` | humans skimming the fleet | assembler |
| L1 cards | `context/cards/<project>.md` | humans + agents needing one project's essence | synthesizer |
| L2 facts | `context/facts/<project>.json` | machines, diffing, enrichment prompts | extractor |
| L3 corpus | `docs/<project>/**` | deep dives, full-text search | aggregation stages 1–4 |
| Navigation | `context/nav/<project>.json` + `nav.yml` + `docs/browse/**` | readers browsing the site, and any other frontend | navigator |
| Query | `context/index/` + CLI + MCP server | everyone | indexer + `mcp/server.py` |

Supporting contracts:

- **Registry as source of truth** — `_data/projects.yml`; `repos.txt` and every generated surface are regenerated from it, never hand-edited.
- **SCHEMA.md pyramid** — every governed directory carries a SCHEMA.md
(structure table, placement, forbidden); `scripts/schema_lint.py check .` is the drift gate, wired into CI, matching the parent monorepo protocol.
- **Navigation contract** — the `navigation:` block in `_data/projects.yml`
(grouping, section labels, depth cap, exclusions) plus each corpus's own folder hierarchy. The sidebar is *derived* from these two; it is never curated by hand, so it cannot drift from what is published.
- **Hooks** — `hooks.d/<stage>/` executables run at each engine stage, the extension point for AI orchestration around the pipeline.

## 4. Functional requirements

Requirement ids are stable: features cite them in `features/features.yml` (`prd:`), and an id is never renumbered or reused.

- **FR1 · Collect**: take the official documentation of every active registry project in one stage: clone, select by the `collect:` rules, screen for secrets, normalize, weave links, write `docs/`, and remove what upstream dropped. An unreachable repository is frozen, not lost. This repository is a project like the others (`self: true`), read from the running checkout.
- **FR2 · Extract**: derive per-project facts offline from the corpus: identity (title/summary/headings), governance signals (SCHEMA.md, CLAUDE.md, AGENTS.md, …), structure, rollups (tags/categories/languages/words), key documents (what the README points at first), and a corpus fingerprint for change detection.
- **FR3 · Navigate**: turn each corpus's folder hierarchy into one canonical navigation tree — sections from folders, landing pages from `index.md`/`README.md`, labels from frontmatter titles, ordering from frontmatter and the registry, grouping from `nav.groups` — and render it to three surfaces: `context/nav/*.json` (frontend-agnostic), `nav.yml` (the MkDocs sidebar plus the matching `exclude_docs`), and `docs/browse/*.md` (human content maps). No sidebar entry may point at a page the reader cannot open, and any published page deliberately left out of the sidebar must be declared as such (`not_in_nav`) rather than silently orphaned.
- **FR4 · Synthesize**: render facts into per-project cards with a frontmatter contract; optionally AI-enrich the essence paragraph.
- **FR5 · Assemble**: build the consolidated apex README; inject the fleet table into the root README `AUTO:projects` span; mirror the fleet overview to the published site home (`docs/index.md`).
- **FR6 · Index**: build a term index + manifest so queries need no rescan. A card is indexed by what it says about its project, never by the text every card shares; navigation section titles are indexed alongside. The index records the commit each project was crawled at.
- **FR7 · Serve**: answer queries via CLI (`query/card/facts/nav/apex/status/projects/features/index/usage`) and via MCP (`list_projects`, `get_project`, `search_context`, `get_readme`, `get_nav`, `get_doc`, `get_schema`, `context_status`, `get_note`, `get_neighbours`, `get_hot`, `vault_lint`, `find_features` + `context://` resources).
- **FR8 · Evolve**: scheduled CI re-crawls, rebuilds, schema-lints, and commits; hooks allow agents to extend every build.
- **FR9 · Read a document** (shipped, README-010, #59): an MCP `get_doc` tool returns one corpus page by path, or one section of it by `path#anchor`, confined to Markdown pages inside `docs/` and capped in size, so a client can follow a `search_context`/`get_nav` pointer without leaving MCP.
- **FR10 · Provenance** (shipped, README-011, #60): every MCP answer that carries corpus or generated text names its source (engine or upstream repo), the commit it was crawled at, path, enrichment mode and a trust marker, with upstream text fenced as untrusted data. This repository's own text is first-party.
- **FR11 · Survey and docs review**: survey the documentation of every repository in the fleet inventory (`_data/fleet.yml`) on its default branch — a shallow clone each, run through the registered checks and scored — and write a manifest per repository (`context/sources/<name>.json`), the health report (`context/reports/fleet_health.{json,md}`) and the docs review (`context/reports/docs_review.{json,md}`): every repository's documents in one place, checked against the hub's documentation framework (`specs/DOCS.md`). `survey --workspace DIR` reviews the local checkouts under `DIR`, each on its current branch, and writes only the docs review; `survey --local PATH` checks one working tree and writes nothing, and with `--coverage` lists every command, option, environment variable, configuration key and metric that its source declares and no document shows. The survey never touches the corpus, the navigation surfaces or the pyramid.
- **FR12 · Vault**: `docs/` opens as an Obsidian vault. Every link is resolved by one resolver, and permalink and title links that would not resolve in Obsidian or MkDocs are woven into path-qualified wikilinks at ingest.
- **FR13 · Second brain**: each build regenerates notes in `docs/brain/`: concepts from shared tags and unanswered links, project notes, a hot cache, a change log and vault health, with AI summaries cached so a keyless build reproduces them. `notes/` holds hand and agent-written notes.
- **FR14 · Obsidian on the site**: the published site shows wikilinks, callouts, backlinks, a global and a local graph, hover previews, a quick switcher, a canvas and a table of every note.
- **FR15 · Workspace**: the published site opens the vault in one window at `/brain/workspace/`: a file explorer, tabs and split panes, a search over titles, tags, paths and summaries, backlinks, outgoing links, an outline, a local graph and a command palette, on a desktop and on a phone. It reads the graph and the pages the site already publishes, so it renders no Markdown and resolves no link itself, and it writes nothing but its layout, in the reader's own browser.
- **FR16 · Evaluate**: score the committed pyramid with no API key. Retrieval reports whether each gold question in `evals/questions.yml` places its expected page in the top hits, of the cards or, for a `scope: corpus` question, of its project's sections. Faithfulness reports whether every card states only numbers, paths and identity its fact sheet carries. An agent trace is attributed from the pages the tools returned (`retrieval_hit`, `agent_ignored`, `retrieval_miss`, `no_retrieval`), and a keyless completer that cites exactly those pages guards the rubric. Cost reports the characters and calls an MCP client spends to reach an expected page, and the mean is held under the budget in the question file. `usage` reads this machine's agent sessions, reports which returned row an agent opened and which corpus pages it read as files instead, and proposes questions for a person to confirm. A provider completion is reported and stays outside the gate unless asked.
- **FR17 · Search the corpus by section** (README-024, ADR 0005 P2): every build cuts the registered corpora and this repository's own records into sections at H1–H3 and indexes them with SQLite FTS5 in `.cache/knowledge.db`, which is never committed. `query --scope corpus|all` and MCP `search_context` with `scope` return the section that answers, with its page, heading anchor, breadcrumb, document type, tier, crawled commit and a snippet, ranked by BM25 with heavier title and heading weights and a document-type prior. The manifest records the index's fingerprint, so a stale local index is reported; `index` builds it alone, without touching a tracked file. The eval gates the `scope: corpus` gold questions on it, and reports section hit@1 and hit@5 for the others without gating on them.

## 5. Non-functional requirements

- **NFR1 · Offline-first**: a full build must succeed with no network and no API keys (heuristic enrichment); AI is an enhancement, never a dependency.
- **NFR2 · Deterministic surfaces**: generated markdown carries fingerprints, not timestamps — reruns over an unchanged corpus produce empty diffs.
- **NFR3 · Dependency-light**: engine + MCP server run on pyyaml/requests + stdlib; the MCP server is stdlib-only.
- **NFR4 · Provider-agnostic AI**: Anthropic, xAI and a local OpenAI-compatible server (NFR7) supported behind one interface with a mock for tests; keys and endpoints via environment only.
- **NFR5 · Gate-friendly**: schema lint and unit suite run in the standard CI gate; failures block merges, not the cron.
- **NFR6 · Navigable by construction**: a page that cannot be placed in a navigation entry is a corpus defect, not a nav exception. Frontmatter that breaks nav rendering (an unresolvable `icon:`) is normalized at ingest.
- **NFR7 · Local models, reproducible output**: an OpenAI-compatible model server (`OPENAI_BASE_URL`, the x870e node's llama-server) is a provider chosen only by name (`--ai local`), its models named by role in the registry and recorded with the revision they were served from; every model-written paragraph is cached under the hash of its input, so a build with no provider reproduces it and a changed input never serves stale prose (ADR 0005).

## 6. Interfaces

The commands and gates `AGENTS.md` names (§ Stack & commands):

```bash
# pipeline and queries
python3 -m scripts.context_engine collect [<name>...] [--workspace DIR]   # clone, screen, normalize, weave, write docs/ (FR1)
python3 -m scripts.context_engine hot | note <target> | neighbours <target> | lint | save <title> <body>   # the vault (FR12-FR13)
python3 -m scripts.context_engine build [--ai auto|off|anthropic|xai|mock]
python3 -m scripts.context_engine sync|status|projects
python3 -m scripts.context_engine hot | note <target> | neighbours <target> | lint | save <title> <body>
python3 -m scripts.context_engine query <terms> | card <name> | facts <name> | apex
python3 -m scripts.context_engine nav [<name>] [--depth N] [--json]
python3 -m scripts.context_engine fleet [--json]         # the survey's inventory (_data/fleet.yml)
python3 -m scripts.context_engine survey [repo ...]      # default branches -> fleet_health + docs_review (FR11)
python3 -m scripts.context_engine survey --workspace DIR # local checkouts -> docs_review only
python3 -m scripts.context_engine survey --local PATH    # one working tree, nothing written [--coverage]
python3 mcp/server.py                                    # stdio MCP; registered in .mcp.json

# gates
python tests/test_runner.py --type quick                 # unit suite (the CI gate)
python3 scripts/schema_lint.py check .                   # SCHEMA drift gate
python3 -m scripts.context_engine navcheck               # nav surfaces match the corpus (fix: rebuild)
python3 scripts/check_tracked_surfaces.py                # surfaces name only git-tracked files
bash scripts/run_doc_checks.sh [--apply]                 # corpus quality checks / fixers
python3 tools/unwrap-prose.py --check --exclude '(^|/)SCHEMA\.md$' --exclude '(^|/)CHANGELOG\.md$' --exclude '^docs/'   # one paragraph per line
python3 tools/docs_index.py --check                      # docs/README.md index is fresh
```

## Feature catalog

<!-- features:start v1 · generated by bamr87/bamr87 tools/governance_lint.py prd-sync from features/features.yml — edit the catalog, then re-run; do not edit this table by hand -->
Every user-facing capability has a stable id in the feature catalog [`features/features.yml`](features/features.yml). Each entry names the PRD requirements it serves (`prd:`); the trace below is the reverse view.

| ID | Feature | Status | Where | Requirements |
| --- | --- | --- | --- | --- |
| [README-001](features/features.yml) | Crawl | shipped | [`scripts`](scripts) · [`PRD.md`](PRD.md) | FR1 |
| [README-002](features/features.yml) | Extract | shipped | [`context`](context) · [`PRD.md`](PRD.md) | FR2 |
| [README-003](features/features.yml) | Navigate | shipped | [`context`](context) · [`PRD.md`](PRD.md) | FR3 |
| [README-004](features/features.yml) | Synthesize | shipped | [`context`](context) · [`PRD.md`](PRD.md) | FR4 |
| [README-005](features/features.yml) | Assemble | shipped | [`context`](context) · [`PRD.md`](PRD.md) | FR5 |
| [README-006](features/features.yml) | Index | shipped | [`context`](context) · [`PRD.md`](PRD.md) | FR6 |
| [README-007](features/features.yml) | Serve | shipped | [`mcp`](mcp) · [`PRD.md`](PRD.md) | FR7 |
| [README-008](features/features.yml) | Evolve | shipped | [`hooks.d`](hooks.d) · [`PRD.md`](PRD.md) | FR8 |
| [README-009](features/features.yml) | Published fleet documentation site | shipped | route `/` · [`MKDOCS.md`](MKDOCS.md) | FR3, FR5 |
| [README-010](features/features.yml) | MCP get_doc tool | shipped | [`mcp/server.py`](mcp/server.py) · [`mcp/README.md`](mcp/README.md) | FR9 |
| [README-011](features/features.yml) | MCP provenance and trust markers | shipped | [`mcp/server.py`](mcp/server.py) · [`mcp/README.md`](mcp/README.md) | FR10 |
| [README-012](features/features.yml) | Fleet survey and docs review | shipped | [`scripts/context_engine/survey.py`](scripts/context_engine/survey.py) · [`README.md`](README.md) | FR11 |
| [README-013](features/features.yml) | Missions in constitution §1 | planned | [`docs/constitution.md`](docs/constitution.md) | §1.1 |
| [README-014](features/features.yml) | Collect | shipped | [`scripts/context_engine/collect.py`](scripts/context_engine/collect.py) · [`scripts/README.md`](scripts/README.md) | FR1 |
| [README-015](features/features.yml) | Obsidian vault | shipped | [`scripts/context_engine/vault.py`](scripts/context_engine/vault.py) · [`README.md`](README.md) | FR12 |
| [README-016](features/features.yml) | Second brain notes | shipped | [`scripts/context_engine/brain.py`](scripts/context_engine/brain.py) · [`README.md`](README.md) | FR13 |
| [README-017](features/features.yml) | Obsidian views on the site | shipped | route `/brain/` · [`MKDOCS.md`](MKDOCS.md) | FR14 |
| [README-018](features/features.yml) | Vault reads for agents | shipped | [`mcp/server.py`](mcp/server.py) · [`mcp/README.md`](mcp/README.md) | FR7 |
| [README-019](features/features.yml) | Vault workspace | shipped | route `/brain/workspace/` · [`MKDOCS.md`](MKDOCS.md) | FR15 |
| [README-020](features/features.yml) | Atlas and project emblems | shipped | route `/brain/atlas/` · [`MKDOCS.md`](MKDOCS.md) | FR14 |
| [README-021](features/features.yml) | Fleet feature catalog (find_features) | shipped | [`scripts/context_engine/features.py`](scripts/context_engine/features.py) · [`scripts/README.md`](scripts/README.md) | FR1, FR7 |
| [README-022](features/features.yml) | Context eval | shipped | [`scripts/context_engine/evaluate.py`](scripts/context_engine/evaluate.py) · [`evals/README.md`](evals/README.md) | FR16 |
| [README-023](features/features.yml) | Local-model enrichment and the completion cache | shipped | [`scripts/context_engine/ai.py`](scripts/context_engine/ai.py) · [`scripts/README.md`](scripts/README.md) | FR4, NFR7 |
| [README-024](features/features.yml) | Corpus search by section | shipped | [`scripts/context_engine/sections.py`](scripts/context_engine/sections.py) · [`scripts/README.md`](scripts/README.md) | FR17 |
| [README-025](features/features.yml) | Graph explorer (Gephi Lite) | partial | route `/brain/explorer/` · [`MKDOCS.md`](MKDOCS.md) | FR14 |

**Requirement → feature trace**

| Requirement | Features |
| --- | --- |
| FR1 | README-001, README-014, README-021 |
| FR2 | README-002 |
| FR3 | README-003, README-009 |
| FR4 | README-004, README-023 |
| FR5 | README-005, README-009 |
| FR6 | README-006 |
| FR7 | README-007, README-018, README-021 |
| FR8 | README-008 |
| FR9 | README-010 |
| FR10 | README-011 |
| FR11 | README-012 |
| §1.1 | README-013 |
| FR12 | README-015 |
| FR13 | README-016 |
| FR14 | README-017, README-020, README-025 |
| FR15 | README-019 |
| FR16 | README-022 |
| NFR7 | README-023 |
| FR17 | README-024 |
<!-- features:end -->

## 7. Success criteria

- Adding a project = one registry entry; the next build produces its card, facts, apex row, and query answers with no other edits.
- An AI client in this repo can answer "what is <project> and where are its docs?" from MCP alone, without cloning the project.
- Drift (structure vs SCHEMA.md, registry vs surfaces) fails the gate rather than silently accumulating.
- The published site home and the root README never need hand edits.
- Every published page is reachable from the sidebar in at most `max_depth`
clicks, and the sidebar needs no hand edits when a corpus gains or loses folders — `mkdocs build` reports no "pages not included in the nav".

## 8. Future work

- Enrich facts from full clones (manifests, languages, git activity) during the aggregation window, not just the markdown mirror.
- Embedding-based retrieval behind the same `search_context` contract (ADR 0005 P4: the x870e embedder and a Qdrant collection).
- Cross-project relationship graph (shared topics/links) as an L2 artifact.
- A second frontend over `context/nav/*.json` (the trees are renderer- agnostic on purpose) — e.g. the Wiki.js stack or a static SPA.
- Fold the harmonize (Grok) corpus-reorganization system onto the same provider-agnostic AI layer.
