---
coverage: full
schema: '0.1'
source_file: evals/SCHEMA.md
source_repo: bamr87/README
source_url: https://github.com/bamr87/README/blob/main/evals/SCHEMA.md
title: SCHEMA — evals
---

# SCHEMA — evals

> The gold set and the sample agent trace the context eval gate scores.
> The runner lives in `scripts/context_engine/evaluate.py`.

## Structure

| entry | kind | purpose | rules |
|---|---|---|---|
| `SCHEMA.md` | file | This file | required |
| `README.md` | file | How to run the gate, add a question and score a trace | required |
| `questions.yml` | file | Gold questions: id, project, scope (`cards` or `corpus`), question, expected page paths, and the gate: recall and the characters an answer may cost | required |
| `example-trace.json` | file | One recorded answer the trace rubric attributes as a retrieval hit | required |

## Placement

- A new gold question is a row in `questions.yml`, added only after a person has confirmed the expected page answers it.
- A recorded agent session is a JSON file passed to `eval --trace`. It is not committed unless it is a fixture.

## Forbidden

- No generated scores in this directory. The report is stdout, and it carries no timestamp.
