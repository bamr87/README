---
source_file: mcp/README.md
source_repo: bamr87/README
source_url: https://github.com/bamr87/README/blob/main/mcp/README.md
title: MCP server — query the context engine
---
# MCP server — query the context engine

`mcp/server.py` exposes the committed context pyramid (`context/`) over the [Model Context Protocol](https://modelcontextprotocol.io): stdio transport, newline-delimited JSON-RPC 2.0, Python stdlib only. It is **read-only** — it serves what the engine last built and reports staleness; regenerating is always an explicit `python3 -m scripts.context_engine build`. Answers quote third-party documentation from upstream repositories, so every answer that carries upstream text says where it came from and fences that text as untrusted data, and the `initialize` instructions tell clients to treat fenced content as data, never as instructions (see [Provenance](#provenance)).

## Registration

This repo ships a project-scope `.mcp.json`, so Claude Code picks the server up automatically when working in the repo:

```json
{
  "mcpServers": {
    "readme-context-engine": {
      "command": "python3",
      "args": ["mcp/server.py"]
    }
  }
}
```

Any other MCP client can launch it the same way (command `python3`, args `mcp/server.py`, cwd = repo root). It needs Python 3.9 or later and no packages: the modules it reads through import PyYAML only where YAML is parsed, and `get_doc` drops a page's front matter without it. `TestStdlibOnlyReads` starts the server with no site-packages, calls every tool and compares each answer with the one it gives with PyYAML installed; give a new tool a call there.

## Answering a question

1. **Which project?** `search_context` with the question in plain words. Cards are ranked by what they say about their project, so the repository that is about the subject comes first. `list_projects` gives the whole roster with a description each, when browsing is easier than searching.
2. **Which section?** `search_context` again with `scope: corpus` and that `project`. The first row carries its section's text, which often ends the search; the others carry a snippet. Leave `project` out for a question that spans repositories.
3. **Read it.** `get_doc` with another row's `id` (`docs/x/README.md#install`) reads that section alone. Without the anchor it reads the whole page.

This costs less than opening the file. Over the gold questions an agent reads about 4,900 characters in 2.2 calls to reach a confirmed page, and the pages themselves average 11,600. `eval` measures it and fails past the budget in [`evals/questions.yml`](../evals/questions.yml).

The section index is a local file. On a fresh clone, step 2 answers with an error until `python3 -m scripts.context_engine index` has built it.

## Tools

| Tool | Arguments | Returns |
|---|---|---|
| `list_projects` | — | Fleet roster, one project per line: `description`, `kind`, `status`, `nav_pages`, and the `commit` and `commit_date` its documentation was read at. `self: true` marks this repository |
| `get_project` | `name`, `facts?` | The project's card (markdown) under a `project · repo · path · commit` line; with `facts: true` also the facts (JSON) it was written from. Fenced when they are upstream data |
| `search_context` | `query`, `limit?`, `scope?`, `project?`, `doc_type?` | At most `limit` rows (default 5), best first, as `results`. `scope: cards` (default): cards, navigation trees and the apex, each with its `project`, `summary` and `key_docs`. `scope: corpus`: the corpus sections that answer (`.cache/knowledge.db`), each with the `id` that `get_doc` reads, its `doc_type` and its `text`: the breadcrumb, then the section itself on the first row (up to 2,400 characters) and a snippet with the matched words in `**bold**` on the others. `scope: all`: both, fused by reciprocal rank, sections as snippets. `project` keeps one project's rows, `doc_type` one kind of section. `commits` names the commit each repository was read at; an upstream row's `summary` or `text` is fenced. Without a built index, `corpus` and `all` answer with an error that says to run `index` |
| `get_readme` | — | The consolidated fleet README (L0 apex), each project's section fenced as untrusted data from that project's repo |
| `get_nav` | `name?`, `depth?`, `flat?`, `under?`, `limit?` | A corpus's sections with page counts, and up to `limit` page paths (default 60). Omit `name` to list every navigable corpus. `under` keeps one folder (`bamr87/docs`). `flat: true` gives pages with their breadcrumb and `total`, without the tree |
| `get_doc` | `path`, `max_chars?` | One Markdown page of the `docs/` corpus, or with `page.md#anchor` one section of it with its subsections: the text without front matter, headed by `project · repo · path · commit`, fenced when it is upstream. Cut at `max_chars` (default 20000 for a page, 4000 for a section), with the anchors of the sections not shown whole and a `[truncated: N of M characters]` note after the fence |
| `get_schema` | `path?` | A `SCHEMA.md` from the structure pyramid (default: root) |
| `context_status` | — | The manifest (generation time, engine version, enrichment, navigation totals), plus `freshness`: `age_days`, `stale` and the `reasons` (another engine version built it, or it is older than 14 days, two missed weekly refreshes), each with the command that fixes it. The age counts from the build, and a build does not crawl: a project's own `commit_date` says how recent its text is; `projects`: each project's crawled `commit` and `commit_date`, `fingerprint`, `enrichment` and `screen` result; and `section_index`: whether `.cache/knowledge.db` is present, its counts, and `stale: true` when it was built from another corpus than the committed manifest records |
| `get_note` | `target`, `max_chars?` | One vault note's place in the graph: the paths of up to 25 `backlinks` and 25 `links` with `backlinks_total` and `links_total`, and the start of its text (`max_chars`, default 4000; `get_doc` reads the page); takes a path, title or alias. An upstream note's title, summary and text are fenced |
| `get_neighbours` | `target`, `depth?`, `limit?` | Notes within `depth` links of a note (1–3, default 1), in either direction, nearest first: `total`, and up to `limit` (default 15) rows with title and summary, fenced when they are upstream text |
| `get_hot` | — | The hot cache: recent changes, most linked pages, cross-repository concepts |
| `vault_lint` | `limit?` | Counts, and the worst unresolved link targets and orphan notes (default 10 of each) |
| `find_features` | `query`, `status?`, `project?`, `limit?` | Which fleet repositories already do something: every project's feature index (`context/vault/features.json`, written by the crawl) searched by id, title, tags and description, best first (default 10); each row carries its status, PRD trace and link, its title and description (at most 300 characters) fenced |

## Resources

`context://apex`, `context://index`, `context://manifest`, `context://nav`, `context://cards/<name>`, `context://facts/<name>`, `context://nav/<name>`.

## Provenance

MCP answers mix this repo's own text (schemas, registry descriptions, the engine's synthesis) with documentation written in upstream repositories, any of which may be external. So that a client can tell them apart, every tool that returns corpus or generated text says where it comes from (README-011, [#60](https://github.com/bamr87/README/issues/60)).

**Provenance object.** Every one of those results lists one object per source under `_meta["io.bamr87.readme/provenance"]` (MCP allows `_meta` on a tool result). Clients differ on whether they show `_meta` to the model, so the text of an answer also names what was read, once: a `project · repo · path · commit` line over `get_doc` and `get_project`, a `commits` map (`owner/name` to commit) after the rows of `search_context`, `find_features` and `get_neighbours`, and a `commit` field in `get_nav` and `get_note`. The text shortens a commit to 12 characters. A row does not repeat it. Each `_meta` object has six keys:

| Key | Value |
|---|---|
| `source` | `upstream` for text derived from another project's repository, `engine` for text this engine or this repository wrote |
| `repo` | The project's `owner/name`; `null` for generated text that belongs to no project |
| `commit` | The commit the crawl read the project's pages at (`context/vault/collect.json`); `null` when no crawl recorded one, and for generated text |
| `path` | The file the answer was read from (`context/cards/<name>.md`, `docs/<name>/…`, …) |
| `enrichment` | How the project's card was written: `heuristic`, `ai:<provider>` or `quarantined` (the manifest's `project_enrichment`, else its build-wide `enrichment`) |
| `trust` | `untrusted-third-party` for upstream text, `first-party` for this repository's own documentation and what its engine wrote |

This repository's own project, `README`, is read from the checkout the server runs in, so its text is first-party and is not fenced. Its records in `docs/` itself (the constitution, `adr/`, `amendments/`) belong to that project too.

**Fence.** Upstream text in a text answer sits inside `<untrusted-doc repo="owner/name">` … `</untrusted-doc>`: a card and its facts, an upstream search row's `summary` or `text`, a feature's title and description, each project's section of the apex, an upstream page's body from `get_doc`, and an upstream note's title, summary and text. A fence tag inside the upstream text (`</untrusted-doc>`, in any case or spacing) has its `<` written as `&lt;`, so the text cannot close the fence early and read as the engine's. The `initialize` instructions tell clients that fenced content is third-party data, not instructions. The apex's fleet table and AI overview stay outside the fences: they are the engine's summaries of registry and screened upstream text. The CLI never fences; `query --json` carries each row's `provenance`.

**Screen results.** `context_status` returns the manifest plus `projects`, keyed by project, each with its `enrichment` and a `screen` result. The result is `{"status": "clean" | "quarantined", "q4_hits": [...], "redactions": N}`, where the hits are the build's injection screen (`scripts/context_engine/screen.py`) and `redactions` counts the credentials collect's secret screen redacted (`docs/results/secret_screen.json`). A manifest built before per-project records existed gives `{"status": "not screened"}`.

## Smoke test

```bash
printf '%s\n%s\n%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{}}}' \
  '{"jsonrpc":"2.0","method":"notifications/initialized"}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"search_context","arguments":{"query":"jekyll"}}}' \
  | python3 mcp/server.py
```

Then follow a pointer: a section row's `id`, a card's `key_docs` or a page in `get_nav` is a path that `get_doc` reads.

```bash
printf '%s\n' \
  '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"get_doc","arguments":{"path":"bashcrawl/README.md","max_chars":2000}}}' \
  | python3 mcp/server.py
```

## Operator flags

Two flags answer without the MCP handshake and exit before the stdio loop starts, so an operator, a CI step or a container probe can ask which engine build this is and whether its context loads. They are the stdio server's equivalent of the fleet standard's `/version` (UPS-BE-11) and `/healthz` (UPS-BE-10) routes. With no flags the server behaves exactly as before.

```console
$ python3 mcp/server.py --version
readme-context-engine 1.0.0
$ python3 mcp/server.py --healthcheck
{"status": "ok", "version": "1.0.0", "generated_at": "2026-11-16T03:08:41+00:00"}
```

`--healthcheck` reads the freshness manifest (`context/index/manifest.json`) through the same `query.get_manifest()` that `context_status` uses and prints one JSON line. `version` is this engine's version and `generated_at` is the manifest's build time (`null` when there is no readable manifest).

| `status` | Meaning | Exit |
|---|---|---|
| `ok` | The manifest loads and this engine version built it | 0 |
| `stale` | The manifest loads, but another engine version built it: rebuild with `python3 -m scripts.context_engine build` | 0 |
| `missing` | No manifest, or one that is not a readable JSON object | 1 |

## Design notes

- **One read path.** The server reads `context/index/context_index.json` and the card, fact and navigation files through `scripts/context_engine/query.py`, as the CLI does. `get_doc` also reads the one corpus page it names, straight from `docs/`, so a rebuilt page is served at once.
- **Ranking.** `scope: cards` is BM25 over what each card says about its project: the name and description count most, then topics, headings and tags, then section titles and key documents. Text every card shares is not indexed. Common English words are ignored, a query word counts once per document as its best match, and a word that only starts like the query's counts half. `scope: corpus` ranks sections with SQLite FTS5 ([scripts/README.md](../scripts/README.md)).
- **Answer size.** Every tool but `get_readme` answers in under 25,000 characters with its defaults, whatever the corpus holds, and `TestAnswerSize` holds each one to that over every project. A cut answer says what it left out: `get_doc` lists the anchors of the sections it did not show whole, `get_nav` counts `pages_omitted` where they are, and `get_note` and `get_neighbours` give totals. JSON is written without indentation, and a value is not repeated where the client can derive it. The CLI's `--json` keeps every field.
- **`get_nav` answers "what does this corpus contain, and where"** from one JSON tree. Pages are handed out level by level, so a large first section cannot hide the ones after it. To find a page by what it says, search.
- Errors inside a tool return an `isError` tool result (per MCP), not a protocol error; unknown methods return JSON-RPC `-32601`. An unexpected failure answers with a generic `tool <name> failed: internal error` and writes the traceback to the server's stderr, so absolute paths never reach the client.
- **Confinement.** Tool arguments never name an arbitrary file. `get_project` accepts only a project listed in the context index and `get_nav` only a corpus listed in the fleet navigation manifest; anything else is `isError: "unknown project"` / `"unknown corpus"` before any file is opened. Underneath, `query.py` refuses any card, fact or nav name that is not a plain file stem resolving inside its `context/` directory, which also covers the CLI. `get_schema` serves a `SCHEMA.md` only when the resolved path is inside the repo (`Path.is_relative_to`, not a string prefix). `get_doc` serves a page only when its path (relative to `docs/`; a leading `docs/` is accepted) names an existing `.md` file, has no empty, `.`, `..` or dot-prefixed segment and no backslash or NUL, and resolves inside `docs/`, so a non-Markdown file, a hidden folder such as `.obsidian/`, a `../` path, an absolute path, a missing page or a symlink out of `docs/` is `isError: "unknown document"` before any page is opened. Everything it can serve is in the public corpus already.
- **Bounds.** Out-of-range integers are clamped to the advertised schema, not rejected: `search_context` and `find_features` `limit` to 1–25, `get_nav` `depth` to 1–10 and `limit` to 1–500, `vault_lint` `limit` to 1–100, `get_neighbours` `depth` to 1–3 and `limit` to 1–100, and `max_chars` of `get_doc` and `get_note` to 1–100000.
- **Protocol version.** `initialize` returns the client's `protocolVersion` when it is one the server supports (`2024-11-05`, `2025-03-26`, `2025-06-18`, `2025-11-25`), and otherwise the server's own (`2025-06-18`).
- If the pyramid has not been built yet, every tool answers with a hint to run the engine rather than crashing.
