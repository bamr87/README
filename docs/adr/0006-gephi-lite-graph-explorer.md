# ADR 0006 — A Gephi Lite explorer beside the site's graph view, as a prototype

- **Status**: proposed
- **Date**: 2026-12-28
- **Deciders**: the maintainer, by merging; proposed by a Claude Code session
- **Related**: [ADR 0004](0004-webgl-graph-explorer-and-atlas.md) (the sigma graph view this stands beside), feature README-023, `brain_site/explorer.py`, `scripts/build_gephi_lite.sh`

## Context

The maintainer asked for the graph view to be rewritten on an open-source tool with a full set of features. The view is about 300 lines of our own interface over sigma, and every feature a reader asks for next (communities, centrality, filters by tag, a table) is more interface to write and keep.

Most candidates are libraries, so they replace the renderer and leave the interface to us. [Gephi Lite](https://github.com/gephi/gephi-lite) is a finished application, built on the same sigma and graphology. Tried on 2026-12-26 with the published graph (8,845 notes, 17,346 linked pairs), its public copy opened the file with our layout and colours, ran community detection, and offered repository, kind and word count as filters.

ADR 0004 took ideas from Gephi Lite but no code, because it is GPL-3.0 and this repository is MIT. That still holds. Gephi Lite also publishes no prebuilt files with its releases.

Reading its source turned up a risk. It evaluates functions stored in its own JSON format while parsing a file, and it opens any file named in its address. An unguarded copy on this site would let a crafted link run a stranger's script on the site's domain.

## Decision

The site gains `/brain/explorer/`, which opens the vault's graph in a self-hosted Gephi Lite 1.1.2. It is a prototype beside `/brain/graph/`. The graph view, the local graphs and the workspace do not change.

- **Built when the site deploys, never committed.** `scripts/build_gephi_lite.sh` compiles the app from a pinned upstream commit into `brain_site/gephi-lite/`, which git ignores. The page names the licence and links to the source it was built from. In `deploy-pages.yaml` this is a job of its own with read access only, so upstream's install scripts never run beside the Pages permissions.
- **Optional.** The hook publishes the explorer only when that directory is there. If the job fails, the run is marked failed and the site deploys without the explorer.
- **GEXF from the same payload.** `brain_site/explorer.py` writes the graph the browser already gets as GEXF, with the same colours and layout. It keeps each link's direction and labels what the link joins: one repository, two repositories, or a note the engine generated. Desktop Gephi opens the same file.
- **Guarded.** The published `index.html` carries a content policy that stops requests to any other host, and a script that makes the app open the fleet's graph whatever its address says. The build fails if a new version of that page leaves no place for them.

## Consequences

**Positive**

- Readers get communities, PageRank, betweenness, more layouts, filters by tag and type of link, a table of every note, and a panel that links a selected note to its page, with about 160 lines of ours to keep.
- The type of a link shows something the graph view hides: of the vault's 20,337 links on 2026-12-28, 4,107 touch a generated note and only 65 go straight from one repository to another.
- Nothing is replaced yet, so removing the prototype is deleting one module, one script and one job.

**Negative**

- Gephi Lite is an editor and has no read-only mode. A reader sees controls for changing the graph; the changes stay in their browser.
- It has no shortest-path finder, no repository names on the canvas and no deep link to a note, all of which the graph view has.
- The app is about 1.3 MB compressed, and is loaded only by its own page.
- The guard also turns off the app's GitHub sign-in and its map background, which do not apply here.
- The site deploy now depends on npm for one job. The commit, the lockfile and a cut-off date fix what it installs, and the cache avoids rebuilding.

## Alternatives considered

- **AntV G6, Cytoscape.js or cosmos.gl** — capable MIT libraries, but the interface would still be ours to write. G6 is the one to return to if a read-only view that matches the site matters more than analysis.
- **Embedding Atlas** — a map of similar notes, not of links; it needs embeddings, which ADR 0005 plans.
- **Cosmograph** — the interface over cosmos.gl is CC-BY-NC, so it is not open source.
- **Embed the public copy at lite.gephi.org** — nothing to build, but it would depend on another site, and that site could change under us.
- **Commit the built app** — it would put GPL code and 10 MB of build output into an MIT repository.

## Supersedes / Superseded by

- Supersedes: none. If the prototype is adopted, a later ADR replaces the graph view decided in ADR 0004.
- Superseded by: none
