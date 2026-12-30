---
source_file: AGENTS.md
source_repo: bamr87/README
source_url: https://github.com/bamr87/README/blob/main/AGENTS.md
title: README
---
# README

> README's direction is to become the ultimate open home for all things fleet knowledge and project context: data, tools, resources and transparency, with crawlers, distillers and MCP so every project's docs stay queryable, for everyone ([constitution](../constitution.md) §1).

## What this repo is

`bamr87/README` (branch `main`) is the fleet's documentation engine. It collects the official documentation of the projects in `_data/projects.yml` into `docs/`, which is an Obsidian vault; generates a second brain over it in `docs/brain/` (concepts, project notes, hot cache, log, health); distills it upward (facts → cards → the apex README); builds a query index, a section index over the corpus (SQLite FTS5, a local build artifact) and a link graph; and serves them to AI clients over MCP. It is a project in its own registry (`self: true`), read from this checkout. Its survey reads every repository in `_data/fleet.yml` and writes two reports: `fleet_health` (scores) and `docs_review` (every repository's documents in one place, checked against the hub's documentation framework, [docs/specs/DOCS.md](https://github.com/bamr87/bamr87/blob/main/docs/specs/DOCS.md)). A scheduled workflow reruns the pipeline, so the context follows the fleet.

A change is done when `python tests/test_runner.py --type quick`, `python3 scripts/schema_lint.py check .`, `python3 -m scripts.context_engine navcheck` and `python3 scripts/check_tracked_surfaces.py` all pass, and the nearest `README.md` says what changed.

## Stack & commands

Python 3 (stdlib + PyYAML, requests, pytest); MkDocs Material for the site; a stdlib MCP server.

```bash
pip install -r requirements.txt                     # pip install -r requirements-docs.txt for the site
python3 -m scripts.context_engine collect           # clone, select, normalize, weave links, write docs/ (--workspace DIR reads checkouts)
python3 -m scripts.context_engine build             # rebuild the pyramid (--ai auto|off|anthropic|xai|local|mock)
python3 -m scripts.context_engine index             # only the local section index (after a clone or a pull); no tracked file changes
python3 -m scripts.context_engine sync              # registry -> repos.txt, .kilocodeignore
python3 -m scripts.context_engine hot               # second brain: also note / neighbours / lint / save
python3 -m scripts.context_engine query <terms>     # also: card / facts / apex / status / projects / fleet / nav
python3 -m scripts.context_engine query <terms> --scope corpus   # the section index: the section that answers, with a snippet
python3 -m scripts.context_engine survey [repo]     # fleet survey of default branches -> fleet_health + docs_review
python3 -m scripts.context_engine survey --workspace ~/github   # review local checkouts -> docs_review only
python3 -m scripts.context_engine survey --local PATH           # one working tree, nothing written (--coverage: declared names no document shows)
python3 -m scripts.context_engine eval               # retrieval, faithfulness, the cost of an answer and the agent-trace rubric
python3 -m scripts.context_engine usage              # what this machine's agent sessions did with the answers; --propose drafts gold questions
python tests/test_runner.py --type quick            # unit suite (the CI gate)
python3 scripts/schema_lint.py check .              # SCHEMA drift gate
python3 -m scripts.context_engine navcheck          # nav surfaces match the corpus (fix: rebuild)
python3 scripts/check_tracked_surfaces.py           # surfaces name only git-tracked files
bash scripts/run_doc_checks.sh [--apply]            # corpus quality checks / fixers
python3 tools/unwrap-prose.py --check --exclude '(^|/)SCHEMA\.md$' --exclude '(^|/)CHANGELOG\.md$' --exclude '^docs/'   # one paragraph per line, same scope as markdown-oneline.yml
python3 tools/docs_index.py --check                 # docs/README.md index is fresh
```

## Layout

See [`SCHEMA.md`](SCHEMA.md) and each directory's own `SCHEMA.md`. The pipeline, left to right:

| Stage | Input | Output | Entry point |
| --- | --- | --- | --- |
| Collect | registry `collect:` rules | `docs/{project}/`, `context/vault/collect.json`, `log.jsonl` | `collect.py` (a repo it cannot fetch fails the run) |
| Validate | `docs/` | reports, in-place fixes | `scripts/run_doc_checks.sh` |
| Report corpus | `docs/` | `docs/results/*.json` | `generate_docs_report.py` |
| Brain | `docs/` + registry `brain:` + `notes/` | `docs/brain/`, `docs/.obsidian/`, `context/vault/synthesis.json` | `brain.py` |
| Navigate | `docs/` + registry `navigation:` | `context/nav/`, `nav.yml`, `docs/browse/` | `scripts/context_engine/navigator.py` |
| Distill | corpus + registry + nav | `context/` pyramid, README AUTO span, `docs/index.md` | `python3 -m scripts.context_engine build` |
| Chunk | the registered corpora and this repo's records, via the page store, + registry `processing.chunk` | `.cache/knowledge.db` (SQLite FTS5, never committed), its fingerprint in the manifest | `chunk.py`, `sections.py` |
| Survey | `_data/fleet.yml` or local checkouts | `context/sources/`, `context/reports/{fleet_health,docs_review}.*` | `survey.py`, `gather/`, `analyze/` |
| Graph | `docs/` | `context/vault/graph.json` | `vault.py` |
| Serve | `context/` | CLI and MCP answers | `cli.py`, `mcp/server.py` |
| Evaluate | `evals/questions.yml` + the pyramid | retrieval, faithfulness, answer cost and agent attribution (stdout) | `evaluate.py`, `usage.py` |
| Publish | `docs/` + the graph + `context/nav/` | the site: wikilinks, backlinks, the graph explorer, the Atlas, canvas, workspace | `brain_site/hook.py`, `brain_site/views.py`, `brain_site/explorer.py` |

Engine modules (`scripts/context_engine/`): `registry` (registry, collection, navigation and brain rules) → `collect` (the ETL) → `vault` (what a note and a link are; the one link resolver) → `extractor` (facts; its rollups read every page, so there is no separate corpus index) → `brain` (generated notes) → `navigator` (one nav tree for `context/nav/`, `nav.yml`, `docs/browse/`) → `synthesizer` (cards) → `assembler` (apex, AUTO span, site index, context SCHEMA) → `chunk` (pages cut into sections at H1–H3) → `sections` (the FTS5 section index) → `terms` (the one tokenizer) → `indexer` (the card index and the manifest) → `query` (the one read path for CLI and MCP; `search_scoped` covers cards, the corpus or both) → `builder`/`cli`. `pages.py` is the page store every stage reads `docs/` through (one per build, refreshed before each stage that reads it) and holds the one front-matter parser, `parse_front_matter`. `ai.py` is the provider-agnostic enrichment layer (hosted, or `--ai local` against the x870e node's OpenAI-compatible server, ADR 0005), `ai_cache.py` keeps model-written prose under the hash of its input in `context/enrich/` so a keyless build reproduces it, and `screen.py` is the injection screen on what goes into it and comes out of it, cached text included; `redact.py` (secrets) and `hidden.py` (hidden carriers) screen every page at collect. `analyze/` holds the survey checks; `analyze/framework.py` is the UPS-DOC rows, `analyze/surface.py` documentation coverage (G11: the commands, options, variables, keys and metrics a program declares, against its documents) and `analyze/review.py` the docs review. `evaluate.py` is the eval gate: retrieval against `evals/questions.yml`, faithfulness of each card to its facts, the characters an MCP client reads to reach an answer, and attribution of an agent trace. `usage.py` is its feedback half: it reads local agent sessions, never writes, and proposes questions for a person to confirm. `scripts/harmonize/` is a legacy, optional Grok-only reorganizer outside the pipeline.

## Conventions

- **Backlog of record:** GitHub Issues with the fleet labels. **Definition of Done:** `.github/pull_request_template.md`. **Decisions:** `docs/adr/`.
- **Commits:** Conventional Commits. **Branches:** `feature/`, `fix/`, `docs/`, `refactor/`, `test/`, `chore/` off `main`. `CHANGELOG.md` is release-please's.
- **Registry first.** `_data/projects.yml` is the only hand-edited definition of what is aggregated. It owns what counts as official documentation (`collect:`), the navigation contract (grouping, labels, depth, exclusions) and the rules for generated notes (`brain:`). `_data/fleet.yml` is the separate, hand-maintained inventory the survey reads. Never edit `repos.txt`.
- **Generated surfaces are never hand-edited:** `context/**`, `docs/**` (the corpus, `docs/brain/`, `docs/index.md`, `docs/browse/`), `repos.txt`, `.kilocodeignore`, `nav.yml`, and the README `AUTO:projects` span. Fix the registry, the upstream repo or the engine, then rebuild. Never add a `nav:` key to `mkdocs.yml` (it would shadow the inherited one).
- **Builds succeed with no key** (heuristic mode) and are diff-stable: outputs carry corpus fingerprints, not timestamps. Keep it that way.
- **The corpus layout is the navigation contract.** `collect.py` keeps each upstream's directory structure under `docs/{repo}/`; don't flatten it. Its one rename is a dot-prefixed segment (`.github` → `dot-github`), because neither GitHub Pages nor Obsidian shows those.
- **`docs/` is an Obsidian vault, and `vault.py` is the only link resolver.** The crawl, the notes, the query layer and `brain_site/hook.py` all use it, so they cannot disagree. Write durable cross-repository knowledge in `notes/`, the one hand-written source in the vault. Published ≠ navigable: `navigation.publish_hidden`/`navigate_hidden` and `nav.yml` `not_in_nav` declare the gap.
- **Every page must be safe in the nav:** `scripts/fix_frontmatter_icons.py` normalizes upstream `icon:` values at ingest and in `run_doc_checks.sh --apply`.
- **No credential reaches the corpus:** `collect.py` runs every page through the secret screen (`scripts/context_engine/redact.py`). A GitHub, Anthropic, xAI, AWS or Slack token or a PEM private key is replaced with `[REDACTED:<kind>]`, listed in `docs/results/secret_screen.json` without its value, and the crawl fails before it commits. Revoke the credential and remove it upstream; the placeholder allowlist (`your…`, `example`, `xxxx`, …) is for documentation examples, never a way to let a real value through.
- **The MCP server is read-only**; never add write tools. It reads through `query.py` and runs on Python 3.9 with the standard library alone. A new tool goes in the lists in `README.md`, `mcp/README.md` and `assembler.py`; a test compares them with `TOOLS`.
- **An MCP answer is paid for by the character.** It carries what an agent needs for the next step, says what it left out, and names each repository's commit once (`_meta` has the full record). `TestAnswerSize` and the eval's `max_answer_chars` hold it; raise neither to make a change pass.
- **Provenance names what was read.** An answer's `commit` is the one collect crawled (`context/vault/collect.json`), or null; never a fingerprint or the survey's head. Only the `self: true` project and generated text are first-party.
- **The site's workspace is a reader too** (`brain_site/assets/workspace.js`, `/brain/workspace/`). It shows the pages `hook.py` rendered and the links in `graph.json`; never give it a Markdown renderer, a link resolver or a request that writes. Its layout lives in the reader's `localStorage`.
- **Front matter is the corpus contract** (`title`, `tags`, `category`, dates), and `pages.parse_front_matter` is the one reading of it: a block that is not a YAML mapping is not front matter and stays in the body. Processing scripts stay front-matter-aware and idempotent, because the `--apply` fixers run repeatedly in CI. Card and fact contracts change in `synthesizer.py`/`extractor.py`, never in their outputs.
- **Hooks** (`hooks.d/<stage>/` executables, one directory per stage in `config.HOOK_STAGES`) are non-fatal unless `CONTEXT_HOOKS_STRICT=1`. They run with an allowlisted environment that never carries the build's provider keys (extra variables are named in `CONTEXT_HOOK_ENV`), and their output is secret-screened before it is logged ([hooks.d/README.md](hooks.d/README.md)).
- **The corpus is untrusted input.** `collect.py` drops hidden carriers at ingest (`hidden.py`); `screen.py` screens facts and AI output at build (`enrichment: quarantined`, fatal under `CONTEXT_INJECTION_STRICT=1`). Upstream text goes into a prompt only through `ai.wrap_facts`.
- **Tests:** unit tests in `tests/unit/test_cases/` (unittest discovery); `test_context_engine.py` covers the engine, schema lint and MCP dispatch and `test_fleet_survey.py` the survey and the docs framework checks — extend them with the code. `test_brain_site.py` runs the node suite in `tests/js/` for the browser scripts (skipped where node is missing). Integration tests (`--type integration`) clone real repos and need the network.
- **One paragraph per line** (`tools/unwrap-prose.py`, vendored — never edit it here). The crawl unwraps the corpus at ingest, because a push to `main` can only fail the prose gate.
- **SCHEMA protocol:** a structural change updates the governing `SCHEMA.md` in the same commit; `scripts/`, `_data/` and `mcp/` are `coverage: full`. New scripts fit a pipeline stage and get a row in `scripts/SCHEMA.md` and a section in `scripts/README.md`.
- **Never:** push to `main`, commit lockfiles or secrets, suppress type errors, leave empty exception handlers, or edit generated files by hand.
- `PRD.md` is the engine's product spec (v2); [`PLAN.md`](PLAN.md) is the v3 redesign (check catalogue, roadmap) — read it before structural work and update its roadmap when a phase ships. [`MKDOCS.md`](MKDOCS.md) documents the site and its generated navigation.

## CI and the site

- `aggregate-docs.yaml` (weekly + manual; kill switch for the cron: repository variable `AGGREGATE_DOCS_ENABLED=false`): sync → collect → build (AI enrichment when keys exist) → schema lint → `navcheck` → tracked-surfaces check → commit. `docs/` and `context/` churn on their own; treat them as build artifacts.
- `docs-quality-check.yaml` (PRs, `quality/*`): schema lint, `navcheck`, `check_tracked_surfaces.py`, then doc lint and front matter checks.
- `deploy-pages.yaml`: runs after each refresh and on pushes; builds MkDocs Material (not `--strict`; aggregated pages carry expected broken cross-references) and publishes `docs/` to Pages. Its first job builds Gephi Lite for `/brain/explorer/` (`scripts/build_gephi_lite.sh`, into the git-ignored `brain_site/gephi-lite/`; never commit it, it is GPL-3.0), and the site deploys without the explorer if that job fails. `ci.yml` calls the hub's `standard-ci.yml`.
- `docker-compose.yml` runs the engine (`docker compose run --rm engine <command>`), the stdio MCP server (`run --rm -T mcp`) and the site (`--profile standalone up -d site`, `127.0.0.1:8002/README/`) from the bind-mounted checkout, plus the legacy Wiki.js stack (`--profile wikijs`, `scripts/wiki-manage.sh`). Every service sits behind a profile, so a bare `up` starts nothing. Where each part runs, its ports, stores and the x870e model plane are in [`INFRA.md`](INFRA.md); procedures in [`OPERATIONS.md`](OPERATIONS.md); the local-model processing plane is [ADR 0005](../adr/0005-local-model-processing-plane.md) (proposed).

## Fleet context

A submodule of [bamr87/bamr87](https://github.com/bamr87/bamr87): commit and push here first, then the hub bumps its pointer. The hub owns the standards this repo checks (`specs/`, including the documentation framework), and the files it vendors (`tools/unwrap-prose.py`, `tools/docs_index.py`, and the page-bridge payload `docs/assets/js/fleet-assist.js`, mounted by `overrides/main.html` only under `FLEET_ASSIST=1 mkdocs serve`) stay byte-identical to the hub's copies. The fleet-pulse doctor and the hub's issue pipeline act on this repo like any other.

## Standard deviations

- UPS-DOC-04: `docs/` is the generated MkDocs corpus, so this repository's own operator docs (`PLAN.md`, `MKDOCS.md`, `INFRA.md`, `OPERATIONS.md`, `WIKIJS-QUICKSTART.md`) stay at the root. Its docs index covers the root and `docs/adr/` only.

## Governance

Read [`docs/constitution.md`](../constitution.md) before changing anything: it is the highest-precedence rule set here and wins over this file when they disagree. It changes only through a numbered record in [`docs/amendments/`](../amendments/README.md), ratified by the maintainer merging the PR; agents propose, never merge. Every user-facing feature has a stable id in [`features/features.yml`](features/features.yml) with `status`, location and the PRD requirement ids it serves; the PRD's "Feature catalog" block is generated from it (`python3 <bamr87/bamr87>/tools/governance_lint.py prd-sync . --write`; check with `… check .`). Never hand-edit that block or `CHANGELOG.md`.
