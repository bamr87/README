---
coverage: full
schema: '0.1'
source_file: scripts/SCHEMA.md
source_repo: bamr87/README
source_url: https://github.com/bamr87/README/blob/main/scripts/SCHEMA.md
title: SCHEMA — scripts
---

# SCHEMA — scripts

> Pipeline stages, the context engine, and the gates. Scripts are stages,
> not a flat utility bag — see the stage table in `README.md`.

## Structure

| entry | kind | purpose | rules |
|---|---|---|---|
| `README.md` | file | Stage-by-stage script documentation | required |
| `SCHEMA.md` | file | This file | required |
| `analyze_doc_structure.py` | file | Corpus structure analysis utility | |
| `build_gephi_lite.sh` | file | Publish stage: builds Gephi Lite, the app behind `/brain/explorer/`, from a pinned upstream commit into the git-ignored `brain_site/gephi-lite/` | |
| `check_frontmatter.py` | file | Frontmatter validator (+ --fix) | required |
| `check_tracked_surfaces.py` | file | Integrity gate: every path a generated surface names is a git-tracked file, and no corpus path is gitignored | required |
| `clean_frontmatter.py` | file | Frontmatter normalizer | |
| `cleanup_docs.py` | file | Corpus cleanup utility | |
| `context_engine/` | dir | Stages 1-2 and 5-7: the context engine package (collect, then extract→brain→navigate→synthesize→assemble→chunk→index→graph; `index` runs the chunk stage alone), plus the fleet survey (gather→analyze→report) and the eval gate (`evaluate.py`) with its reader of real sessions (`usage.py`) | required terminal |
| `fix_frontmatter_icons.py` | file | Navigation gate: maps upstream `icon:` frontmatter onto bundled Material icons | required |
| `fix_h1.py` | file | H1 heading fixer | |
| `fix_mkdocs_links.py` | file | MkDocs link converter/validator | |
| `fix_whitespace.py` | file | Trailing-whitespace fixer | |
| `generate_docs_report.py` | file | Quality report generator (docs/results/) | required |
| `harmonize/` | dir | AI harmonization package (Grok-based corpus reorganization) | terminal |
| `harmonize_docs.py` | file | AI harmonization CLI (session-based) | |
| `lint_docs.py` | file | Markdown linter | required |
| `mkdocs_quality_report.py` | file | MkDocs compatibility/quality analyzer | |
| `normalize_tags.py` | file | Tag normalizer | |
| `run_doc_checks.sh` | file | Stage 3 orchestrator: lint + fixers (+ --apply) | required |
| `schema_lint.py` | file | SCHEMA.md pyramid drift gate (`check .`) | required |
| `wiki-manage.sh` | file | Wiki.js stack management wrapper | |

## Placement

- New pipeline stage or gate → a script here + a row in this table + a
  section in `README.md` (README-First house rule).
- New engine module → `context_engine/` (documented in that package's
  docstrings; the package is a `terminal` boundary here).

## Forbidden

- No generated artifacts in `scripts/` — outputs belong in `docs/`,
  `context/`, or `tests/results/`.
