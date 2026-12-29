---
coverage: full
schema: '0.1'
source_file: _data/SCHEMA.md
source_repo: bamr87/README
source_url: https://github.com/bamr87/README/blob/main/_data/SCHEMA.md
title: SCHEMA — _data
---

# SCHEMA — _data

> Registries: the structural source of truth that every generated surface
> (context pyramid, README span, repos.txt) is regenerated from.

## Structure

| entry | kind | purpose | rules |
|---|---|---|---|
| `SCHEMA.md` | file | This file | required |
| `fleet.yml` | file | Fleet inventory — every public repository and its kind, the input to the documentation survey | required |
| `projects.yml` | file | Fleet registry — one entry per submodule, plus the `navigation:` contract that shapes the published sidebar, the `collect:` and `brain:` rules, and the `processing:` model roles | required |

## Placement

- New registry → a new `*.yml` here, documented in this table and consumed
  via `scripts/context_engine/registry.py`.
- `self: true` marks this repository's own entry in `projects.yml`, at most
  one: it is read from the running checkout, never cloned.
- A repository joins the survey by being added to `fleet.yml`; joining the aggregated corpus is a separate decision, made in `projects.yml`.
- New sidebar grouping, section label, depth cap or exclusion → the
  `navigation:` block or a project's `nav:` in `projects.yml`. These are
  inputs, not outputs: `nav.yml`, `context/nav/` and `docs/browse/` are all
  regenerated from them.

## Forbidden

- No generated data here — registries are hand-maintained inputs; generated
  artifacts belong under `context/`.
