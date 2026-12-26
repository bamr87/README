---
source_file: docs/adr/README.md
source_repo: bamr87/godotgo
source_url: https://github.com/bamr87/godotgo/blob/main/docs/adr/README.md
title: Architecture Decision Records
---
# Architecture Decision Records

> The index and format of godotgo's architecture decisions — the choices that are hard to reverse, recorded in the PR that makes them.

This directory records decisions for godotgo that are hard to reverse: the stack, data model, security model, public interfaces, and any relaxation of a gate. Add an ADR in the same PR as the change it justifies.

## Format

- File name: `NNNN-short-kebab-title.md`, where `NNNN` is a four-digit sequence (`0001`, `0002`, …). Never renumber; a skipped number stays skipped.
- Start from [`0000-template.md`](0000-template.md).
- Required sections: **Status**, **Context**, **Decision**, **Consequences**, **Alternatives considered**, **Supersedes / Superseded by**.
- Status values: `proposed`, `accepted`, `superseded`, `deprecated`. A superseded ADR is never deleted; it links forward to the ADR that replaced it.

## Index

| ID | Title | Status |
| --- | --- | --- |
| 0001 | [Record architecture decisions](0001-record-architecture-decisions.md) | accepted |
| 0002 | [Shellkeep ships an original dungeon and an engine-neutral core](0002-shellkeep-original-content.md) | proposed |
| 0003 | [A pinned retro studio toolkit installed into the workspace](0003-retro-studio-toolkit.md) | proposed |
