---
author: IT-Journey Team
categories:
- Quests
- Terminal
- Bashcrawl
date: '2026-05-22T00:00:00.000Z'
description: Master environment variables in Bashcrawl's Vault using export, echo
  $VAR, and env. Solve the goblet puzzle in the stronghold and survive a ghost encounter.
difficulty: 🟡 Medium
draft: false
estimated_time: 25-30 minutes
excerpt: Set, export, and inspect environment variables to solve the vault goblet
  puzzle, survive the ghost, and claim the key fragment.
fmContentType: quest
keywords:
  primary:
  - bash export command
  - environment variables linux
  - echo variable bash
  - env command
  secondary:
  - bashcrawl vault
  - shell environment
  - bash scripting variables
lastmod: '2026-05-23T02:30:23.000Z'
layout: quest
learning_style: hands-on
level: '0000'
permalink: /quests/0000/vault/
prerequisites:
- Complete the Cellar side-quest
primary_technology: bash
quest_arc: Terminal Mastery Arc
quest_dependencies:
  recommended_quests: []
  required_quests:
  - /quests/0000/cellar/
  - /quests/0000/bashcrawl/
  unlocks_quests:
  - /quests/0000/rift/
quest_line: Foundation Path
quest_series: Bashcrawl Adventure Path
quest_type: side_quest
redirect_from:
- /quests/0000/side-quests/vault/
rewards:
- Vault Key Fragment
- Environment variables mastery
skill_focus: fullstack
source_file: pages/_quests/0000/bashcrawl/vault.md
source_repo: bamr87/it-journey
source_url: https://github.com/bamr87/it-journey/blob/main/pages/_quests/0000/bashcrawl/vault.md
tags:
- bashcrawl
- terminal
- bash
- environment-variables
- export
- '0000'
title: 'Bashcrawl Vault: Environment Variables and the Goblet Puzzle'
validation_criteria:
- Set a variable and access it with $VAR
- Export a variable and verify with env
- Solve the goblet puzzle using export
- Survive the ghost encounter using the correct environment variable
- Collect the vault key fragment
---
*Behind a heavy iron door, the Vault holds the dungeon's most closely guarded secrets — not gold and jewels, but the invisible variables that shape every shell. Set them correctly, or the ghost devours you.*

## 🕹️ Play This Chamber

This page is your **walkthrough and strategy guide** — play right here in the browser, then follow the steps below.

{% include bashcrawl-terminal.html room="Vault" %}

## 🎯 Quest Objectives

- [ ] Set and read shell variables with `=` and `$VAR`
- [ ] Export a variable with `export` so child processes see it
- [ ] Use `env` and `printenv` to inspect the shell environment
- [ ] Solve the goblet puzzle in the stronghold
- [ ] Survive the ghost encounter in the lab
- [ ] Collect the vault key fragment

## 🗺️ Quest Prerequisites

- [Cellar side-quest](/quests/0000/side-quests/cellar/) complete
- Emerald amulet in inventory

## ⚡ Command Cheatsheet

| Command | What It Does |
|---------|-------------|
| `VAR=value` | Set a shell variable (local to current shell) |
| `export VAR=value` | Set and export to child processes |
| `echo $VAR` | Print a variable's value |
| `env` | Show all exported environment variables |
| `printenv VAR` | Print a specific env variable |
| `unset VAR` | Remove a variable |
| `export -p` | List all exports in a reusable format |

### Local vs Exported Variables

```bash
# Local — child scripts cannot see this:
SECRET=password

# Exported — child scripts and subshells inherit it:
export SECRET=password

# Verify inheritance:
export GREETING="Hello Dungeon"
bash -c 'echo $GREETING'   # prints: Hello Dungeon
```

## 🗺️ Walkthrough

### Step 1 — Enter the vault and read the stronghold scroll

```bash
cd .VAULT          # The vault may be hidden — use ls -a
ls -F
# stronghold/  nursery/  lab/  vault_scroll

cat vault_scroll
```

The scroll explains that each sub-area requires a specific environment variable to be set correctly.

### Step 2 — Stronghold: solve the goblet puzzle

```bash
cd stronghold
ls -F
# goblet*  inscription

cat inscription
# "The goblet demands the colour of magic. Set MAGIC_COLOR before running ./goblet."

export MAGIC_COLOR="purple"
./goblet
# The goblet glows purple. Correct!
# Vault door unlocked.
```

Different game sessions may demand different values. Read the inscription carefully.

### Step 3 — Nursery: learn about local variables

```bash
cd ../nursery
ls
# seeds  growth_chart  care_notes

cat care_notes
# "PLANT_NAME must be set to continue growing."

export PLANT_NAME="moonflower"
cat growth_chart
```

The nursery teaches that variables can store any string — command output, paths, names.

### Step 4 — Lab: the ghost encounter

```bash
cd ../lab
ls -a
# ghost*  .formula  beakers/

cat .formula
# "To banish the ghost: set GHOST_BANISH to the name found in the beakers."

ls beakers/
cat beakers/vial_7
# Value: "iron_salt"

export GHOST_BANISH="iron_salt"
./ghost
# Ghost banished! The lab is safe.
```

> If `GHOST_BANISH` is not set or wrong, `./ghost` reduces your HP substantially.

### Step 5 — Verify your environment

```bash
env | grep -E "MAGIC_COLOR|GHOST_BANISH|PLANT_NAME"
# MAGIC_COLOR=purple
# GHOST_BANISH=iron_salt
# PLANT_NAME=moonflower
```

### Step 6 — Collect the vault key fragment

```bash
cd ..
ls -F
# vault_key_fragment

cat vault_key_fragment
inventory
# vault key fragment ✓
```

## 💡 Common Pitfalls

| Problem | Cause | Fix |
|---------|-------|-----|
| `$VAR` prints empty | Variable not exported | Use `export VAR=value` |
| Ghost still attacks | Wrong value in `GHOST_BANISH` | Re-read `.formula` and beaker vial |
| `env` shows nothing | Non-exported variable | Use `export` or check with `set | grep VAR` |
| `./goblet` says "wrong" | Case mismatch | Variable values are case-sensitive |

## ✅ Validation

- [ ] You understand the difference between local and exported variables
- [ ] You ran `env` and found your variables in the output
- [ ] The goblet puzzle is solved
- [ ] The ghost is banished
- [ ] The vault key fragment is in your inventory

## ➡️ Next Steps

- **Complete other branches** → [Hidden Chapel](/quests/0000/side-quests/hidden-chapel/) · [Scrap](/quests/0000/side-quests/scrap/)
- **Enter the final gauntlet** → [The Rift](/quests/0000/side-quests/rift/)
- **Back to hub** → [[it-journey/pages/_quests/0000/bashcrawl|Bashcrawl Hub]]

---

{% include bashcrawl-play-local.html %}

## 📚 External Resources

Continue your terminal adventure with these resources:

- [Bashcrawl Web Demo](https://bamr87.github.io/bashcrawl/) — Play in your browser, no installation required
- [Bashcrawl on GitHub](https://github.com/bamr87/bashcrawl) — Source code, setup, and open contributions
- [GNU Bash Manual — Environment](https://www.gnu.org/software/bash/manual/bash.html#Environment) — Variables and the shell realm
- [[it-journey/pages/_quests/0000/bashcrawl|IT-Journey Bashcrawl Hub]] — Full quest series and walkthroughs
- [Linux Environment Variables](https://www.digitalocean.com/community/tutorials/how-to-read-and-set-environmental-and-shell-variables-on-linux) — Master the realm of variables

---

*The ghost dissolves. Variables mastered. The vault yields its secrets.* 🔒

## 🕸️ Knowledge Graph

*Structured wiki-links connect this quest to the IT-Journey knowledge graph. Open the [[it-journey/pages/_notes/obsidian/graph|Obsidian Graph View]] to explore connections.*

**Level hub:** [[it-journey/pages/_quests/0000/README|Level 0000 - Foundation & Init World]] **Overworld:** [[it-journey/pages/_quests/home|🏰 Overworld - Master Quest Map]] **Prerequisites:** [[it-journey/pages/_quests/0000/bashcrawl/cellar|Bashcrawl Cellar: File Types, Aliases, and Emerald Amulet]] · [[it-journey/pages/_quests/0000/bashcrawl|Bashcrawl Quest: Terminal Adventure RPG]] **Unlocks:** [[it-journey/pages/_quests/0000/bashcrawl/rift|Bashcrawl Rift: Pipes, Redirection, and the Final Boss]] **Sequel quests:** [[it-journey/pages/_quests/0000/bashcrawl/rift|Bashcrawl Rift: Pipes, Redirection, and the Final Boss]] **Obsidian docs:** [[it-journey/pages/_notes/obsidian/index|Obsidian Knowledge Graph and Wiki Links]]

