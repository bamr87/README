<!-- kit: sdlc v0.1.0 · ADR index (UPS-WORK-04, decision D2: law-ai format) -->
# Architecture Decision Records

> Decisions for README that are hard to reverse — the stack, data model, security model, public interfaces, and any relaxation of a gate — one file each.

Add an ADR in the same PR as the change it justifies.

## Format

- File name: `NNNN-short-kebab-title.md`, where `NNNN` is a four-digit sequence (`0001`, `0002`, …). Never renumber; a skipped number stays skipped.
- Start from [`0000-template.md`](0000-template.md).
- Required sections: **Status**, **Context**, **Decision**, **Consequences**, **Alternatives considered**, **Supersedes / Superseded by**.
- Status values: `proposed`, `accepted`, `superseded`, `deprecated`. A superseded ADR is never deleted; it links forward to the ADR that replaced it.

## Index

| ID | Title | Status |
| --- | --- | --- |
| 0001 | [Record architecture decisions](0001-record-architecture-decisions.md) | accepted |
| 0002 | [Treat docs/ as an Obsidian vault with one link resolver](0002-docs-as-an-obsidian-vault.md) | accepted |
| 0003 | [README is the fleet's knowledge plane, and the hub console reads it](0003-readme-as-the-fleet-knowledge-plane.md) | proposed |
| 0004 | [The site's graph is a WebGL explorer, and the Atlas draws the navigation](0004-webgl-graph-explorer-and-atlas.md) | proposed |
| 0005 | [A local-model processing plane on the x870e node](0005-local-model-processing-plane.md) | proposed |
| 0006 | [A Gephi Lite explorer beside the site's graph view, as a prototype](0006-gephi-lite-graph-explorer.md) | proposed |
