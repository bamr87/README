---
description: How to run README's engine, MCP server and site in containers, reach
  the x870e model plane, run processing there, back up and recover its stores, and
  bring a repository's documentation up to its code.
source_file: OPERATIONS.md
source_repo: bamr87/README
source_url: https://github.com/bamr87/README/blob/main/OPERATIONS.md
title: OPERATIONS — running README
---

# OPERATIONS — running README

> How to run README's engine, MCP server and site in containers, reach the x870e model plane, run processing there, back up and recover its stores, and bring a repository's documentation up to its code.

What runs where, and why, is in [INFRA.md](INFRA.md). This file is the procedures. Each step names a check that proves it worked and the way back. Steps marked **planned** depend on [ADR 0005](../adr/0005-local-model-processing-plane.md) phases that have not shipped. A step that changes the x870e node is a hub deploy step and the maintainer's to run (hub constitution § 10.5, § 30.1): this file names the command and does not run it for you.

## 1. Before you start

- A container runtime with Compose v2: Docker Desktop on the Mac, or rootless Podman with its `docker` wrapper on x870e.
- A checkout of `bamr87/README`, standalone or as the hub's `projects/README` submodule.
- Optional: `cp .env.example .env` and fill in only what you use. A build with no key is heuristic and complete.

The Mac keeps no standing containers. Start what a session needs, and stop it when the session ends (§ 2.6).

## 2. Containers

All commands run from the repository root.

### 2.1 Build the images

| | |
| --- | --- |
| Do | `docker compose build engine site` |
| Check | `docker image ls readme-engine:local readme-site:local` lists both |
| Undo | `docker image rm readme-engine:local readme-site:local` |

A bare `docker compose build` builds nothing, because every service sits behind a profile.

### 2.2 Run an engine command

| | |
| --- | --- |
| Do | `docker compose run --rm engine <command> [args]`, for example `status`, `query release-please`, `survey --local /work`, `eval` |
| Check | The command's own output; `status` prints the manifest with each project's fingerprint, and `freshness`: its age and why it is stale, if it is |
| Undo | Nothing to undo for read commands |

A keyless rebuild of the pyramid is `docker compose run --rm engine build --ai off`. It took 24 seconds on the Mac on 2026-12-22. Afterwards, `git status --short` should list only `context/index/manifest.json` and `context/index/freshness.md`, whose one `generated_at` line is the only wall-clock field the build writes; anything else is a determinism defect worth a finding. Undo it with `git checkout -- context/index/`.

`collect` needs the network and writes the corpus; run it as you would on the host.

### 2.3 Serve the site

| | |
| --- | --- |
| Do | `docker compose --profile standalone up -d site` |
| Check | `curl -sL -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8002/README/` prints `200` once the first build finishes. `docker compose logs site` shows `Documentation built in …`; it took 159 seconds for 8,889 pages on the Mac |
| Undo | `docker compose --profile standalone down` |

The path is `/README/` because `site_url` carries it, and `/` redirects there. Any change under `docs/` or to the theme rebuilds the whole site, and the server holds requests until the rebuild ends. To rebuild only changed pages, run it in the foreground with `docker compose --profile standalone run --rm --service-ports site serve --dev-addr 0.0.0.0:8000 --dirty`; navigation, backlinks and the graph can then lag until a full rebuild. Set `README_SITE_PORT` when 8002 is taken.

### 2.4 Use the MCP server from a container

The server speaks stdio, so a client launches the container as its command. In the client's MCP configuration, with the absolute path of this checkout:

```json
{
  "mcpServers": {
    "readme-context-engine": {
      "command": "docker",
      "args": ["compose", "--project-directory", "/absolute/path/to/README", "run", "--rm", "-T", "mcp"]
    }
  }
}
```

| | |
| --- | --- |
| Check | Send `initialize` and `tools/list` on stdin, one JSON-RPC message per line, to `docker compose run --rm -T mcp`: the reply lists 13 tools, `list_projects` through `find_features` |
| Undo | Remove the client entry |

`-T` matters: without it Compose allocates a terminal and the JSON-RPC stream is garbled. The committed [`.mcp.json`](dot-mcp.json) runs the same server without a container, which is the default inside this repository.

### 2.5 The legacy Wiki.js stack

| | |
| --- | --- |
| Do | `scripts/wiki-manage.sh start` (or `docker compose --profile wikijs up -d`); `scripts/wiki-manage.sh admin` adds pgAdmin |
| Check | `curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:3000/healthz` prints `200` |
| Undo | `scripts/wiki-manage.sh stop`; `docker compose --profile wikijs down -v` also deletes its volumes |

Nothing in the pipeline reads it, and PLAN.md Decision 3 retires it. Inside the hub, the hub's own `wiki` service takes port 3000, so set `WIKI_PORT` if both run. [WIKIJS-QUICKSTART.md](WIKIJS-QUICKSTART.md) has the rest.

### 2.6 Stop everything this repository started

`docker compose --profile tools --profile standalone --profile wikijs --profile wikijs-admin down` stops and removes every service in the file and keeps the volumes.

### 2.7 Inside the hub

The hub's core already serves this checkout's site on x870e: its `mkdocs` service (profile `docs`) publishes `127.0.0.1:8001`. Reach it from the Mac through the node's SSH forward. Use this repository's `site` container when you work on a branch the node's checkout is not on.

## 3. Files a container writes

The `engine` service bind-mounts the checkout and writes `context/`, `docs/` and `.cache/` as the uid in `README_CONTAINER_USER`, default `0:0`. Under Docker Desktop and rootless Podman, the files come out owned by you. On rootful Docker on Linux, export `README_CONTAINER_USER="$(id -u):$(id -g)"` first, or the files come out owned by root; `sudo chown -R "$(id -u):$(id -g)" context docs .cache` repairs a tree written without it. The `mcp` and `site` services mount the checkout read-only.

## 4. Reach x870e's models from the Mac

The model servers bind the node's loopback, so the Mac reaches them through an SSH forward at the same port numbers.

| | |
| --- | --- |
| Do | If `lsof -nP -iTCP:11435 -sTCP:LISTEN` shows nothing, run `ssh -N -L 11435:127.0.0.1:11435 -L 6333:127.0.0.1:6333 x870e` in a spare terminal (llama-server and Qdrant). The hub's node link (ADR 0023) carries these forwards once installed |
| Check | `curl -s http://127.0.0.1:11435/v1/models` lists the presets (`qwen3.5-9b`, `qwen3-embedding-0.6b`, …). `curl -s http://127.0.0.1:11435/v1/embeddings -H 'Content-Type: application/json' -d '{"model":"qwen3-embedding-0.6b","input":["hello"]}'` returns one vector of 1,024 numbers |
| Undo | Stop the `ssh -N` process |

Then point the engine at it: `OPENAI_BASE_URL=http://127.0.0.1:11435/v1` on the host, or `http://host.docker.internal:11435/v1` in `.env` for the `engine` container. The hub prints README's values with `tools/dash hf env README --from host`.

### 4.1 Write the cards with the local model

| | |
| --- | --- |
| Do | `OPENAI_BASE_URL=http://127.0.0.1:11435/v1 python3 -m scripts.context_engine build --ai local` |
| Check | The log opens with `[ai] local: chat qwen3.5-9b@<revision> (…) at …` and includes one `[ai] local:… N call(s), … tokens in, … out, $0 metered` total. `python3 -m scripts.context_engine eval` passes, so every card states only what its facts carry. A second, keyless `build --ai off` changes no card: `git status --short context/cards` is empty |
| Undo | `git checkout -- context docs README.md` before committing; after merging, revert the commit |

The build stops before any call when the server does not list the chat model (`processing.roles.chat` in `_data/projects.yml`). The first call loads the model from the node's disk, which is why each call gets 300 seconds. Commit `context/enrich/distill.json`, `context/vault/synthesis.json` and the regenerated cards together, in a pull request: the cache is what lets every keyless build after it reproduce the prose.

An empty model list means the node's model server is not started (§ 5). Connection refused means the forward is down.

## 5. On the x870e node

The model plane is the hub's. Starting and stopping it is a deploy step the maintainer runs on the node (hub `infra/hf/README.md`, `docs/XE-RUNBOOK.md`).

| Step | Command (on x870e) | Check | Undo |
| --- | --- | --- | --- |
| Start the model server | `systemctl --user start llama-server` | `curl -s http://127.0.0.1:11435/v1/models` lists the presets | `systemctl --user stop llama-server`, which frees the card for a game |
| Free the card | `systemctl --user stop ollama` when Ollama holds the chat model and a README run needs the card | `rocm-smi --showmeminfo vram` shows the memory released | `systemctl --user start ollama` |
| Run the engine | `cd ~/bamr87/projects/README && python3 -m scripts.context_engine status` with the node's Python; set `OPENAI_BASE_URL=http://127.0.0.1:11435/v1` | the command's output | — |

A container on the node reaches the model server as `http://fleet-llama-server:8080/v1`, on the `fleet-net` network that the hub's generated compose override attaches (INFRA.md § 10). That path arrives with the `process` service in ADR 0005 P1. Until then, run the engine with the node's Python.

## 6. A processing run (planned, ADR 0005 P1–P5)

This is the intended procedure, recorded so the command can be built to it. None of it runs today.

1. On x870e, in the README checkout: `git switch -c chore/process-$(date +%Y%m%d) origin/main`.
2. Check that the roles can load: `python3 -m scripts.context_engine process --check`. It reads `/v1/models` and the registry's `processing:` roles, and stops with the role it cannot load.
3. Run it: `python3 -m scripts.context_engine process [--project NAME] [--stage enrich,embed,distill]`.
   - It is budgeted by `processing.enrich.budget` and resumable, because every output is keyed by content hash.
   - It writes `context/enrich/` and the Qdrant collection, and prints pages processed, cache hits, tokens and the catalog revision used.
4. Gate it:
   - `python3 -m scripts.context_engine eval` passes for every role that produced output.
   - A keyless `build --ai off` then reproduces the model-written text from the cache.
5. Commit the caches, push, and open a pull request. The run's summary goes in the body, with cost reported as $0 metered plus the energy `xe_meter` measured.
6. Stop the model server if nothing else needs the card.

Undo: close the pull request and delete the branch. A Qdrant collection from a run that was never merged is deleted with `curl -X DELETE http://127.0.0.1:6333/collections/readme-sections` on the node, and the next merged run rebuilds it.

## 7. Backups and retention

| Store | Backup | Restore | Retention |
| --- | --- | --- | --- |
| Everything committed: corpus, pyramid, navigation, enrichment caches | git and GitHub | `git checkout` | history |
| `.cache/` (clones, and the section index `knowledge.db`) | none: rebuilt | `collect`; `index` for `knowledge.db` | delete freely |
| The Qdrant collection (planned) | none: rebuilt from chunks | the next processing run | replaced on every run |
| Wiki.js and its Postgres volumes (legacy) | `scripts/wiki-manage.sh backup` writes `backups/wiki-backup-<time>.{sql,-data.tar.gz,-config.tar.gz}` | `scripts/wiki-manage.sh restore backups/<file>.sql` | the maintainer's; `backups/` holds a copy of `.env` and is not committed |

A Wiki.js restore has not been exercised against this compose file (hub UPS-OPS-34 asks for one). Exercise it once before the stack holds anything worth keeping, or retire it first (PLAN.md Decision 3).

## 8. Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `docker compose up` or `build` does nothing | Every service is behind a profile | Name the service (`run engine`, `build engine site`) or pass `--profile` |
| The site answers 302 at `/` | `site_url` carries `/README/` | Open `http://127.0.0.1:8002/README/` |
| The site hangs for minutes after an edit | The full rebuild of 8,889 pages | Wait for `Documentation built`, or serve with `--dirty` (§ 2.3) |
| `Permission denied` writing `context/` from the engine container | Rootful Docker on Linux with a non-matching uid | `README_CONTAINER_USER="$(id -u):$(id -g)"` (§ 3) |
| The MCP client sees no reply or garbled JSON | Compose allocated a terminal | Add `-T` to `run` |
| `Bind for 127.0.0.1:8002 failed` | The port is taken | `README_SITE_PORT=8003 docker compose --profile standalone up -d site` |
| Port 3000 in use when starting Wiki.js | The hub's `wiki` or another app | Set `WIKI_PORT` |
| `/v1/models` is empty or refused | The node's model server is stopped, or the forward is down | § 5, § 4 |

## 9. Bring a repository's documentation up to its code

A cycle for a repository whose documents say too little. Each pass starts and ends with the same measurements, so it shows what it gained, and it stops when a pass gains nothing.

1. **Measure the documents.** From the repository's checkout, on a branch: `python3 -m scripts.context_engine survey --local PATH`. It prints the score and the findings: missing sections, no index, an oversized README, broken links.
2. **Measure the coverage.** `python3 -m scripts.context_engine survey --local PATH --coverage` lists every command, option, environment variable, configuration key, metric and package script that the source declares and no document shows, with the line that declares it. This is the work list.
3. **Measure the answers.** Write down 15 to 20 questions a user would ask, half of them ones the documents should already answer, and what a right answer contains. Collect the checkout into a scratch copy of this repository (`collect NAME --workspace DIR`, then `build`), ask each through `search_context` and `get_doc`, and note how many are answered and how many characters that took.
4. **Run what the documents say.** Try the install and quick-start commands in a throwaway home directory. Coverage can't see a command that is documented and wrong.
5. **Write from the code, not from the README.** Read the function behind each name. Put the reference in `docs/`, one subject per file, with a summary line under the title, headings that say what a reader would ask, and tables for names. Move text out of the README rather than copying it.
6. **Hold it with a test** in that repository: compare the names, defaults and types in the documents with the code, in both directions. Break the code on purpose, once per kind of name, and check that the test fails.
7. **Measure again**, with steps 1 to 3. For the answers, add questions that were not used while writing, because the first set has been tuned to.
8. **Propose it** as a pull request in that repository. When it is merged, add the repository to `_data/projects.yml` and `_data/fleet.yml` if it is missing. The weekly refresh collects it.

Defects in the program that the reading turns up go in that repository's issues; the documents describe what it does today.

The first run was on ryuoctl, in December 2026:

| Measure | Before | After |
| --- | --- | --- |
| Declared names documented | 30 of 115 | 115 of 115 |
| Survey score | 74 (C) | 93 (A) |
| Questions answered (20, some used while writing) | 10 | 20 |
| Fresh questions answered (15) | 6 | 15 |
| Characters read per fresh question | 6,265 | 3,534 |

Undo: nothing here writes outside the scratch copy and the repository's branch.
