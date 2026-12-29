# ADR 0005 — A local-model processing plane on the x870e node

- **Status**: proposed
- **Date**: 2026-12-22
- **Deciders**: the maintainer, by merging; proposed by a Claude Code session
- **Related**: [ADR 0003](0003-readme-as-the-fleet-knowledge-plane.md) (section index, vector leg, knowledge contract), [ADR 0002](0002-docs-as-an-obsidian-vault.md), [ADR 0004](0004-webgl-graph-explorer-and-atlas.md), [PLAN.md](../../PLAN.md) §§ 3–5, [INFRA.md](../../INFRA.md), [OPERATIONS.md](../../OPERATIONS.md), [#47](https://github.com/bamr87/README/issues/47), [#46](https://github.com/bamr87/README/issues/46); in the hub: constitution § 25 (MCP lifecycle) and § 30 (on-premise compute), `docs/HUGGINGFACE.md`, `docs/ONPREM-COMPUTE.md`, `_data/hf_profiles.yml` (README's row), `infra/hf/`

## Context

The maintainer's goal is for README to be the fleet's tool and central information hub. It should scan all documentation, both what is written and what can be inferred from code. Local models on the x870e node ("XE") should pre-process and post-process that material to chunk, index and distill it. The result should be presented through documentation generators and data visualizations, and be integrable over MCP. This ADR measures how far the engine is from that today (`main@5f953bd9`, 2026-12-22), names what XE already offers, and decides where each stage runs.

**What the engine does today.**

| Capability | Today | Gap |
| --- | --- | --- |
| Sources | Markdown only: `collect.py` filters `git ls-files` to `.md`; the one other input is each repo's `features/features.yml` | Nothing is read from code: no docstrings, signatures, CLI commands, compose services, workflows or API specs |
| Unit of retrieval | The page | No chunks; the term index covers 53 documents (the apex, 26 cards, 26 navigation trees, 1,642 terms) |
| Corpus search | None server-side. `get_doc` reads one page by exact path; the browser's lunr index is the only full-text search | 8,889 pages (112 MB) are readable but not searchable. In the container check for this ADR, `query release` ranks the zer0-mistakes card first |
| AI layer (`ai.py`) | Anthropic and xAI over HTTPS, text in and text out, URLs fixed in the class; mock for tests | No base URL, so no local model; no embeddings, rerank or JSON output; only concept summaries are cached, so a keyless build replaces AI prose with heuristic text (all 26 committed cards are `enrichment: heuristic`) |
| Serving | MCP over stdio, 13 read-only tools | Not reachable from XE, the hub console or a remote agent without a local checkout |
| Presentation | MkDocs Material site, WebGL graph explorer, Atlas, vault workspace (ADR 0004) | No dashboards over health, freshness, coverage, retrieval quality or processing runs |
| Pipeline shape | The corpus is read at least four times per refresh (`generate_docs_index.py`, extractor, brain, navigator, vault graph), through about seven front-matter parsers. `generate_docs_index.py` runs outside the engine and commits a 25 MB `docs/docs_index.json` that carries an absolute build path | Every new stage would add another scan; there is no per-page content cache to hang pre-processing on |

**What XE offers** (hub `docs/ONPREM-COMPUTE.md`, `docs/HUGGINGFACE.md`, `infra/hf/`, 2026-12-22):

- **Hardware.** A Radeon RX 9070 XT with 16 GB of VRAM (ROCm, no CUDA), 64 GB of RAM, 32 threads, and an 8 TB model store at `/var/mnt/llm`.
- **llama.cpp server in router mode.**
  - Endpoints: `127.0.0.1:11435` on the node, and `http://fleet-llama-server:8080` from a project container on `fleet-net`.
  - It speaks OpenAI-compatible chat, `/v1/embeddings` and `/v1/rerank`.
  - It serves `qwen3.5-9b` (about 97 tokens a second), `granite-4.2-8b`, `qwen3-embedding-0.6b` (1,024 dimensions), `qwen3-reranker-0.6b` and `qwen3-vl-8b`.
  - It holds at most two models at once, with one slot each.
- **Hub Qdrant 1.18.1** on loopback.
- **Phoenix** for LLM traces.
- **`xe_meter`** for energy.
- **README's own model profile.** The hub's `_data/hf_profiles.yml` already has a README row: `OPENAI_BASE_URL={llama}/v1`, with embed, rerank and vision roles, and the next step "Semantic search over the aggregated docs, and alt text for diagrams".

**Limits that shape the design.**

- The node is also a gaming machine. Its model servers start by hand, and they share the card with Ollama, which holds 13 GiB when loaded.
- Every service binds loopback (hub § 30.1).
- The hub's guardrail is that "a fleet repo's own product loading a model is that repo's business, held to its own tests". So the § 30.3 allowlist gates hub harness work, not this pipeline. README still holds itself to the same discipline.

**README's own invariants.**

- Builds succeed with no key or network (NFR1).
- Surfaces are diff-stable (NFR2).
- The MCP server is read-only.
- The corpus is untrusted input.

The prototype numbers ADR 0003 recorded still stand: 41,870 sections of 4,177 pages in 1.9 s, a 61 MB SQLite FTS5 file, and the right project first for 23 of 25 questions against 16 today.

## Decision

README gains a **processing plane**: the stages that need a model run on XE against the fleet's local model servers, and everything they produce comes back as a cache keyed by content. Every other machine (GitHub Actions, the Mac, Pages) builds the same surfaces from those caches without a model, so NFR1 and NFR2 hold, and a stage whose model is off degrades to today's behaviour instead of failing.

### 1. The pipeline, stage by stage

| # | Stage | Does | Runs on | Model | Writes | Committed |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Gather | Today's `collect`, plus the code files the registry's new `derive:` rule selects, kept in the clone cache, never in `docs/` | CI, any machine | none | `.cache/collect/`, `context/vault/collect.json` | manifest only |
| 2 | Normalize | One page store: one scan, one front-matter parser, a content hash per page; today's screens (`redact.py`, `hidden.py`), unwrap and link weaving move behind it | anywhere | none | `.cache/pages.db` | no |
| 3 | Derive | Deterministic reference from code (§ 3) | anywhere | none | `docs/<project>/_derived/**` | yes |
| 4 | Chunk | Split every page at H1–H3 into chunks of at most 2,400 characters (the hub code index's cap), each with its breadcrumb, `doc_type`, tier, source commit and hash | anywhere | none | `.cache/pages.db` | no |
| 5 | Enrich | Per page, by a local model: `doc_type`, a one-sentence summary, keywords, the questions it answers, alt text for images; for derived pages, an *inferred* summary of what the code does | **XE** | `qwen3.5-9b`, `qwen3-vl-8b` | `context/enrich/<project>.jsonl` | yes |
| 6 | Embed | Vectors for every chunk | **XE** | `qwen3-embedding-0.6b` | Qdrant collection `readme-sections` | no |
| 7 | Index | Lexical FTS5 with BM25 everywhere (ADR 0003 K1); the vector leg and reciprocal-rank fusion where the embedder is reachable; an optional rerank of the top 50 | anywhere; vectors on XE | `qwen3-reranker-0.6b` (optional) | `.cache/knowledge.db` | no |
| 8 | Distill | Today's facts → cards → apex, plus topics and a digest; model-written card essences, apex and topic prose from facts only (`ai.wrap_facts`), checked against the facts (FR16 faithfulness) or replaced by the heuristic text | text: **XE** or a hosted provider; the rest anywhere | `qwen3.5-9b` | `context/**`, `context/enrich/distill.json` | yes |
| 9 | Present | The MkDocs site; build-time dashboards (§ 6); the `knowledge/v1/` bundle and `llms.txt` (ADR 0003 § 5) | CI → Pages | none | `site/`, `docs/brain/**` | generated pages only |
| 10 | Serve | MCP over stdio as today, plus streamable HTTP on loopback behind a bearer (hub § 25.5); ADR 0003's four `knowledge_*` tools | any machine; HTTP on XE | query embedding when the vector leg is on | — | — |
| 11 | Evaluate | Retrieval (hit@1, hit@5), card faithfulness, and an eval set per model role (§ 4) | anywhere | the role under test | stdout, `evals/` | gold sets only |

**Pre-processing** is stages 2–6, and **post-processing** is stages 7–8.

**Caching.** Each model call's output is cached under the hash of its input, the prompt version and the model's pinned revision. A rerun over an unchanged corpus makes no model call, and a build without a model reads the committed caches. Embeddings are the exception: they are rebuilt where the embedder runs, because a query needs the same embedder at query time anyway.

### 2. Where each plane runs

| Plane | Machine | What runs | Reaches |
| --- | --- | --- | --- |
| Control | GitHub Actions (hosted) | Stages 1–4, 7 (lexical), 8 (from caches), 9 and the gates, as `aggregate-docs.yaml` and `deploy-pages.yaml` do today | GitHub, Pages; never XE |
| Processing | XE, from its own checkout (`~/bamr87/projects/README`), as a local session under hub § 30.2 | Stages 5, 6 and 8's model prose, through a new `engine process` command that is resumable and budgeted | llama-server and Qdrant on loopback or `fleet-net` |
| Serving | Pages (static); any checkout (stdio MCP); XE (HTTP MCP on loopback, reached through the hub console or an SSH forward) | Stage 10 | the committed pyramid; Qdrant for the vector leg |
| Edge | The Mac | Development and the containers in `docker-compose.yml`; reaches XE's models through the SSH forwards (OPERATIONS.md § 4) | XE over SSH only |

**How results get back.** A processing run on XE writes its caches on a branch and opens a pull request, never a push to `main`. The PR passes the same gates as any other change, and the next control-plane build consumes the caches. A self-hosted runner on XE (hub § 30.5) is a later option, not the default.

### 3. Documentation inferred from code

Code is read for documentation in two tiers that never mix.

- **Derived** (deterministic, exact, stage 3):
  - Python: module docstrings and public signatures through `ast`, and `argparse`/`click` command trees.
  - JavaScript and TypeScript: `package.json` scripts, `bin` and exports.
  - Compose services, ports and profiles.
  - GitHub workflow triggers and jobs.
  - OpenAPI and JSON Schema files.
  - Makefile and justfile targets.
  - `.mcp.json` servers.
  - The standard `AGENTS.md` sections, `.github/sdlc.yml` and `features/features.yml` (ADR 0003 § 4 profiles).

  Each output is a page under `docs/<project>/_derived/`, marked `GENERATED` (hub UPS-DOC-05), citing its source path and commit. It is navigable like any other page.
- **Inferred** (model-written, stage 5): for a derived page, or an undocumented directory the survey's G3 check names, a short account of what the code does. It is screened by `screen.py` on the way in and out, and checked so that every path and symbol it names exists in its input. It is stored in `context/enrich/`, never written into an authored page, and always labelled `tier: inferred`.

Every chunk and every MCP answer carries a tier in its provenance:

| Tier | Meaning |
| --- | --- |
| `authored` | Upstream text |
| `derived` | Computed from code |
| `inferred` | Written by a model from code or text |
| `distilled` | The pyramid |

An answer never presents inferred text as authored. Code is read from public repositories only, after the same secret screen as pages, with size caps from the registry.

### 4. The provider layer and model discipline

`ai.py` gains an OpenAI-compatible provider:

- It reads `OPENAI_BASE_URL`, the name the hub's `tools/dash hf env README` already writes.
- It offers chat, `/v1/embeddings` (batched input) and `/v1/rerank`, plus JSON-schema output for enrichment records.
- `--ai local` selects it.

Model names are role aliases from the registry (§ 5), resolved to the catalog's pinned revisions in the hub's `_data/hf_models.yml`, and each run records the revision it used.

Before a role's output is committed, README runs that role's eval set in `evals/`:

| Role | Eval |
| --- | --- |
| `doc_type` | Accuracy on a labelled sample |
| Summaries | Faithfulness |
| Embeddings and rerank | Retrieval hit@5 against lexical |
| Alt text | A reviewed sample |

This is the hub's § 30.3 discipline applied by choice. If the hub ever runs README's processing as harness work, the § 30.3 pin applies as well.

Every call:

- names its model from configuration, sets `max_tokens`, and logs tokens in and out (hub UPS-OPS-16);
- emits an OpenTelemetry span to Phoenix when `OTEL_EXPORTER_OTLP_ENDPOINT` is set (UPS-OPS-15);
- stays inside `CONTEXT_AI_MAX_CALLS` and a wall-clock deadline.

Cost is reported as the hub's § 30.4 requires: $0 metered for local runs, with the energy `xe_meter` measured.

### 5. Configuration, registry first

A `processing:` block in `_data/projects.yml` holds every knob. It carries no URL, host or secret; those come from the environment (INFRA.md § 3).

```yaml
processing:
  derive:
    include: ["**/*.py", "**/package.json", "**/pyproject.toml", "**/*compose*.y*ml",
              ".github/workflows/*.y*ml", "**/openapi*.*", "**/Makefile", "**/justfile", ".mcp.json"]
    exclude: ["**/node_modules/**", "**/vendor/**", "**/dist/**", "**/*.min.js", "**/fixtures/**"]
    max_file_kb: 256
  chunk: {split_at: [1, 2, 3], max_chars: 2400, min_chars: 120}
  enrich:
    prompt_version: 1
    roles: {chat: qwen3.5-9b, vision: qwen3-vl-8b}
    budget: {max_pages_per_run: 2000, deadline_s: 14400}
  embed: {role: qwen3-embedding-0.6b, dims: 1024, collection: readme-sections}
  rerank: {role: qwen3-reranker-0.6b, top_k: 50, enabled: false}
```

### 6. Presentation: generators and visualizations

The site stays the documentation generator. It gains build-time dashboards in the style of ADR 0004: deterministic SVG computed in `brain_site/views.py`, with no new runtime library. They cover:

- coverage: pages, derived pages and inferred summaries per project;
- freshness: crawled commit against the hub's pin, the ADR 0003 K5 lag;
- documentation health from the survey;
- retrieval eval scores over time;
- the processing ledger: runs, pages enriched, cache hits, tokens and energy.

Runtime metrics of processing runs (latency, throughput, card memory) belong to the hub's Grafana and Phoenix on XE, not to the site. The `knowledge/v1/` bundle and `llms.txt` (ADR 0003 § 5, PLAN § 5) are the machine-readable presentation.

### 7. Refactors this rests on

These change no behaviour, and each lands before the stage that needs it:

| # | Refactor |
| --- | --- |
| R1 | One page store and one front-matter parser, replacing the four scans and about seven parsers. **Done (P1):** `pages.py`. A build opens one store and refreshes it before each stage that reads `docs/`, so the extractor, the brain, the navigator and the graph read each page once (8,890 pages, 9,266 reads: the rest are pages the build itself wrote), and a keyless build takes 8.8 s instead of 13.4 s on the Mac. Every engine reader, and the validate stage's `check_frontmatter.py`, `mkdocs_quality_report.py` and icon gate, split a page's block with `parse_front_matter`: libyaml, with the pure-Python loader when libyaml refuses a block, so a block parses as `yaml.safe_load` parses it on any machine. The store lives in memory; `.cache/pages.db` comes with P2's chunks, its first reader. One output moved: the navigator read an 8 KB head, so a page with longer front matter lost its title (lifehacker.dev's IT Alphabet book was "Index"). `fix_h1.py`, `normalize_tags.py` and `clean_frontmatter.py` keep their own split, because they rewrite pages and `clean_frontmatter.py` drops collect's provenance: they are to be fixed or retired, not given a parser that lets them finish |
| R2 | `generate_docs_index.py` folded into the engine as a stage. `docs/docs_index.json` stops being committed, which also ends the absolute-path leak. **Done (P1):** the extractor's rollups read every page in the pass that lists them and `get_doc` checks the path itself, so nothing replaces the file. Two outputs moved: three pages whose front matter holds `'---'` no longer have it counted as body, and `get_doc` serves the corpus as it is rather than as last indexed |
| R3 | The provider layer of § 4, with a per-item cache at every AI call site. **Done (P1):** `ai.LocalProvider` and `ai_cache.py` |
| R4 | Hook stages for collect and chunk (`post_collect`, `post_chunk`), so pre-processing has a plug point. **Done (P2):** `collect` fires `post_collect`, and `build` fires `post_chunk` after the section index |
| R5 | One search path in `query.py`: `features.search` and `get_doc` ride on it |
| R6 | An MCP transport split: stdio and loopback HTTP over one dispatcher |
| R7 | `scripts/harmonize/` archived (PLAN Decision 6); its document-type vocabulary moves into enrich |
| R8 | The Wiki.js stack retired (PLAN Decision 3) |

### Rollout

| Phase | Change | Exit criterion |
| --- | --- | --- |
| P0 | This ADR, [INFRA.md](../../INFRA.md), [OPERATIONS.md](../../OPERATIONS.md), the container stack (`Dockerfile`, `docker-compose.yml`) | `docker compose run --rm engine build --ai off` reproduces the committed `context/` |
| P1 | R1–R3; `--ai local` against XE for today's card essences and concept summaries | A keyless rebuild reproduces the model-written essences from the cache |
| P2 | Chunk and FTS5 (ADR 0003 K1) with the retrieval eval | hit@1 and hit@5 reported; "release-please" returns sections. **Done:** `chunk.py` and `sections.py`; the sections live in `.cache/knowledge.db` with their index, so stage 4 writes no separate `pages.db` until enrich needs a per-section cache. On the 8 gold questions the expected page is first for 4 and in the top 5 for 7, the right project first for 7 and in the top 5 for all 8; "release-please" and "kill switch" land on the sections that describe them. `search_context` and `query` take `scope` (`cards`, `corpus`, `all`), `project` and `doc_type` |
| P3 | Enrich on XE behind its eval sets; caches delivered by pull request | `doc_type` accuracy and summary faithfulness reported per run |
| P4 | Embed, the Qdrant collection, fusion and rerank (ADR 0003 K7) | Hybrid beats lexical on hit@5, or stays off |
| P5 | Derive from code, then inferred summaries | Every active project has derived pages; inferred text carries its tier everywhere it appears |
| P6 | HTTP MCP on XE, registered in the hub's `_data/mcp_servers.yml`; the hub's `knowledge_*` tools (ADR 0003 K4) | The hub console answers a repository question from README over HTTP |
| P7 | Dashboards and the `knowledge/v1/` bundle | The site shows every dashboard of § 6 from committed data |

P1 and P2 need nothing from XE beyond a running llama-server, and each is worth having alone.

### Decisions taken

The maintainer took the recommended answer to each open question on 2026-12-22, in the session that opened [#108](https://github.com/bamr87/README/pull/108). Merging ratifies them with the rest of this record.

1. **Vectors** live in a README-owned collection, `readme-sections`, in the hub's Qdrant on XE. `sqlite-vec` is not adopted.
2. **Processing results** reach `main` by a pull request from XE. A self-hosted runner is not set up.
3. **Derived pages** are committed under `docs/<project>/_derived/` and published.
4. **Inferred text** may appear on the published site, only in a labelled callout on a derived page and never inside an authored page.
5. **PLAN.md Decisions 3 and 6 stand**: Wiki.js is retired (R8) and `scripts/harmonize/` archived (R7).

## Consequences

**Positive**

- Every stage that needs a model has one home (XE), at $0 metered spend, and every other stage stays offline and deterministic.
- Search reaches sections, with snippets, and optionally meaning, without a hosted service.
- Code becomes a documentation source, and the reader can always tell computed facts from model-written prose.
- A model outage, a gaming session or a powered-off node costs freshness of enrichment, never a failed build.

**Negative**

- Enrichment caches grow the repository. A rough estimate, unmeasured: 8,889 pages at about 600 bytes a record is about 5 MB. P3 measures the real size.
- **The first enrichment pass is long.** At about 97 tokens a second and roughly 150 output tokens a page, generation alone is about 3.8 hours for today's corpus (estimate). Prompt processing on this card is not yet measured. Later runs touch only changed pages.
- The vector leg works only where the embedder runs, so CI and Pages answer lexically.
- Processing on XE depends on the node being on and its model server started; results arrive by pull request, so enrichment lags the crawl.
- Two more registries of meaning (`processing:` here, the model catalog in the hub) must stay in step; the run record names the revision it used, so drift is visible.

## Alternatives considered

- **Hosted models for enrichment** (Anthropic, xAI through today's layer). Rejected as the default on cost and volume: tens of thousands of chunks a pass. It stays available for distillation prose, where the volume is 26 cards.
- **Ollama as the runtime.** It shares the card, but its pinned embedder (`nomic-embed-text`) belongs to the hub's code index and cannot change without rebuilding Kilo's collections. llama-server serves embed, rerank and vision models under one OpenAI-compatible API, and README's hub profile already names it.
- **vLLM, LM Studio, or a LiteLLM gateway.** Rejected by the hub (`docs/ONPREM-COMPUTE.md`, ADR 0019); README follows the fleet's runtime.
- **Elasticsearch on XE.** It is the hub's log plane, with security off. It is not a document store for public answers.
- **Import the hub's `fleet_index.py` or ragio-ai's retrieval code.** They are different repositories with different contracts. README reuses their measured choices (the 2,400-character chunk cap, hybrid fusion, citation fences) without importing them.
- **An AI-written repository wiki** (DeepWiki-style). Its pages are model output presented as documentation. The inferred tier keeps that value with a label, and derived pages keep what can be computed exact.

## Supersedes / Superseded by

- Supersedes: none; extends ADR 0003 (its K1, K4 and K7 become phases P2, P6 and P4 here, and K5's lag feeds the freshness dashboard of § 6) and PLAN § 3
- Superseded by: none
