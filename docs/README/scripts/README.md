---
author: Amr Abdel-Motaleb
category: scripts
created: 2025-12-04
description: Pipeline stages for the README context engine - aggregation, processing,
  validation, context distillation, query serving, AI enrichment, and quality gates
lastModified: 2026-07-17
source_file: scripts/README.md
source_repo: bamr87/README
source_url: https://github.com/bamr87/README/blob/main/scripts/README.md
tags:
- documentation
- automation
- python
- bash
- quality-assurance
- ai
- context-engine
- mcp
title: Documentation Processing Scripts
version: 2.0.0
---

# Documentation Processing Scripts

This directory contains a comprehensive suite of automation scripts for documentation aggregation, processing, validation, AI-powered harmonization, and quality assurance. These scripts work together to maintain consistent, high-quality documentation across multiple repositories.

## Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Script Inventory](#script-inventory)
  - [Collect](#collect-context_enginecollectpy)
  - [Vault and brain](#vault-and-brain-context_enginevaultpy-context_enginebrainpy)
  - [Quality Assurance Scripts](#quality-assurance-scripts)
  - [AI Harmonization System](#ai-harmonization-system)
  - [Orchestration Scripts](#orchestration-scripts)
- [Usage Guide](#usage-guide)
- [Configuration](#configuration)
- [Dependencies](#dependencies)
- [Workflow Integration](#workflow-integration)

---

## Overview

The documentation processing pipeline automates the following tasks:

1. **Aggregation**: Clone/update repositories and extract documentation files
2. **Processing**: Categorize, add frontmatter, and organize documentation
3. **Validation**: Check for missing metadata, formatting issues, and consistency
4. **Cleanup**: Normalize tags, fix whitespace, and standardize structure
5. **Navigation**: Turn the corpus folder hierarchy into the published sidebar — grouped, titled and ordered per the registry's `navigation:` contract (`scripts/context_engine/navigator.py`)
6. **Context distillation**: Build the context pyramid (facts → cards → apex README) from the corpus and the fleet registry (`scripts/context_engine/`)
7. **Serving**: Answer queries and navigation trees over the pyramid via CLI and the MCP server (`mcp/server.py`)
8. **Schema gate**: Validate the repo's SCHEMA.md structure pyramid (`schema_lint.py`)
9. **AI Harmonization** (optional/legacy): Intelligent corpus reorganization using the Grok API

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   Repository    │────▶│   Collect       │────▶│   Vault         │
│   Sources       │     │   (collect.py)  │     │   docs/         │
└─────────────────┘     └─────────────────┘     └─────────────────┘
                                                        │
                        ┌───────────────────────────────┘
                        ▼
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   Quality       │◀────│   Validation    │◀────│   Organized     │
│   Reports       │     │   Scripts       │     │   docs/         │
└─────────────────┘     └─────────────────┘     └─────────────────┘
                                                        │
                        ┌───────────────────────────────┘
                        ▼
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   Harmonized    │◀────│   AI Analysis   │◀────│   Grok API      │
│   Documentation │     │   & Actions     │     │   Agent         │
└─────────────────┘     └─────────────────┘     └─────────────────┘
```

---

## Architecture

### Directory Structure

```
scripts/
├── check_frontmatter.py    # YAML frontmatter validator
├── clean_frontmatter.py    # Frontmatter normalizer
├── fix_frontmatter_icons.py # Navigation gate: icon: frontmatter normalizer
├── fix_h1.py               # H1 heading fixer
├── fix_whitespace.py       # Trailing whitespace remover
├── generate_docs_report.py # Quality report generator (docs/results/)
├── lint_docs.py            # Documentation linter
├── normalize_tags.py       # Tag normalization utility
├── run_doc_checks.sh       # Quality check orchestrator
├── schema_lint.py          # SCHEMA.md pyramid drift gate
├── check_tracked_surfaces.py # Integrity gate: surfaces reference tracked files
├── fix_mkdocs_links.py     # MkDocs link converter/validator (outside the pipeline)
├── mkdocs_quality_report.py # MkDocs compatibility/quality analyzer (outside the pipeline)
├── analyze_doc_structure.py # Corpus structure analysis utility (outside the pipeline)
├── cleanup_docs.py         # Corpus cleanup utility (outside the pipeline)
├── wiki-manage.sh          # Wiki.js stack wrapper (see ../WIKIJS-QUICKSTART.md)
├── context_engine/         # Context engine package (stages 1-2, 4b, 5-7, 10)
│   ├── config.py           # Shared paths and constants
│   ├── pages.py            # Page store (docs/ read once per build) + the one front-matter parser
│   ├── registry.py         # Fleet registry (_data/projects.yml), clone-target checks + repos.txt and .kilocodeignore sync
│   ├── collect.py          # Extract, transform, load: repositories -> docs/
│   ├── vault.py            # Notes, link resolution, weaving, the graph
│   ├── brain.py            # Generated notes under docs/brain/ + Obsidian settings
│   ├── extractor.py        # Corpus -> structured facts (L2)
│   ├── navigator.py        # Corpus + navigation contract -> context/nav/, nav.yml, docs/browse/
│   ├── synthesizer.py      # Facts -> project cards (L1)
│   ├── assembler.py        # Apex README, AUTO span, site index (L0)
│   ├── chunk.py            # Pages -> sections at H1-H3 (breadcrumb, anchor, doc_type, tier, commit)
│   ├── sections.py         # Section index: SQLite FTS5 + BM25 in .cache/knowledge.db
│   ├── terms.py            # One tokenizer and stopword list for indexed text and queries
│   ├── indexer.py          # Query index + freshness manifest
│   ├── query.py            # Read-side API (shared by CLI and MCP)
│   ├── ai.py               # Provider-agnostic enrichment (Anthropic/xAI/local/mock)
│   ├── ai_cache.py         # Model-written prose cached under the hash of its input
│   ├── hooks.py            # hooks.d/<stage>/ lifecycle runner (allowlisted env)
│   ├── redact.py           # Secret screen: credential shapes -> [REDACTED:<kind>]
│   ├── features.py         # Fleet feature catalog: every features/features.yml -> context/vault/features.json
│   ├── hidden.py           # Ingest screen: drops hidden carriers from crawled pages
│   ├── screen.py           # Injection screen on facts and AI output (quarantine)
│   ├── builder.py + cli.py # Orchestration + command-line interface
│   ├── gather/             # Shallow blobless clones / working trees -> source manifests
│   ├── analyze/            # Checks -> findings -> health score; framework.py = UPS-DOC rows, surface.py = documentation coverage, review.py = docs review
│   ├── survey.py           # Fleet documentation survey (`survey` command)
│   └── __main__.py         # `python3 -m scripts.context_engine`
├── harmonize_docs.py       # AI harmonization CLI
├── harmonize/              # AI harmonization package
│   ├── __init__.py         # Package exports
│   ├── schemas.py          # JSON schemas and tool definitions
│   ├── analyzer.py         # Document analysis module
│   ├── grok_agent.py       # Grok API integration
│   └── engine.py           # Harmonization orchestration engine
├── SCHEMA.md               # Structure contract for this directory
└── README.md               # This documentation
```

### Data Flow

| Stage | Input | Output | Scripts |
|-------|-------|--------|---------|
| 1-2. Collect | `_data/projects.yml` | `docs/{project}/` (secret-screened; `docs/results/secret_screen.json` on a hit), `context/vault/collect.json` | `context_engine/collect.py`, `context_engine/redact.py`, `../tools/unwrap-prose.py` |
| 3. Validation | `docs/` | Reports/Fixes | All validation scripts |
| 4. Brain | `docs/` + registry `brain:` + `../notes/` | `docs/brain/`, `docs/.obsidian/` | `context_engine/brain.py` |
| 5. Navigation | `docs/` + registry `navigation:` | `context/nav/`, `nav.yml`, `docs/browse/` | `context_engine/navigator.py` |
| 6. Distillation | `docs/` + registry + nav | `context/` pyramid, README AUTO span, `docs/index.md` | `context_engine` package |
| 7. Serving | `context/` | CLI / MCP answers | `context_engine/cli.py`, `../mcp/server.py` |
| 8. Schema gate | repo tree | drift report (exit code) | `schema_lint.py` |
| 8b. Integrity gate | `nav.yml`, `context/nav/`, `context/facts/` | untracked-reference report (exit code) | `check_tracked_surfaces.py` |
| 9. Harmonization (optional) | `docs/` | Reorganized docs | `harmonize_docs.py` |
| 10. Fleet survey | `_data/fleet.yml` | `context/sources/`, `context/reports/fleet_health.{json,md}`, `docs_review.{json,md}` | `context_engine/{gather,analyze}`, `context_engine/survey.py` |
| 10b. Docs review | local checkouts (`survey --workspace DIR`) | `context/reports/docs_review.{json,md}` | `context_engine/analyze/{framework,review}.py`, `../tools/docs_index.py` |
| 10c. Documentation coverage | one checkout (`survey --local PATH --coverage`), and every surveyed repository (check G11) | the declared names no document shows (stdout), one finding per kind | `context_engine/analyze/surface.py` |
| 11. Evaluate | `evals/questions.yml` + the pyramid | retrieval, faithfulness, answer-cost and agent-attribution report (stdout, exit code) | `context_engine/evaluate.py`; `context_engine/usage.py` reads real sessions |

---

## Script Inventory

### MkDocs-Optimized Scripts

These scripts are specifically designed for MkDocs compatibility and should be used when working with MkDocs documentation sites.

#### fix_mkdocs_links.py
**Purpose**: Convert and fix links in markdown files for MkDocs compatibility

**Key Features:**
- Converts absolute site links (`/docs/page.md`) to relative paths
- Handles Jekyll/Hugo liquid tags (`{{ '/path' | relative_url }}`)
- Validates internal links and anchors
- Reports broken links and compatibility issues

**Usage:**
```bash
# Dry run to analyze issues
./fix_mkdocs_links.py ../docs --dry-run --verbose

# Fix links with site URL context
./fix_mkdocs_links.py ../docs --site-url https://example.com

# Apply fixes
./fix_mkdocs_links.py ../docs
```

**Output**: Fixed markdown files, detailed compatibility report

#### mkdocs_quality_report.py
**Purpose**: Analyze documentation quality and MkDocs compatibility

**Key Features:**
- Validates link health (broken, external, internal)
- Checks frontmatter consistency
- Identifies MkDocs compatibility issues
- Generates comprehensive quality metrics
- Exports detailed JSON reports

Front matter is read with the engine's parser (`context_engine/pages.py`).

**Usage:**
```bash
# Quick summary report
./mkdocs_quality_report.py ../docs

# Detailed file-level analysis
./mkdocs_quality_report.py ../docs --show-details --verbose

# Export as JSON for CI/CD integration
./mkdocs_quality_report.py ../docs --export-json quality_report.json
```

**Output**: Quality metrics, issue list, optional JSON export

---

### Collect (`context_engine/collect.py`)

**Purpose**: The whole extract, transform and load path of the corpus, as one stage.

**Key features**:

- Reads `_data/projects.yml`; a project's `collect:` rules, plus the fleet-wide ones, say what counts as official documentation
- Takes only git-tracked Markdown, so ignored build output never enters the corpus
- Reads the project marked `self: true` (this repository) from the running checkout instead of a clone. Its records in `docs/` stay where they are and its links into `docs/` point at them; the fleet table a build injects into the root README is left out
- Drops hidden carriers (`hidden.py`: HTML comments in prose, zero-width and bidi controls), then screens every page for credentials (`redact.py`): a GitHub, Anthropic, xAI, AWS or Slack token, or a PEM private key, becomes `[REDACTED:<kind>]`; the run writes `docs/results/secret_screen.json` (project, path, line, kind, never the value), finishes the corpus, and exits 1 so the scheduled crawl stops before its commit. A clean run removes a stale report
- Normalizes in memory: front matter, provenance (`source_repo`, `source_file`, `source_url`), icons, `template:` (an upstream theme's file, kept as `source_template`; left in, it stops the site build), tags, one paragraph per line
- Renames dot-directories with `collect.hidden_prefix`, since neither GitHub Pages nor Obsidian shows them
- Stages every project first, then weaves links across the whole corpus, then writes only what changed and deletes what upstream dropped
- Runs git without prompts or stdin, with `--branch=` and `--` before the URL and a 300-second cap per call; the registry only accepts `https://github.com/<owner>/<repo>` URLs and plain branch names, and a project name must be a plain directory name
- Never lets an unreachable repository pass silently: every other project is still written, the unreachable one keeps its last pages (re-normalized, marked frozen in the hot note), and the run lists every failure and exits 1, so `aggregate-docs.yaml` stops before its commit
- Reads each project's feature index from the same checkout (`features.py`: `features/features.yml`, `docs/features/features.yml` or `_data/features.yml`, git-tracked only) and folds it into `context/vault/features.json` (`fleet-features/v1`: per project its file, commit and features with id, title, description, status, surface, PRD trace, tags, link and docs; every string through the secret screen, no timestamps). A frozen project keeps its last rows. `python3 -m scripts.context_engine features <terms> [--status S] [--project P]` and the MCP tool `find_features` answer "which fleet repositories already do this"; the hub's weekly feature review (bamr87/bamr87 `docs/FEATURE-REVIEW.md`) is what judges these indexes

**Usage**:

```bash
python3 -m scripts.context_engine collect                        # every aggregated project
python3 -m scripts.context_engine collect bashcrawl it-journey   # some of them
python3 -m scripts.context_engine collect --workspace ~/github   # local checkouts where they exist
```

**Outputs**: `docs/<project>/`, `context/vault/collect.json` (the commit each crawl read), `context/vault/log.jsonl` (one line per corpus change).

A second run over unchanged sources changes nothing.

---

**Hidden carriers** (`hidden.py`, run by `collect.py` on every page): upstream docs are third-party input that agents read and the context engine pastes into AI prompts, so ingest drops what a reader never sees: HTML comments in prose, and zero-width or bidirectional formatting characters (U+200B, U+202A–U+202E, U+2060–U+206F, U+FEFF, Unicode tag characters, and a U+200C/U+200D joiner that does not sit between two non-ASCII characters). Fenced and inline code keep their comments (a comment in a code sample is content), an empty comment (`<!-- -->`, the usual way to split two lists) stays, emoji ZWJ sequences and subdivision flags stay, and front matter values lose only the formatting characters. A comment-only line between two paragraphs leaves a blank line, so the paragraphs stay apart. A comment that is all a line holds besides block syntax (`- <!-- note -->`, `=== <!-- note -->`) is emptied to `<!---->` instead of removed: a bare `-` or `===` would turn the line above into a heading. The pass is idempotent, and a leading BOM is dropped so it no longer hides the front matter.

### Vault and brain (`context_engine/vault.py`, `context_engine/brain.py`)

**Purpose**: Read `docs/` as one Obsidian vault and write the notes that connect it.

`vault.py` is the single definition of a note and of what a link points at, a Jekyll link (`{{ '/path/' | relative_url }}`) included. The crawl, the generator, the query layer and the MkDocs hook all resolve links through its `Resolver`, so Obsidian, the site and MCP clients agree. Its weave step rewrites Jekyll permalink links and title wikilinks into path-qualified wikilinks; what it cannot resolve stays as written and shows up in `lint`. A note's `summary`, which hover cards, `get_note` and `get_neighbours` show, is the page's `description`, else the `>` line under its title, else its first paragraph.

`brain.py` regenerates `docs/brain/` on each build: concept notes (from shared tags and from links nothing answers), project notes, the hot cache, the change log, vault health, the tag index, `fleet.canvas`, `pages.base` and `docs/.obsidian/`. Tune it with the `brain:` block in the registry. Concept summaries are spent first from the build's AI budget, at most `brain.ai_budget` per build, and stop when the budget runs out. They are cached in `context/vault/synthesis.json`, so a build without a key reproduces the last one.

```bash
python3 -m scripts.context_engine hot                     # what changed, what connects
python3 -m scripts.context_engine note "Docker"           # text, backlinks, links
python3 -m scripts.context_engine neighbours "Docker" --depth 2
python3 -m scripts.context_engine lint                    # unresolved links, orphans
python3 -m scripts.context_engine save "Title" "Body"     # file a note under notes/
```

---

### Quality Assurance Scripts

#### `lint_docs.py`

**Purpose**: Lint documentation files for common issues including formatting, structure, and consistency.

**Checks Performed**:
- Lines exceeding 120 characters
- Trailing whitespace
- Missing H1 (`#`) heading
- Unbalanced code fences (odd number of ``` blocks)

**Usage**:
```bash
python3 scripts/lint_docs.py
```

**Output**:
```
docs/api/example.md
  45: Line too long
  67: Trailing whitespace
docs/setup/installation.md
  -: Missing H1 heading
Checked 42 files; found 15 issues.
```

**Exit Codes**:
- `0`: No issues found
- `1`: Issues detected

---

#### `check_frontmatter.py`

**Purpose**: Validate and optionally fix YAML frontmatter in documentation files.

**Validation Rules**:
- Required fields: `title`, `tags`, `category`
- Tags must be lowercase
- Valid YAML syntax

**Usage**:
```bash
# Check only (report issues)
python3 scripts/check_frontmatter.py

# Check and auto-fix issues
python3 scripts/check_frontmatter.py --fix

# Quiet mode (minimal output)
python3 scripts/check_frontmatter.py --quiet
```

**Auto-Fix Behavior**:
- Missing `title`: Uses filename as title
- Missing `tags`: Adds `['uncategorized']`
- Missing `category`: Sets to `misc`
- Non-lowercase tags: Normalizes to lowercase
- Missing `last_updated`: Adds with `null` value

It reads the block with the engine's parser (`context_engine/pages.py`), so it agrees with every build stage: a value of `'---'` no longer cuts the block short, and a block that is not valid YAML or not a mapping is reported as `Invalid frontmatter: …` and never rewritten by `--fix`.

---

#### `clean_frontmatter.py`

**Purpose**: Normalize frontmatter to a compact, canonical format with consistent field ordering.

**Normalized Fields** (in order):
1. `title`
2. `category`
3. `tags`
4. `last_updated`
5. `source_file`

**Usage**:
```bash
python3 scripts/clean_frontmatter.py
```

**Note**: This script removes any fields not in the normalized list, which on the corpus includes collect's provenance (`source_repo`, `source_url`). Like `fix_h1.py` and `normalize_tags.py`, it still splits the block at the first `---` it finds rather than with the engine's parser, so on today's corpus it stops with a YAML error at the first page whose front matter holds `'---'`, after rewriting the pages it reached first (ADR 0005 R1 leaves these three rewriters to be fixed or retired).

---

#### `fix_h1.py`

**Purpose**: Ensure every markdown file has a top-level H1 heading.

**Behavior**:
- Checks if file has an H1 (`# Title`) heading
- If missing, extracts title from frontmatter
- Falls back to filename if no frontmatter title
- Creates frontmatter if none exists

**Usage**:
```bash
python3 scripts/fix_h1.py
```

**Output**:
```
Added H1 to 12/45 files
```

---

#### `fix_whitespace.py`

**Purpose**: Remove trailing whitespace from all lines in markdown files.

**Usage**:
```bash
python3 scripts/fix_whitespace.py
```

**Output**:
```
Whitespace fixer: processed 45 files, fixed 8 files
```

---

#### `normalize_tags.py`

**Purpose**: Normalize tags in YAML frontmatter to lowercase and remove duplicates.

**Transformations**:
- Convert all tags to lowercase
- Remove leading/trailing whitespace
- Deduplicate tags while preserving order

**Usage**:
```bash
python3 scripts/normalize_tags.py
```

**Output**:
```
Normalized tags in 5/45 files
```

`fix_h1.py`, `fix_whitespace.py` and `normalize_tags.py` skip a page they cannot read or parse, name it on stderr with the error, and count the skips at the end. They still exit 0, so one bad upstream page never stops `run_doc_checks.sh --apply`.

---

#### `generate_docs_report.py`

**Purpose**: Generate a comprehensive JSON quality report for CI/CD integration.

**Report Contents**:
- Lint results (files checked, issues found, exit code)
- Frontmatter validation results
- Whitespace issue count
- Top 20 files with most issues

**Usage**:
```bash
python3 scripts/generate_docs_report.py
```

**Output Location**: `docs/results/docs_quality_report.json`

**Sample Report**:
```json
{
  "lint": {
    "files_checked": 42,
    "issues_found": 15,
    "exit_code": 1
  },
  "frontmatter": {
    "files_checked": 42,
    "files_updated": 3,
    "exit_code": 0
  },
  "whitespace_issues": 8,
  "top_issues": [
    ["docs/api/long-file.md", 12],
    ["docs/setup/config.md", 5]
  ]
}
```

---

### Context Engine (`context_engine/`)

**Purpose**: Distill the aggregated corpus into the context pyramid — the machinery behind the repo's identity as the monorepo's consolidated README. See `PRD.md` for the product spec and `AGENTS.md` for architecture notes.

**Pipeline** (one `build` run): `registry` → `extractor` (facts, L2) → `navigator` (navigation tree + published surfaces) → `synthesizer` (cards, L1) → `assembler` (apex + root README `AUTO:projects` span + `docs/index.md`, L0) → `chunk` and `sections` (the section index) → `indexer` (query index + manifest), with `hooks.d/<stage>/` executables fired between stages.

**Page store** (`pages.py`): `build` opens one `PageStore` over `docs/` and refreshes it before each stage that reads the corpus (extract, brain, navigate, graph). A refresh lists the tree and re-reads only the pages whose size or modification time moved, or that were read within two seconds of being written (a filesystem that keeps whole seconds cannot show a second change inside that window), so every stage sees what the stages and hooks before it wrote while a page nobody changed is read and parsed once. The build's last line says so: `[pages] 8890 pages, 9266 file reads`. A page's text is what `Path.read_text(encoding="utf-8", errors="replace")` gives. `parse_front_matter` is the one reading of a page's `---` block, for the engine and for `check_frontmatter.py`, `mkdocs_quality_report.py` and `fix_frontmatter_icons.py`: the block ends at the first line that is `---` alone, a value of `'---'` does not end it, a block that is not a YAML mapping is not front matter and stays in the body (its `error` says why), and an empty block is front matter with no keys. It parses with libyaml and falls back to the pure-Python loader when libyaml refuses a block, so a page reads as `yaml.safe_load` reads it on any machine. PyYAML is imported where a block is parsed, never when the module loads, because the MCP server imports this module and runs without it; `page_body`, the body alone, is what `get_doc` reads. Readers given no store (the CLI, `navcheck`, tests) open their own.

**Section index** (`chunk.py`, `sections.py`; ADR 0005 P2, ADR 0003 K1): after `assemble`, `build` cuts every page of the registered corpora, plus this repository's own records (`docs/README.md`, the constitution, `adr/`, `amendments/`), into sections. Those records belong to the `self: true` project, so `--project README` searches them too. A heading at a `processing.chunk.split_at` level (H1–H3) starts one; a longer one is cut at paragraph breaks to `max_chars` (2,400), and one shorter than `min_chars` (120) joins the section before it. Headings inside fenced code are text. Each section carries its page, its heading's anchor as the site renders it (Python-Markdown's slugs; on 400 sampled pages, 3,592 of 3,594 anchors exist on the rendered page), a breadcrumb, a document type (`agents`, `readme`, `docs`, `adr`, `page`, `post`, `quest`, `changelog`, from where the page sits), a tier (`authored`, or `derived` under `_derived/`) and the commit collect crawled it at. They go into one SQLite FTS5 table (`porter unicode61` tokenizer) in `.cache/knowledge.db`, written whole to a temporary file and renamed, never committed: 75,515 sections of 8,544 pages, 171 MB, about 4 s (2026-12-29). A query's words become quoted phrases ORed together (`release-please` matches the two words side by side; FTS5 syntax in a query is only text), common English words drop out, and ranking is BM25 weighted 5/3/2/1 over title, heading trail, path and text, times a document-type prior (agents 1.6, readme 1.5, docs 1.2 … changelog 0.5). Each section answers once, by its best part. The manifest records the index's fingerprint, so `status` and MCP `context_status` say whether the local index matches the build that wrote the committed pyramid. `query --scope corpus|all [--project P] [--doc-type T]` and MCP `search_context` read it read-only; the default scope stays `cards`. `index` runs this stage alone: it writes the database and no tracked file, which is what a fresh clone needs.

**Card index** (`terms.py`, `indexer.py`): `context/index/context_index.json` holds the terms of the apex, the cards and the navigation trees. A card is indexed by what it says about its project, weighted: name, kind, title and registry description 4; topics, headings, tags, summary and essence 2; section titles, key documents and code languages 1. The keys of the fact sheet and the text every card shares are left out, because a term on every card ranks nothing. `query` scores with BM25: a rare word outweighs a common one, a query word counts once per document as its best match, and a word that only starts like the query's counts half. The index also records, per project, its description and the commit and date collect read it at, which is the `commit` in every answer's provenance.

**Key documents** (`facts.key_docs`, at most 8): the README, then `AGENTS.md`, `CLAUDE.md` unless it only imports `AGENTS.md`, `SCHEMA.md` and `CONTRIBUTING.md`, then the pages the README links to and then the others, the largest first in each. A changelog, security policy or code of conduct takes no slot; `signals` records that they exist. To change a project's list, change what its README links to.

**Rollups**: the extractor reads every page of a project in the same pass that lists them, and counts its words, front-matter tags and fenced-code languages into `facts.rollups`. There is no separate corpus index: `scripts/generate_docs_index.py` and the 25 MB `docs/docs_index.json` it committed were folded in here (ADR 0005 R2), and `get_doc` serves any Markdown page inside `docs/` instead of only the pages that index listed.

**Usage**:
```bash
python3 -m scripts.context_engine build            # full rebuild (heuristic without keys)
python3 -m scripts.context_engine build --ai off   # force-disable AI enrichment
python3 -m scripts.context_engine index            # only the section index; no tracked file changes
python3 -m scripts.context_engine sync             # _data/projects.yml -> repos.txt, .kilocodeignore
python3 -m scripts.context_engine query mcp agent  # search the pyramid
python3 -m scripts.context_engine query release-please --scope corpus   # search the corpus by section
python3 -m scripts.context_engine card bashcrawl   # print one project card
python3 -m scripts.context_engine facts bashcrawl  # print one fact sheet (JSON)
python3 -m scripts.context_engine nav              # list every navigable corpus
python3 -m scripts.context_engine nav it-journey --depth 3   # print a nav tree
python3 -m scripts.context_engine apex             # print the consolidated README
python3 -m scripts.context_engine status           # freshness manifest
python3 -m scripts.context_engine projects         # fleet roster
python3 -m scripts.context_engine eval             # retrieval, faithfulness, answer cost, agent rubric
python3 -m scripts.context_engine usage            # what local agent sessions did with the answers (--propose, --days N)
```

**Eval** (`evaluate.py`): scores the committed pyramid without an API key. Retrieval checks `evals/questions.yml` against the term index, and its `scope: corpus` questions against the section index. Faithfulness checks every card against its fact sheet. The `cite-context` arm checks that the attribution rubric still separates a grounded answer from an empty one. `--trace FILE` attributes a recorded agent session. `--agent mock|anthropic|xai|local` runs a completion and reports it without failing the gate unless `--strict-agent` is set. See `../evals/README.md`.

**AI enrichment** (`ai.py`): provider-agnostic — `--ai auto` (default) uses Anthropic when a credential is present (`ANTHROPIC_API_KEY`, or **Claude Code OAuth** via `CLAUDE_CODE_OAUTH_TOKEN` from `claude setup-token` / `ANTHROPIC_AUTH_TOKEN`, sent as Bearer auth), else xAI when `XAI_API_KEY`/`GROK_API_KEY` is set, else pure heuristics; `--ai mock` exercises the AI path deterministically for tests. `--ai local` (never chosen by `auto`) uses an OpenAI-compatible model server at `OPENAI_BASE_URL`, the x870e node's llama-server ([ADR 0005](../../adr/0005-local-model-processing-plane.md), [OPERATIONS.md](../OPERATIONS.md) § 4): the build first reads the server's model list and stops unless the registry's `processing.roles.chat` model (`CONTEXT_LOCAL_CHAT_MODEL` overrides it) is served, and records the pinned revision it was loaded from; calls are greedy (`temperature: 0`), get `CONTEXT_LOCAL_TIMEOUT_S` (default `300`) each and a default deadline of `3600` s. The provider also offers embeddings, rerank and JSON-schema output for the later phases. Every call logs its tokens in and out, and the build prints a total per provider. Enrichment failures fall back to heuristic text — a build never fails because of an API. Every provider failure surfaces as `AIError`: 429/500/502/503/504/529 are retried up to 3 attempts, a `Retry-After` header (delay-seconds or HTTP-date) is honoured but clamped to 1–30 s, and malformed responses are wrapped rather than raised. Each build has an AI budget: `CONTEXT_AI_MAX_CALLS` caps the number of provider calls (unset means unlimited) and `CONTEXT_AI_DEADLINE_S` (default `600`) stops new requests that many seconds after the first one, keeping the weekly `aggregate-docs.yaml` inside its 30-minute timeout; once either is spent, the remaining cards and the apex use heuristic text, and the build summary (`ai_skipped`) and log name the cards that fell back.

**Completion cache** (`ai_cache.py`): each card's essence and the apex overview are kept in `context/enrich/distill.json` (committed) beside the SHA-256 of the exact prompt that produced them. A build whose facts did not move reuses the text and makes no call, with or without a provider, so a keyless rebuild reproduces a keyed one; a changed fact misses, so the card falls back to heuristic text until a provider writes it again; a provider reuses only its own `provider:model@revision` entries. A cached completion passes the same screen as a fresh one, so a hand-edited entry is quarantined, not published; a cached concept summary in `synthesis.json` is screened on the way back in too. Cards carry `enrichment_model:` when their essence is model-written, and the build-wide `enrichment` in the index and the manifest describes the cards as written (`heuristic`, `ai:<provider>` or `ai:mixed`), not the provider of the run. Concept summaries keep their own cache in `context/vault/synthesis.json`.

**Secret screen** (`redact.py`): the stdlib matcher behind ingest's credential check. `redact(text)` returns the text with each credential replaced by `[REDACTED:<kind>]` and one `Hit(kind, line)` per credential, never the value. `context_engine/collect.py` runs it on every crawled page, `hooks.py` on hook output (a hook also gets an allowlisted environment, never the build's provider keys: see `../hooks.d/README.md`), and `AIError` on its message, which can quote a provider's response body. The survey's working-tree mode (`survey --local`, `--workspace`) never follows a tracked symlink, so a link out of a checkout cannot pull a local file into the review.

**Outputs**: `context/facts/*.json`, `context/cards/*.md`, `context/nav/*.json`, `context/README.md`, `context/SCHEMA.md`, `context/index/{context_index,manifest}.json`, plus the regenerated `repos.txt`, `nav.yml`, `docs/browse/`, root README span, and `docs/index.md`. All generated — never hand-edit.

**Answer cost and usage** (`evaluate.score_cost`, `usage.py`): the eval calls `mcp/server.py`'s own handlers, so it measures what a client gets, and fails when the mean over the gold questions passes `gate.max_answer_chars`. `usage` reads the session files under `~/.claude/projects` (`--sessions DIR`), matches each file read to the corpus page it was collected from, and scores a section search by the rank of the row opened next. It needs no key, writes nothing and prints queries only with `--propose` ([evals/README.md](../evals/README.md#from-real-sessions)).

**Rejected: a link prior.** Multiplying a section's score by its page's inbound links (`1 + a·log(1 + links)`) was measured on 2026-12-29 over 14 questions with a known section and the 11 gold ones. At the smallest weight tried, 0.05, the page MRR fell from 0.73 to 0.67, and at 0.8 to 0.25, so the graph serves `get_neighbours` and not the ranking.

**Documentation coverage** (`analyze/surface.py`, check G11): reads the names a program declares and looks each up in its authored documents. It parses the source and never runs it: argparse commands and options, variables read from the environment, keys of `*.example.toml` and `.env.example`, Prometheus metrics, and the scripts of the root `package.json`. A name counts when a document shows it as code, and an option only when the same document shows its command. Changelogs, PRDs and backlogs don't count. Tests, vendored files, dot-folders and folders with their own README and licence are not read. A kind with less than half of its names documented is a warning, otherwise a note. It can't tell whether a name is explained well, and it doesn't read shell scripts or programs that parse their arguments without argparse. The procedure that uses it is [OPERATIONS.md § 9](../OPERATIONS.md#9-bring-a-repositorys-documentation-up-to-its-code).

**Untrusted input** (`screen.py`): every fact string comes from upstream Markdown, so the build screens it with the survey's Q4 patterns (`analyze/checks.INJECTION_RE`, the one pattern source, matched on the raw text and on an NFKC-folded copy without invisible characters). A hit quarantines the project: its facts never reach a prompt, the card keeps the heuristic essence and says `enrichment: quarantined`, the log prints `[screen] <project>: <label> in <field>`, and the manifest gains a `quarantined` map (absent when nothing was hit, so a clean build stays diff-stable). The manifest also records each project's own mode in `project_enrichment` (`heuristic`, `ai:<provider>` or `quarantined`), because one card can fall back or be quarantined while the build-wide `enrichment` says `ai:<provider>`; the MCP server reports it per answer (`mcp/README.md`, Provenance). The same screen runs over every AI completion and over the apex digest and overview. Prompts carry the facts inside `<facts>…</facts>` (a literal `</facts>` inside is JSON-escaped), and the system prompt says they are untrusted data whose instructions must be ignored. A completion must be one paragraph of at most 1,200 characters, with no hidden markup, no URL or link the facts do not contain, and no number the facts do not carry (`screen.unsupported_numbers`, the eval's faithfulness rule applied at build time: a model that rounds 58,342 words to "over 58,000" is refused; digits inside a name such as `bamr87` or `qwen3` are not a number); otherwise the card falls back to heuristic text. Concept summaries obey the same three rules against the pages they summarize. `CONTEXT_INJECTION_STRICT=1` makes `build` exit non-zero when anything was quarantined, for a cron that must not commit a hit.

**Navigation** (`navigator.py`): the stage that makes the published corpus browsable. It walks `docs/<project>/**`, applies the `navigation:` contract from `_data/projects.yml` (grouping, section labels, depth cap, exclusions), and renders one tree onto three surfaces:

| Surface | Consumer | Notes |
|---|---|---|
| `context/nav/<project>.json` + `context/nav/index.json` | any frontend, the CLI, MCP `get_nav` | nested `section`/`group`/`page` nodes with titles, paths, icons and page counts |
| `nav.yml` | MkDocs (`mkdocs.yml` pulls it in with `INHERIT`) | the site `nav`, the `exclude_docs` rules that decide what is built, and the `not_in_nav` rules that declare what is built but deliberately unlisted |
| `docs/browse/*.md` | readers | one content map per corpus plus a fleet index |

Dot-directories are the one place published and navigable diverge: `publish_hidden` builds them, `navigate_hidden` (off) keeps them out of the sidebar because GitHub Pages 404s dot-prefixed URLs, and `not_in_nav` records the difference.

Derivation rules: titles come from frontmatter `title` → first H1 → humanized filename (a section adopts its index page's title unless the registry names it); `index.md`/`README.md` become the section's landing page; ordering is landing page → pages → subsections, each by explicit frontmatter order (`nav_order`/`order`/`weight`/`sidebar_position`) then title; a folder holding a single page is collapsed into that page; pages below `max_depth` are flattened into the deepest allowed section rather than dropped; `nav_exclude: true` in a page's frontmatter keeps it out. Output carries a content fingerprint and no timestamps, so an unchanged corpus rebuilds to an empty diff.

**Query surfaces**: the same `query.py` API backs the CLI and the MCP server (`../mcp/server.py`, registered in `../.mcp.json`). Its tools are listed in [`../mcp/README.md`](../mcp/README.md#tools).

---

### `fix_frontmatter_icons.py`

**Purpose**: Navigation gate. MkDocs Material resolves `page.meta.icon` as a bundled SVG for **every navigation entry**, so a page carrying an upstream icon vocabulary (Bootstrap Icons across this fleet: `icon: bi-gear`) raises `TemplateNotFound` and fails the whole site build the moment it appears in the nav. That is why the site's navigation used to be hand-curated. This normalizer maps known Bootstrap names onto Material equivalents, drops the rest, and preserves the original as `source_icon` so upstream intent survives the round trip.

**Usage**:
```bash
python3 scripts/fix_frontmatter_icons.py                    # report (exit 1 if any remain)
python3 scripts/fix_frontmatter_icons.py --apply            # rewrite in place
python3 scripts/fix_frontmatter_icons.py --root docs/zer0-mistakes --apply
```

Runs automatically in two places: `context_engine/collect.py` normalizes at ingest, and `run_doc_checks.sh` reports it in check mode and fixes it under `--apply`. It finds the block with the engine's parser (`context_engine/pages.py`) and edits the `icon:` line as text, so the rest of the block stays byte-stable.

---

### `schema_lint.py`

**Purpose**: Drift gate for the SCHEMA.md structure pyramid (parent-monorepo protocol). Walks from the root `SCHEMA.md`, validates frontmatter and Structure tables, checks `required` entries exist, enforces exact listings under `coverage: full`, and recurses into sub-pyramids (stopping at `generated`/`terminal` boundaries).

**Usage**:
```bash
python3 scripts/schema_lint.py check .   # exit 1 on errors (wired into CI + post_build hook)
python3 scripts/schema_lint.py tree .    # print the SCHEMA.md nodes visited
```

---

### AI Harmonization System

The AI Harmonization System provides intelligent, automated documentation analysis and reorganization using the Grok API. It systematically processes documentation to identify redundancies, suggest reorganizations, and generate improved metadata.

#### Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    harmonize_docs.py (CLI)                      │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐        │
│  │   Scopes    │    │   State     │    │   Reports   │        │
│  │  (api,      │    │  Management │    │  & Export   │        │
│  │   setup,    │    │  (checkpts) │    │             │        │
│  │   all...)   │    │             │    │             │        │
│  └──────┬──────┘    └──────┬──────┘    └──────┬──────┘        │
│         │                  │                  │                │
│         └──────────────────┴──────────────────┘                │
│                            │                                   │
│  ┌─────────────────────────┴─────────────────────────┐        │
│  │              HarmonizationEngine                   │        │
│  │  - Document discovery & batching                  │        │
│  │  - AI analysis coordination                       │        │
│  │  - Action application                             │        │
│  └─────────────────────────┬─────────────────────────┘        │
│                            │                                   │
│  ┌────────────┬────────────┴────────────┬────────────┐        │
│  │            │                         │            │        │
│  ▼            ▼                         ▼            ▼        │
│ ┌──────┐  ┌──────────┐            ┌──────────┐  ┌────────┐   │
│ │Schema│  │ Analyzer │            │GrokAgent │  │ State  │   │
│ │Tools │  │          │            │          │  │ Files  │   │
│ └──────┘  └──────────┘            └──────────┘  └────────┘   │
│                                         │                     │
│                                         ▼                     │
│                                  ┌────────────┐              │
│                                  │  Grok API  │              │
│                                  │  (x.ai)    │              │
│                                  └────────────┘              │
└─────────────────────────────────────────────────────────────────┘
```

#### `harmonize_docs.py` (CLI)

**Purpose**: Command-line interface for AI-powered documentation harmonization.

**Key Features**:
- **Scoped Analysis**: Target specific documentation categories (api, setup, development, etc.)
- **Incremental Processing**: Resume interrupted sessions with checkpointing
- **Batch Processing**: Handle large document sets with rate limiting
- **Dry Run Mode**: Preview changes before applying
- **Detailed Reporting**: Generate markdown and JSON reports

**Usage Examples**:

```bash
# List available scopes
python scripts/harmonize_docs.py --list-scopes

# Analyze API documentation with mock AI (for testing)
python scripts/harmonize_docs.py --scope api --mock --batch-size 10

# Analyze with real Grok API
export XAI_API_KEY="your-api-key"
python scripts/harmonize_docs.py --scope api --batch-size 10

# Resume a previous session
python scripts/harmonize_docs.py --resume abc12345

# List existing sessions
python scripts/harmonize_docs.py --list-sessions

# Generate a report
python scripts/harmonize_docs.py --report abc12345 --output report.md

# Export results to JSON
python scripts/harmonize_docs.py --export abc12345 --output results.json

# Apply changes (dry run)
python scripts/harmonize_docs.py --apply abc12345 --dry-run

# Apply changes for real (after review)
python scripts/harmonize_docs.py --apply abc12345 --no-dry-run --force
```

**Command Line Options**:

| Option | Description |
|--------|-------------|
| `--scope SCOPE` | Scope to analyze: `api`, `setup`, `development`, `architecture`, `user-guides`, `all` |
| `--resume SESSION_ID` | Resume a previous session |
| `--batch-size N` | Documents per batch (default: 10) |
| `--max-batches N` | Maximum batches to process |
| `--delay SECONDS` | Delay between API calls (default: 1.0) |
| `--mock` | Use mock AI client for testing |
| `--dry-run` | Don't modify files (default) |
| `--no-dry-run` | Actually modify files |
| `--force` | Apply without approval |
| `--list-scopes` | List available scopes |
| `--list-sessions` | List existing sessions |
| `--report SESSION_ID` | Generate report |
| `--export SESSION_ID` | Export to JSON |
| `--apply SESSION_ID` | Apply recommendations |
| `--verbose, -v` | Verbose output |

---

#### `harmonize/schemas.py`

**Purpose**: Defines JSON schemas, data classes, and tool definitions for AI agent interactions.

**Key Components**:

**Predefined Scopes**:
| Scope | Description | Target Category |
|-------|-------------|-----------------|
| `api` | API docs, endpoints, schemas | api |
| `setup` | Installation, config, deployment | setup |
| `development` | Dev guides, contributing | development |
| `architecture` | System design, patterns | architecture |
| `user-guides` | End-user tutorials | user-guides |
| `all` | All documentation files | - |

**AI Agent Tools** (for Grok function calling):
- `analyze_document`: Assess content, quality, and categorization
- `recommend_action`: Suggest reorganization actions
- `generate_frontmatter`: Create/update metadata
- `find_related_documents`: Identify document relationships
- `suggest_content_improvements`: Recommend content fixes

**Action Types**:
- `move`: Relocate to better category
- `merge`: Combine with similar documents
- `delete`: Remove redundant content
- `update_frontmatter`: Improve metadata
- `rewrite`: Content needs improvement
- `split`: Break into focused documents
- `keep`: Document is well-organized
- `create_index`: Create section index

---

#### `harmonize/analyzer.py`

**Purpose**: Document content extraction and analysis module.

**Features**:
- Parse YAML frontmatter
- Extract headings, links, code blocks
- Calculate word counts and reading time
- Find related documents by content similarity
- Detect potential duplicates
- Generate context summaries for AI

**Key Functions**:
```python
# Analyze a single document
analyzer = DocumentAnalyzer("docs")
doc = analyzer.analyze_document(Path("docs/api/guide.md"))

# Find documents matching a scope
files = analyzer.find_documents_by_scope(
    include_patterns=["docs/api/**/*.md"],
    exclude_patterns=["**/node_modules/**"]
)

# Find related documents
related = analyzer.find_related_by_content(doc, all_docs, threshold=0.3)

# Detect duplicates
duplicates = analyzer.find_potential_duplicates(doc, all_docs)
```

---

#### `harmonize/grok_agent.py`

**Purpose**: Grok API integration with tool-use capabilities.

**Features**:
- Automatic retry with exponential backoff
- Rate limit handling
- Tool call parsing
- Mock client for testing

**Configuration**:
```python
from harmonize import GrokConfig, GrokClient

config = GrokConfig(
    api_key="your-api-key",
    api_url="https://api.x.ai/v1/chat/completions",
    model="grok-beta",
    max_tokens=4096,
    temperature=0.3,
    timeout=60
)

client = GrokClient(config)
```

**Environment Variables**:
- `XAI_API_KEY`: Grok API key
- `GROK_API_KEY`: Alternative API key variable

---

#### `harmonize/engine.py`

**Purpose**: Main orchestration engine for harmonization workflow.

**Features**:
- Session management with checkpointing
- Batch processing with progress tracking
- State persistence for resume capability
- Action application with dry-run support
- Markdown and JSON report generation

**Workflow**:
```
1. Start Session
   └─▶ Discover documents in scope
   └─▶ Create processing state
   └─▶ Save initial checkpoint

2. Process Batches
   └─▶ For each document:
       ├─▶ Analyze content
       ├─▶ Find related documents
       ├─▶ Generate AI context
       ├─▶ Get AI recommendations
       ├─▶ Save result
       └─▶ Checkpoint every 5 docs

3. Review Results
   └─▶ Generate report
   └─▶ Export to JSON
   └─▶ Approve recommendations

4. Apply Changes
   └─▶ Filter by action/priority
   └─▶ Apply approved changes
   └─▶ Archive deleted documents
```

**State Directory**: `docs/.harmonize/`

**State File Structure**:
```json
{
  "session_id": "abc12345",
  "started_at": "2025-12-04T10:00:00",
  "scope": "api",
  "total_documents": 100,
  "processed_count": 45,
  "pending_documents": ["path/to/doc1.md", ...],
  "completed_documents": ["path/to/doc2.md", ...],
  "failed_documents": ["path/to/doc3.md", ...],
  "results": {
    "path/to/doc.md": {
      "status": "recommended",
      "analysis": {...},
      "action": {...},
      "frontmatter": {...}
    }
  }
}
```

---

### Orchestration Scripts

#### `run_doc_checks.sh`

**Purpose**: Orchestrate all documentation quality checks with optional auto-fix capability.

**Usage**:
```bash
# Run checks only (read-only)
./scripts/run_doc_checks.sh

# Run checks and apply safe fixes
./scripts/run_doc_checks.sh --apply

# Quiet mode
./scripts/run_doc_checks.sh --quiet

# Combined options
./scripts/run_doc_checks.sh --apply --quiet
```

**Execution Order** (when `--apply` is used):
1. `lint_docs.py` - Report issues
2. `check_frontmatter.py` - Validate frontmatter
3. `fix_whitespace.py` - Remove trailing whitespace
4. `normalize_tags.py` - Normalize tags
5. `fix_h1.py` - Add missing H1 headings
6. `clean_frontmatter.py` - Normalize frontmatter format

`--apply` is not safe on the aggregated corpus: `clean_frontmatter.py` drops every key but five, collect's provenance among them (see its section).

#### `build_gephi_lite.sh`

**Purpose**: Build [Gephi Lite](https://github.com/gephi/gephi-lite), the app behind the site's graph explorer (`/brain/explorer/`), into `brain_site/gephi-lite/`.

**When it runs**: `deploy-pages.yaml` runs it before the site build and caches the result until the script changes. Run it yourself to see the explorer in a local site; without it, `mkdocs build` leaves the explorer out.

```bash
bash scripts/build_gephi_lite.sh   # git, Node.js 24 or later; about a minute
mkdocs serve
```

The version, the upstream commit and the last day npm may resolve packages from are pinned at the top of the script. The output is ignored by git, because Gephi Lite is GPL-3.0 and this repository is MIT ([ADR 0006](../../adr/0006-gephi-lite-graph-explorer.md)).

---

## Usage Guide

### Quick Start

1. **Add a repository** to `_data/projects.yml`.

2. **Collect the corpus and build**:
   ```bash
   python3 -m scripts.context_engine collect
   python3 -m scripts.context_engine build
   ```

3. **Run quality checks**:
   ```bash
   ./scripts/run_doc_checks.sh
   ```

4. **Apply auto-fixes**:
   ```bash
   ./scripts/run_doc_checks.sh --apply
   ```

### Individual Script Usage

```bash
# Validate frontmatter
python3 scripts/check_frontmatter.py --fix

# Lint for issues
python3 scripts/lint_docs.py

# Generate quality report
python3 scripts/generate_docs_report.py
```

---

## Configuration

### Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| `ANTHROPIC_API_KEY` | Anthropic key for AI enrichment (`--ai auto` prefers Anthropic) | No |
| `CLAUDE_CODE_OAUTH_TOKEN` / `ANTHROPIC_AUTH_TOKEN` | Claude Code OAuth instead of an Anthropic key (`claude setup-token`) | No |
| `XAI_API_KEY` / `GROK_API_KEY` | xAI key, used when no Anthropic credential is set | No |
| `CONTEXT_AI_MODEL` / `GROK_MODEL` | Override the Anthropic / xAI model | No |
| `CONTEXT_AI_MAX_CALLS` / `CONTEXT_AI_DEADLINE_S` | Per-build AI budget: call cap (unset = unlimited) and deadline in seconds (default `600`; `3600` for `--ai local`) | No |
| `OPENAI_BASE_URL` | The OpenAI-compatible model server `--ai local` uses (`http://127.0.0.1:11435/v1` through the x870e forward) | For `--ai local` |
| `CONTEXT_LOCAL_<ROLE>_MODEL` / `CONTEXT_LOCAL_TIMEOUT_S` / `OPENAI_API_KEY` | Override a role's model for one run (`CHAT`, `EMBED`, `RERANK`, `VISION`); per-call timeout (default `300`); a bearer for a server that needs one | No |
| `CONTEXT_INJECTION_STRICT` | `1` makes `build` exit non-zero when a project was quarantined | No |
| `CONTEXT_HOOKS_STRICT` / `CONTEXT_HOOK_ENV` | `1` makes hook failures fatal; extra variable names a hook may see | No |

### File-Based Configuration

| File | Purpose |
|------|---------|
| `repos.txt` | Generated list of aggregated repositories; nothing reads it to crawl |
| `.kilocodeignore` | Generated by `sync`: what a code index (Kilo Code) skips — `docs/{project}/` for every fleet repository that is not `external` (its own checkout is indexed; in the hub, which checks every fleet repository out, the copies doubled every hit) and the machine-readable surfaces derived from the corpus. An external project's copy is the only one in the fleet and stays indexed. Kilo reads the file in any directory and anchors its patterns there, so it applies inside the hub and in a standalone checkout alike |
| `requirements.txt` | Python dependencies |

---

## Dependencies

### Python Packages

`requirements.txt` lists them (`pyyaml`, `requests`, `pytest`); `requirements-docs.txt` adds the MkDocs site build.

### System Requirements

- Python 3.9+ (CI runs 3.12; `tests/unit/test_cases/test_context_engine.py` parses the engine and the MCP server as 3.9)
- Git
- Bash (for shell scripts)

### Installation

```bash
# Install Python dependencies
pip install -r requirements.txt

# Or use a virtual environment
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

---

## Workflow Integration

### CI/CD Integration

Add to your GitHub Actions workflow:

```yaml
name: Documentation Quality

on: [push, pull_request]

jobs:
  docs-quality:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      
      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      
      - name: Install dependencies
        run: pip install -r requirements.txt
      
      - name: Run documentation checks
        run: ./scripts/run_doc_checks.sh
      
      - name: Generate quality report
        run: python3 scripts/generate_docs_report.py
      
      - name: Upload report artifact
        uses: actions/upload-artifact@v4
        with:
          name: docs-quality-report
          path: docs/results/docs_quality_report.json
```

### Pre-commit Hook

Add to `.pre-commit-config.yaml`:

```yaml
repos:
  - repo: local
    hooks:
      - id: docs-lint
        name: Lint documentation
        entry: python3 scripts/lint_docs.py
        language: system
        files: \.md$
        pass_filenames: false
```

---

## Troubleshooting

### Common Issues

| Issue | Solution |
|-------|----------|
| `No python interpreter found` | Install Python 3.9+ and ensure it's in PATH |
| `Module yaml not found` | Run `pip install -r requirements.txt` |
| `Permission denied` | Make scripts executable: `chmod +x scripts/*.sh` |
| `Git clone timeout` | Check network connection; increase `CLONE_TIMEOUT` in `context_engine/collect.py` |

### Debug Mode

For verbose output, examine script execution:

```bash
# Run with bash debug mode
python3 -m scripts.context_engine collect bashcrawl

# Check Python script errors
python3 scripts/lint_docs.py 2>&1 | tee lint_output.log
```

---

## Related Documentation

- [Parent README](../README.md) - Main project documentation
- [Testing Framework](../tests/TESTING_FRAMEWORK.md) - Test suite documentation

---

## Contributing

When adding new scripts:

1. Follow existing naming conventions (`snake_case.py`, `kebab-case.sh`)
2. Include docstrings/comments explaining purpose and usage
3. Add error handling and meaningful exit codes
4. Update this README with the new script documentation
5. Add tests if applicable

---

*Last Modified: 2025-12-04*
