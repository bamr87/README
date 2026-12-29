---
source_file: evals/README.md
source_repo: bamr87/README
source_url: https://github.com/bamr87/README/blob/main/evals/README.md
title: Context eval
---
# Context eval

> Three scores for the context pyramid: retrieval against a gold question set, faithfulness of each card to its fact sheet, and an attribution of an agent's answer from the pages the tools returned.

Run it from the repo root. It reads the committed pyramid and needs no API key:

```bash
python3 -m scripts.context_engine eval
python3 -m scripts.context_engine eval --json
python3 -m scripts.context_engine eval --trace session.json
```

The quick test suite runs the same gate, so a recall drop or an unsupported card claim fails CI.

## What each score means

Retrieval asks whether search places an expected page in the top hits. A question's `scope` says which search: `cards` (the default) looks for the project among every card in the fleet, and `corpus` looks for the section among the pages of the question's `project`, the two steps an MCP client is told to take. Both are gated. The cutoff and the minimum recall live in `questions.yml`. A miss means the index did not surface the page, which is a dataset failure.

Faithfulness reads every card and checks the claim against `context/facts/`. The repo, kind, status and corpus fingerprint in the front matter must match the fact sheet. Every number in the card body must occur in the facts. Every `docs/{project}/` link must be a key document or the browse map. A failure means the card says something the facts do not carry.

The agent score attributes an answer. It does not grade the prose.

| Attribution | The trace shows |
|---|---|
| `retrieval_hit` | The expected page was returned and the answer cites it. |
| `agent_ignored` | The expected page was returned and the answer does not cite it. |
| `retrieval_miss` | The tools returned pages and the expected one was not among them. |
| `no_retrieval` | The trace returned no page. |

A path the answer cites that no tool call returned is listed as an unsupported cite. The default completer, `cite-context`, names exactly the paths it was handed, and that arm is part of the gate so the rubric cannot silently rot. `--agent mock`, `--agent anthropic` and `--agent xai` run a real completion with the retrieved paths fenced as untrusted data. Their rate is reported and does not fail the gate unless `--strict-agent` is set.

## Sections

The eval also scores the section index (`.cache/knowledge.db`, ADR 0005 P2) against the `cards` questions, over the whole corpus, and reports it without gating: for each question, the rank of the first section on an expected page and of the first section of the expected project, as hit@1, hit@k and MRR. It reads the build's index when its fingerprint is the committed manifest's, and otherwise builds one from `docs/` for the run, which is what CI does (about five seconds). Those questions were written for the cards, so their expected page is a project's README, and a section on another page of the right project counts only at the project level. The `corpus` questions are the ones whose expected page holds the section, and they are part of the retrieval gate. Where this Python's SQLite has no FTS5 they cannot be asked, and the report says so.

## A recorded session

A trace file is a JSON list. `example-trace.json` is a retrieval hit:

```json
{
  "id": "djangoerp-ledger",
  "arm": "with_context",
  "tool_calls": [
    {"tool": "search_context", "key_docs": ["docs/djangoerp/README.md"]}
  ],
  "answer": "Double-entry accounting is described in docs/djangoerp/README.md."
}
```

`id` matches a question. `tool_calls` may carry `path`, `key_docs` or `results`. The paired comparison is two traces for the same question, one `with_context` and one `without_context`. Context helped when the armed trace is a retrieval hit and the empty trace is not.

## Adding a question

Add a row to `questions.yml` only when a person has confirmed that `expected_paths` answers `question`. Give it `scope: corpus` when the answer is a page inside a project and not the project itself. Then run `eval`. A question the current index cannot hit fails the gate, which is the signal to fix the index or to keep the question out until it can.
