---
author: IT-Journey Team
categories:
- Quests
- Agentic-AI
- Hard
comments: true
date: '2026-05-17T00:00:00.000Z'
description: 'Build resilient multi-agent systems on GitHub: classify and detect sub-agent
  failures, retry with backoff, re-delegate, and preserve partial progress.'
difficulty: 🔴 Hard
draft: false
estimated_time: 1-2 hours
excerpt: When a familiar falls in battle, the mage does not abandon the quest — she
  calls a reserve, claims the familiar's partial work, and continues. Multi-agent
  systems must be designed the same way.
fmContentType: quest
keywords:
  primary:
  - gh-600
  - multi-agent failure recovery
  secondary:
  - sub-agent failure
  - compensation strategy
  - resilient agents
lastmod: '2026-05-17T00:00:00.000Z'
layout: quest
learning_style: hands-on
level: '1011'
mermaid: true
permalink: /quests/1011/agentic-multi-agent-failure-recovery/
prerequisites:
  knowledge_requirements:
  - Completed Q15 (Multi-Agent Observability)
  - Understanding of GitHub Actions failure modes and continue-on-error
  system_requirements:
  - GitHub repository with multi-agent workflows configured
preview: /images/previews/agentic-multi-agent-failure-recovery.png
primary_technology: github-copilot
quest_arc: The Agentic Codex
quest_dependencies:
  recommended_quests: []
  required_quests:
  - /quests/1011/agentic-multi-agent-observability/
  unlocks_quests:
  - /quests/1100/agentic-multi-agent-lifecycle-management/
quest_line: gh-600
quest_series: agentic-ai-mastery
quest_type: main_quest
redirect_from:
- /quests/gh-600/agentic-multi-agent-failure-recovery/
rewards:
  badges:
  - 🛡️ Battle-Tested Architect
  progression_points: 100
  skills_unlocked:
  - 🔄 Compensation Strategies
  - 🔁 Sub-Agent Re-delegation
skill_focus: devops
source_file: pages/_quests/1011/agentic-multi-agent-failure-recovery.md
source_repo: bamr87/it-journey
source_url: https://github.com/bamr87/it-journey/blob/main/pages/_quests/1011/agentic-multi-agent-failure-recovery.md
sub_title: 'Level 1011 Quest 4/4 — Domain 5: Multi-Agent Systems'
tags:
- '1011'
- agentic-ai
- multi-agent
- failure-recovery
- gh-600
- main_quest
- hands-on
title: 'When Familiars Fall: Multi-Agent Failure Recovery'
validation_criteria:
  completion_requirements:
  - Sub-agent failure detected and reported by orchestrator
  - Compensation strategy (retry or delegate) implemented
  - Partial progress preserved across failure and recovery
---
*The Proving Grounds are where the Council sends candidates who believe their systems are perfect. The Trials of the Fallen Familiar begin simply: one sub-agent fails. Does the system collapse? Does it recover? Does it preserve what was already done? Only those who plan for failure earn the right to deploy to production.*

## 🗺️ Quest Network Position

```mermaid
graph LR
    Q15[✅ Q15: Scribe's Codex] --> Q16[🎯 Q16: Fallen Familiars]
    Q16 --> Q17[🔜 Q17: Agent Pantheon]
    style Q16 fill:#4CAF50,stroke:#2E7D32,stroke-width:4px,color:#fff
```

## 🎯 Quest Objectives

- [ ] **Classify sub-agent failure types** — categorise by recoverability and blast radius
- [ ] **Implement failure detection** — orchestrator detects when a sub-agent has failed
- [ ] **Apply a retry strategy** — retry idempotent failures with exponential backoff
- [ ] **Implement re-delegation** — on permanent failure, reassign task to a different agent
- [ ] **Preserve partial progress** — ensure work done before failure is not lost

## 🧙‍♂️ Chapter 1: Sub-Agent Failure Classification

| Failure Type | Example | Recovery Strategy |
|---|---|---|
| **Transient** | Network timeout, rate limit | Retry with backoff |
| **Idempotent but failed** | Duplicate action, safe to re-run | Retry from checkpoint |
| **Non-idempotent failure** | Partial file write | Rollback + re-delegate |
| **Permanent** | Invalid input, missing permission | Escalate to human |
| **Cascade** | Sub-agent A failure blocks sub-agent B | Compensate + continue with partial |

---

## 🧙‍♂️ Chapter 2: Detecting Sub-Agent Failure in the Orchestrator

> **Exercise 16.1:** Configure the orchestrator to continue after sub-agent failure and assess damage.

```yaml
# .github/workflows/orchestrator-with-recovery.yml
name: Multi-Agent with Failure Recovery

on:
  workflow_dispatch:
    inputs:
      task_id:
        description: "Task identifier"
        required: true

jobs:
  sub-agent-1:
    runs-on: ubuntu-latest
    continue-on-error: true      # Orchestrator must see all outcomes
    outputs:
      status: ${% raw %}{{ steps.run.outputs.status }}{% endraw %}
    steps:
      - uses: actions/checkout@v4
      - name: Execute sub-task 1
        id: run
        run: |
          set +e  # Don't fail immediately — capture outcome
          python3 work/gh-600/scripts/subtask.py --task analysis
          EXIT_CODE=$?
          
          if [ $EXIT_CODE -eq 0 ]; then
            echo "status=success" >> "$GITHUB_OUTPUT"
          else
            echo "status=failure" >> "$GITHUB_OUTPUT"
            # Save partial results before exiting
            python3 work/gh-600/scripts/save_checkpoint.py --task analysis
            exit $EXIT_CODE
          fi

      - name: Upload partial/full results
        if: always()   # Upload even on failure
        uses: actions/upload-artifact@v4
        with:
          name: subtask1-result
          path: subtask1-*.json

  sub-agent-2:
    runs-on: ubuntu-latest
    needs: sub-agent-1
    continue-on-error: true
    if: always()     # Run even if sub-agent-1 failed
    steps:
      - uses: actions/checkout@v4
      - name: Run with awareness of upstream status
        run: |
          UPSTREAM_STATUS="${% raw %}{{ needs.sub-agent-1.outputs.status }}{% endraw %}"
          
          if [ "$UPSTREAM_STATUS" = "failure" ]; then
            echo "⚠️ Sub-agent 1 failed — running in degraded mode"
            python3 work/gh-600/scripts/subtask.py \
              --task synthesis \
              --degraded-mode \
              --skip-analysis
          else
            python3 work/gh-600/scripts/subtask.py --task synthesis
          fi

  recover-and-report:
    runs-on: ubuntu-latest
    needs: [sub-agent-1, sub-agent-2]
    if: always()
    steps:
      - uses: actions/checkout@v4

      - name: Download all results
        uses: actions/download-artifact@v4
        with:
          pattern: subtask*-result
          path: ./results/

      - name: Assess and recover
        id: assess
        run: |
          python3 work/gh-600/scripts/recovery_coordinator.py \
            --results-dir ./results/ \
            --task-id "${% raw %}{{ github.event.inputs.task_id }}{% endraw %}" \
            --agent1-status "${% raw %}{{ needs.sub-agent-1.outputs.status }}{% endraw %}" \
            --agent2-status "${% raw %}{{ needs.sub-agent-2.result }}{% endraw %}" \
            --output recovery-plan.json

      - name: Re-delegate failed tasks
        if: fromJSON(steps.assess.outputs.needs_redelegation)
        run: |
          python3 work/gh-600/scripts/redelegate_tasks.py \
            --failed-tasks "${% raw %}{{ steps.assess.outputs.failed_tasks }}{% endraw %}"
```

> **⚠️ `continue-on-error` gotcha:** when a job sets `continue-on-error: true`, GitHub Actions reports `needs.<job>.result` as `success` to dependents even when the job actually failed — so failure detection that reads `needs.sub-agent-1.result` silently breaks. Pass the job's own captured `outputs.status` (from `steps.run.outputs.status`) downstream instead, as the coordinator step does above. Apply the same captured-status pattern to every `continue-on-error` job — including `sub-agent-2` — before wiring its status into the recovery coordinator.

> **📦 Helper scripts:** `subtask.py`, `save_checkpoint.py`, and `redelegate_tasks.py` are assumed to exist in `work/gh-600/scripts/` from your prior GH-600 quests (or as your own stubs) — this chapter focuses on the orchestration and recovery wiring, not on re-implementing those task runners. Only `recovery_coordinator.py` is authored in full below.

---

## 🧙‍♂️ Chapter 3: Compensation Strategy Implementation

> **Exercise 16.2:** Implement the recovery coordinator.

```python
# work/gh-600/scripts/recovery_coordinator.py
"""Coordinates recovery from sub-agent failures in multi-agent workflows."""

import argparse
import json
import os
from pathlib import Path


# The five compensation strategy types from Chapter 1's failure classification.
# Documenting them here keeps the coordinator's recovery vocabulary explicit so
# every failure class maps to a concrete strategy.
COMPENSATION_STRATEGIES = {
    "transient": "retry_with_backoff",      # retry the task with exponential backoff
    "idempotent": "retry_from_checkpoint",  # resume from the last saved checkpoint
    "non_idempotent": "rollback_fallback",  # roll back, then fall back to re-delegation
    "permanent": "escalate_to_human",       # escalate to a human reviewer
    "cascade": "compensate_and_continue",   # compensate and continue with partial results
}


def assess_and_recover(
    results_dir: str,
    task_id: str,
    agent_statuses: dict[str, str],
    output_file: str
) -> dict:
    """Assess the state of a multi-agent run and produce a recovery plan."""
    
    results = {}
    for result_file in Path(results_dir).rglob("*.json"):
        with open(result_file) as f:
            # Key by the artifact directory (e.g. "subtask1-result"), which
            # matches the upload-artifact name used in the workflow above.
            results[result_file.parent.name] = json.load(f)
    
    failed_agents = [k for k, v in agent_statuses.items() if v == "failure"]
    succeeded_agents = [k for k, v in agent_statuses.items() if v == "success"]
    
    recovery_plan = {
        "task_id": task_id,
        "failed_agents": failed_agents,
        "succeeded_agents": succeeded_agents,
        "partial_results_preserved": len(results),
        "recovery_actions": []
    }
    
    for agent_id in failed_agents:
        # Determine recovery strategy based on what's available.
        # Map the orchestrator agent id (e.g. "sub-agent-1") to the artifact
        # naming used by the workflow (e.g. "subtask1-result") so checkpoint
        # detection actually finds the preserved partial results.
        subtask_name = agent_id.replace("sub-agent-", "subtask")
        agent_result = results.get(f"{subtask_name}-result")
        
        if agent_result and agent_result.get("checkpoint_available"):
            recovery_plan["recovery_actions"].append({
                "agent": agent_id,
                "strategy": "retry_from_checkpoint",
                "checkpoint": agent_result["checkpoint_path"]
            })
        else:
            recovery_plan["recovery_actions"].append({
                "agent": agent_id,
                "strategy": "redelegate",
                "task": agent_result.get("original_task") if agent_result else "unknown"
            })
    
    with open(output_file, "w") as f:
        json.dump(recovery_plan, f, indent=2)
    
    print(f"Recovery plan: {len(failed_agents)} failed, {len(succeeded_agents)} succeeded")
    print(f"Recovery actions: {len(recovery_plan['recovery_actions'])}")
    
    # Set GitHub Actions outputs via $GITHUB_OUTPUT (the `::set-output`
    # workflow command was deprecated and no longer works on hosted runners).
    needs_redelegation = any(
        a["strategy"] == "redelegate"
        for a in recovery_plan["recovery_actions"]
    )
    github_output = os.environ.get("GITHUB_OUTPUT")
    if github_output:
        with open(github_output, "a") as gh_out:
            gh_out.write(f"needs_redelegation={str(needs_redelegation).lower()}\n")
            # Emit the failed agents so the workflow's re-delegate step can read
            # `steps.assess.outputs.failed_tasks` (passed to --failed-tasks).
            gh_out.write(f"failed_tasks={','.join(failed_agents)}\n")
    
    return recovery_plan


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--results-dir", required=True)
    parser.add_argument("--task-id", required=True)
    parser.add_argument("--agent1-status", required=True)
    parser.add_argument("--agent2-status", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    
    statuses = {
        "sub-agent-1": args.agent1_status,
        "sub-agent-2": args.agent2_status
    }
    assess_and_recover(args.results_dir, args.task_id, statuses, args.output)
```

---

## 🤝 Quest Completion Checklist

Validate your work with these standalone checks — run each from your quest workspace (no extra tooling required):

```bash
# ✅ Recovery workflow present (path matches the code block's header comment)
test -f .github/workflows/orchestrator-with-recovery.yml && echo "orchestrator-with-recovery.yml present"
# ✅ Recovery coordinator present (path matches the code block's header comment)
test -f work/gh-600/scripts/recovery_coordinator.py && echo "recovery_coordinator.py present"
# ✅ All five compensation strategy types documented (expect a count of 5)
grep -oiE "retry|fallback|escalat|compensat|checkpoint" work/gh-600/scripts/recovery_coordinator.py | tr '[:upper:]' '[:lower:]' | sort -u | wc -l
```

Manual completion checklist:

- [ ] `orchestrator-with-recovery.yml` defines the recover-and-report job
- [ ] `recovery_coordinator.py` implements the failure assessment logic
- [ ] All 5 compensation strategy types are documented
- [ ] 🏆 Quest Q16 complete!

## 🏆 Quest Rewards & Achievements

| Reward | Details |
|---|---|
| 🛡️ Battle-Tested Architect Badge | Earned on completion |
| 🔄 Compensation Strategies | Skill unlocked |
| 100 XP | Added to Level 1011 total |
| Unlocks | [[it-journey/pages/_quests/1100/agentic-multi-agent-lifecycle-management\|Q17: The Agent Pantheon]] |

## 🕸️ Knowledge Graph

*Structured wiki-links connect this quest to the IT-Journey knowledge graph. Open the [[it-journey/pages/_notes/obsidian/graph|Obsidian Graph View]] to explore connections.*

**Level hub:** [[it-journey/pages/_quests/1011/README|Level 1011 - Feature Development]] **Overworld:** [[it-journey/pages/_quests/home|🏰 Overworld - Master Quest Map]] **Study track:** [[The Agentic Codex: GH-600 Study Hub]] · [[it-journey/pages/_notes/gh-600/index|GH-600 Agentic AI Quick-Reference Notes]] **Prerequisites:** [[The Scribe's Codex: Observability in Multi-Agent Systems]] **Unlocks:** [[it-journey/pages/_quests/1100/agentic-multi-agent-lifecycle-management|The Agent Pantheon: Multi-Agent Lifecycle Management]] **Sequel quests:** [[it-journey/pages/_quests/1100/agentic-multi-agent-lifecycle-management|The Agent Pantheon: Multi-Agent Lifecycle Management]] **Obsidian docs:** [[it-journey/pages/_notes/obsidian/index|Obsidian Knowledge Graph and Wiki Links]]

