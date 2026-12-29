---
description: Where every part of README runs, what it talks to, which ports, stores,
  models and secrets it uses, and how it degrades when a part is missing.
source_file: INFRA.md
source_repo: bamr87/README
source_url: https://github.com/bamr87/README/blob/main/INFRA.md
title: INFRA — where README runs
---

# INFRA — where README runs

> Where every part of README runs, what it talks to, which ports, stores, models and secrets it uses, and how it degrades when a part is missing.

This is the reference. The procedures are in [OPERATIONS.md](OPERATIONS.md), and the decision behind the processing plane is [ADR 0005](../adr/0005-local-model-processing-plane.md). Rows marked **planned** describe ADR 0005 phases that have not shipped; everything else is true of `main` today. Hub paths (`_data/…`, `infra/…`, `docs/…` without `README/`) are in [bamr87/bamr87](https://github.com/bamr87/bamr87).

## 1. Planes

README is four planes on four kinds of machine. Each plane can be absent without breaking the others: the control plane builds every committed surface with no model and no network beyond GitHub.

```mermaid
flowchart LR
  subgraph GH["GitHub (control)"]
    A["aggregate-docs.yaml<br/>collect → build → gates"]
    D["deploy-pages.yaml<br/>mkdocs build"]
    R[("bamr87/README<br/>docs/ · context/")]
  end
  subgraph XE["x870e node (processing, planned)"]
    P["engine process<br/>enrich · embed · distill"]
    L["llama-server :11435<br/>chat · embed · rerank · vision"]
    Q[("Qdrant :6333<br/>readme-sections")]
    H["MCP over HTTP<br/>loopback + bearer"]
  end
  subgraph EDGE["Mac (edge)"]
    C["docker compose<br/>engine · mcp · site"]
    S["stdio MCP clients"]
  end
  PAGES["GitHub Pages<br/>bamr87.github.io/README"]
  FLEET["fleet repositories"]
  FLEET --> A --> R --> D --> PAGES
  R -. checkout .-> P
  P --> L
  P --> Q
  P -. pull request with caches .-> R
  H --> Q
  C -. ssh forward .-> L
  R -. checkout .-> C --> S
```

| Plane | Machine | Runs | State it owns |
| --- | --- | --- | --- |
| Control | GitHub Actions, hosted runners | Collect, normalize, derive, chunk, the lexical index, distill from caches, the gates, the site build | The repository: `docs/`, `context/`, `nav.yml` |
| Processing (**planned**, ADR 0005 P1–P5) | x870e, from `~/bamr87/projects/README` | Enrich, embed, model-written distillation, through `engine process` | Its caches, delivered by pull request; the Qdrant collection |
| Serving | GitHub Pages; any checkout; x870e | The static site; stdio MCP; HTTP MCP on loopback (**planned**, P6) | None of its own |
| Edge | The maintainer's Mac | Development and the containers in [`docker-compose.yml`](docker-compose.yml) | A working tree and `.cache/` |

The Mac has no standing containers. The stores and heavy work run on x870e, so a container started on the Mac is a one-shot command or a session's site, and is stopped when the session ends.

## 2. Components

| Component | Code | Runs on | Talks to | Transport | State |
| --- | --- | --- | --- | --- | --- |
| Engine CLI | `scripts/context_engine/` (`python3 -m scripts.context_engine`) | any | GitHub (clone), AI providers when keyed | HTTPS | writes `docs/`, `context/`, `.cache/` |
| Survey | `survey.py`, `gather/`, `analyze/` | any | GitHub (blobless clones) | HTTPS | `context/sources/`, `context/reports/`, `.cache/fleet/` |
| MCP server | `mcp/server.py` | any checkout | the committed `context/` | stdio, JSON-RPC 2.0 | read-only |
| MCP over HTTP (**planned**, P6) | `mcp/` | x870e | the same dispatcher | streamable HTTP on `127.0.0.1`, bearer token | read-only |
| Site | `mkdocs.yml`, `brain_site/`, `overrides/` | CI → Pages; `site` container | the committed corpus and graph | static HTTPS | `site/` (build output) |
| AI enrichment, hosted | `ai.py` (`AnthropicProvider`, `XAIProvider`) | any, when keyed | `api.anthropic.com`, `api.x.ai` | HTTPS | `context/vault/synthesis.json` (concept summaries) |
| AI processing, local | `ai.py` `LocalProvider` (`build --ai local`); `engine process` is **planned** (P3) | x870e, or the Mac through a forward | llama-server | HTTP on loopback or `fleet-net` | `context/enrich/distill.json` (card essences, the apex); `context/vault/synthesis.json` (concept summaries) |
| Vector store (**planned**, P4) | Qdrant collection `readme-sections` | x870e, the hub's Qdrant | — | HTTP on loopback | not committed; rebuilt from chunks |
| Hooks | `hooks.d/<stage>/` | wherever the build runs | — | subprocess, allowlisted environment | stdout only |
| Wiki.js (legacy) | `docker-compose.yml` profile `wikijs` | a clone outside the hub | Postgres | HTTP | Docker volumes |

## 3. Environment

Configuration comes from the environment, from `.env` (copied from [`.env.example`](dot-env.example), never committed) or from the shell. Names follow hub UPS-OPS-02. Nothing here is a URL or a key in a committed file.

| Variable | Read by | Default | Purpose |
| --- | --- | --- | --- |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN`, `CLAUDE_CODE_OAUTH_TOKEN` | `ai.py` | unset (heuristic build) | Anthropic enrichment; OAuth bearer when no API key |
| `XAI_API_KEY` (or `GROK_API_KEY`), `GROK_MODEL` | `ai.py` | unset | xAI enrichment |
| `CONTEXT_AI_MODEL` | `ai.py` | `claude-opus-5-5` | Anthropic model |
| `CONTEXT_AI_MAX_CALLS`, `CONTEXT_AI_DEADLINE_S` | `ai.py` | unlimited, `600` (`3600` with `--ai local`) | Per-build model budget |
| `CONTEXT_INJECTION_STRICT` | `screen.py` | `0` | A quarantined AI output fails the build |
| `CONTEXT_HOOKS_STRICT`, `CONTEXT_HOOK_ENV` | `hooks.py` | `0`, empty | A failing hook fails the build; extra variables a hook may see |
| `OPENAI_BASE_URL` | `ai.py` | unset (no local model) | The OpenAI-compatible model server `--ai local` uses; the hub's `tools/dash hf env README` writes it |
| `OPENAI_API_KEY` | `ai.py` | unset | A bearer for a server that needs one; llama-server does not |
| `CONTEXT_LOCAL_TIMEOUT_S` | `ai.py` | `300` | Per-call timeout for the local server, which loads a model from disk on its first call |
| `CONTEXT_LOCAL_CHAT_MODEL`, `CONTEXT_LOCAL_EMBED_MODEL`, `CONTEXT_LOCAL_RERANK_MODEL`, `CONTEXT_LOCAL_VISION_MODEL` | `ai.py` | the registry's `processing.roles` | Override a role for one run |
| `QDRANT_URL` (**planned**, P4) | the index | unset (lexical only) | The vector store |
| `OTEL_EXPORTER_OTLP_ENDPOINT` (**planned**) | `ai.py` | unset | Spans for every model call to Phoenix (UPS-OPS-15) |
| `README_SITE_PORT` | `docker-compose.yml` | `8002` | Host port of the `site` container |
| `README_CONTAINER_USER` | `docker-compose.yml` | `0:0` | The uid:gid the `engine` container writes as (§ 4) |
| `FLEET_ASSIST` | `mkdocs.yml` | unset | Mount the hub's page bridge in `mkdocs serve` |
| `WIKI_*`, `PGADMIN_*` | `docker-compose.yml` | see `.env.example` | The legacy Wiki.js stack |

`OPENAI_BASE_URL` takes one of three values, depending on where the caller runs:

| Caller | Value |
| --- | --- |
| A process on x870e | `http://127.0.0.1:11435/v1` |
| A container on x870e joined to `fleet-net` | `http://fleet-llama-server:8080/v1` |
| The Mac, through the SSH forward of OPERATIONS.md § 4 | `http://127.0.0.1:11435/v1` |
| A container on the Mac, through the same forward | `http://host.docker.internal:11435/v1` |

## 4. Containers

One [`Dockerfile`](Dockerfile) builds two images. Both carry the toolchain only: the checkout is bind-mounted at `/work`, so a container runs the branch you are on and writes into your working tree.

| Service | Profile | Image | Port | Mount | Does |
| --- | --- | --- | --- | --- | --- |
| `engine` | `tools` | `readme-engine:local` (target `engine`) | — | `.:/work` | `docker compose run --rm engine <command>` runs any engine command |
| `mcp` | `tools` | `readme-engine:local` | — | `.:/work:ro` | `docker compose run --rm -T mcp` is a stdio MCP server for a client |
| `site` | `standalone` | `readme-site:local` (target `site`) | `127.0.0.1:${README_SITE_PORT:-8002}` | `.:/work:ro` | `mkdocs serve` over the corpus |
| `wiki`, `db` | `wikijs` | `requarks/wiki:2`, `postgres:18-alpine` | `127.0.0.1:${WIKI_PORT:-3000}` | `./docs` read-only; named volumes | Legacy Wiki.js (PLAN.md Decision 3: to retire) |
| `pgadmin` | `wikijs-admin` | `dpage/pgadmin4` | `127.0.0.1:${PGADMIN_PORT:-5050}` | named volume | Database UI for the legacy stack |

The file follows the hub's compose rules:

- Every port binds `127.0.0.1` (UPS-REPO-34).
- No `container_name:` (REPO-35).
- `env_file` is `required: false` (REPO-36), and every service sits behind a profile: inside the hub, its core already serves this site (`mkdocs` on `:8001`, from README's checkout) and Wiki.js on x870e.
- Images follow the fleet pins `python 3.14` and `postgres 18` (REPO-37).
- Healthchecks probe `127.0.0.1` (REPO-38).
- Postgres mounts `/var/lib/postgresql` (REPO-39).
- Every service carries the `com.bamr87.fleet.*` labels and `json-file` rotation (UPS-OPS-17).

**File ownership.** The `engine` container runs as root by default (`README_CONTAINER_USER=0:0`), because root in a container is the host user under rootless Podman (x870e) and under Docker Desktop (the Mac). On rootful Docker on Linux, set `README_CONTAINER_USER="$(id -u):$(id -g)"` so the files it writes stay yours.

**Planned services** join this file only when their code ships. Each one, in its phase:

| Service | Phase | Profile | Does |
| --- | --- | --- | --- |
| `process` | P1 | `xe` | Joins `fleet-net`; enrich, embed and distill |
| `mcp-http` | P6 | `xe` | Joins `fleet-net`; binds `127.0.0.1` with a bearer |

## 5. The model plane on x870e

README uses the hub's model servers. It runs none of its own. The hub owns their deploys, pins and start-up (hub `docs/HUGGINGFACE.md`, `infra/hf/`, constitution § 30); this section is what README relies on.

| Role | Model (llama-server preset) | Used by | Notes |
| --- | --- | --- | --- |
| chat | `qwen3.5-9b` (32k context, about 97 tokens a second) | enrich, distill | One slot each; the router keeps at most two models loaded and evicts the least recently used |
| vision | `qwen3-vl-8b` | alt text for images and diagrams | Runs in its own pass, so it and the chat model do not evict each other per page |
| embed | `qwen3-embedding-0.6b` (1,024 dimensions) | embed, query embedding | Small; loaded first, with the reranker |
| rerank | `qwen3-reranker-0.6b` | rerank the top 50 | Optional; off until P4's eval says otherwise |

These are the roles of README's row in the hub's `_data/hf_profiles.yml`. A run records the catalog revision it used, and a role's output is committed only after its eval set in `evals/` passes (ADR 0005 § 4).

**Limits:**

- The card is 16 GB and shared with Ollama (13 GiB when its chat model is loaded) and with games. A processing run checks `/v1/models` first and stops with a message if its role cannot load.
- llama-server starts by hand: `systemctl --user start llama-server`, a hub deploy step.

## 6. Data stores

| Store | Where | Size (2026-12-22) | Committed | Rebuild | Backup |
| --- | --- | --- | --- | --- | --- |
| Corpus | `docs/<project>/**` | 112 MB, 8,889 pages | yes | `collect` | git |
| Pyramid, navigation, vault | `context/**`, `nav.yml`, `docs/brain/**`, `docs/browse/**` | 9.0 MB (`context/`), 1 MB (`nav.yml`) | yes | `build` | git |
| Clone caches | `.cache/collect/`, `.cache/fleet/` | varies | no | `collect`, `survey` | none needed |
| Page store (R1) | in memory, one per `build` (`scripts/context_engine/pages.py`) | the corpus text: a build peaks at 352 MB of memory, 32 MB more than before (2026-12-23, the Mac) | no | every `build` | none needed |
| Section index (P2) | `.cache/knowledge.db` (SQLite FTS5): the sections themselves and their index, one file | 164 MB: 74,044 sections of 8,586 pages (2026-12-23); about 5 s of a build, which now takes 12.7 s and peaks at 510 MB of memory on the Mac | no | every `build`, or `index` alone (written whole, then renamed) | none needed |
| Completion cache | `context/enrich/distill.json` | a few KB: one entry per card and the apex | yes | `build --ai local` (or a hosted provider) | git |
| Enrichment caches (**planned**, P3) | `context/enrich/<project>.jsonl` | estimate about 5 MB | yes | `engine process` on x870e | git |
| Vectors (**planned**, P4) | the hub's Qdrant on x870e, collection `readme-sections` | estimate a few hundred MB at 1,024 dimensions | no | `engine process` | none needed: rebuilt from chunks |
| Wiki.js (legacy) | Docker volumes `wiki-data`, `wiki-repo`, `db-data` | — | no | — | `scripts/wiki-manage.sh backup` (OPERATIONS.md § 7) |

## 7. Networks and access

- **Loopback only.** Every port a container or a planned server publishes binds `127.0.0.1`. Nothing README runs listens on the LAN (hub § 30.1).
- **The Mac reaches x870e over SSH** (`ssh x870e`), with the same port numbers forwarded to its own loopback (OPERATIONS.md § 4). There is no tailnet.
- **Containers on x870e** reach the model plane on the `fleet-net` network, which the hub's generated compose override attaches (hub `docs/FLEET-COMPOSE.md`).
- **Remote MCP access is opt-in.** It goes through the hub console's bearer-authenticated endpoint or a named tunnel (hub § 25.5–25.6), never a port opened here.

## 8. CI and publication

| Workflow | Trigger | Plane | Does |
| --- | --- | --- | --- |
| `aggregate-docs.yaml` | weekly cron (Mondays 03:23 UTC), manual; kill switch `AGGREGATE_DOCS_ENABLED=false` | control | sync → collect → build (`XAI_API_KEY` if set) → schema lint → `navcheck` → tracked-surfaces check → commit |
| `deploy-pages.yaml` | push to `main` on site paths, after `aggregate-docs`, manual | control → serving | build Gephi Lite (cached), `mkdocs build`, deploy to Pages |
| `docs-quality-check.yaml` | pull requests | control | schema lint, `navcheck`, tracked surfaces, doc lint, PR comment |
| `ci.yml`, `conformance.yml`, `verify.yml`, `pr-review.yml`, `release.yml` | pull requests, pushes | control | the hub's reusable gates and release-please |
| `markdown-oneline.yml` | Markdown changes | control | one paragraph per line |
| `claude.yml` | `@claude` comments | control | `anthropics/claude-code-action` with OAuth |

No workflow reaches x870e. Processing results arrive as a pull request from the node (ADR 0005 § 2).

## 9. Secrets

Secret values live only in GitHub secrets and in a local `.env` (hub UPS-OPS-03, OPS-22). The names, and where each is used:

| Name | Where set | Used by |
| --- | --- | --- |
| `XAI_API_KEY` | GitHub secret | `aggregate-docs.yaml` enrichment |
| `CLAUDE_CODE_OAUTH_TOKEN`, `ANTHROPIC_API_KEY` | GitHub secret; local `.env` | `claude.yml`; local enrichment |
| A bearer token for HTTP MCP (**planned**, P6) | x870e's environment | `mcp-http`; never committed, never the console's own token |

The local model plane needs no secret: llama-server and Qdrant are on loopback. A model receives no secret (hub § 30.3).

## 10. Hub-side registrations

These rows belong to the hub, one pull request there each, after this repository's change merges (hub constitution § 12, one repository per pull request). They are drafts, recorded here so the hub's change can be checked against this one.

`_data/ports.yml` gets a `projects:` entry. This publishes the site container in the docs band, which has `8002`–`8009` free:

```yaml
  README:
    host: compose
    compose: projects/README/docker-compose.yml
    profiles: [standalone]
    services:
      site: { port: 8002, band: docs, var: README_SITE_PORT }
```

`_data/mcp_servers.yml` gets a row for the stdio server it does not list today (hub § 25.1–25.2). The HTTP transport is added in P6:

```yaml
  - id: readme-context-engine
    role: spoke-server
    status: spoke
    owner: bamr87/README
    path: mcp/server.py
    transports: [stdio]
    entrypoint: 'python3 mcp/server.py'
    secret_env: []
    notes: 'Read-only fleet knowledge: cards, navigation, vault, features. Probe: python3 mcp/server.py --healthcheck. HTTP on x870e loopback arrives in ADR 0005 P6'
```

`_data/fleet.yml` does not change. Its `nodes.services.mkdocs: x870e` already places the hub's copy of this site.

## 11. Degradation

| Missing | Effect | Recovery |
| --- | --- | --- |
| No AI key | Cards and the apex whose facts did not move keep their cached model-written prose; the rest are heuristic; the build passes | Set a key, or run `--ai local` against x870e (OPERATIONS.md § 4) |
| x870e off, or its model server not started | No new enrichment or embeddings; builds use the committed caches; search is lexical | Start the node's model plane (OPERATIONS.md § 5) and rerun `engine process` |
| The card is busy (Ollama loaded, a game running) | `engine process` stops before its first call, with the role it could not load | Rerun later; runs resume by content hash |
| Qdrant unreachable | The vector leg is off; answers come from FTS5 | None needed; the next processing run rebuilds the collection |
| A model's pinned revision differs from the one served | The run refuses before any call | Pull the pinned revision (hub `tools/dash hf pull`) or bump the pin by pull request |
| An injection hit in AI output | The output is quarantined and the heuristic text is used; with `CONTEXT_INJECTION_STRICT=1` the build fails | Read `context/index/manifest.json` `quarantine`; fix upstream |
| GitHub unreachable during collect | The repository's pages stay frozen and the run fails, so nothing half-collected is committed | Rerun |
| Pages deploy lags the refresh | The site shows the previous build | PLAN.md Phase 0.7 |
