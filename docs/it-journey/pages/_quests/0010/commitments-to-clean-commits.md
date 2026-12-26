---
author: IT-Journey Team
categories:
- Development
- Git Best Practices
- IT Consulting
- Programming
- Project Management
comments: false
date: '2025-04-18T13:43:43.000Z'
description: 'Master commit hygiene the wizardly way: write atomic commits, craft
  clear conventional messages, dodge cursed habits, and tidy history with rebase.'
difficulty: 🟢 Easy
draft: false
estimated_time: 30-60 minutes
fmContentType: quest
keywords:
  primary:
  - clean commits
  - Git
  secondary:
  - GitHub
  - tutorial
  - version control
lastmod: '2026-12-18T00:00:00.000Z'
layout: quest
learning_style: hands-on
level: '0010'
permalink: /quests/0010/commitments-to-clean-commits/
preview: /images/previews/commitments-to-clean-commits.webp
primary_technology: clean commits
quest_series: Tools Collection
quest_type: main_quest
skill_focus: devops
source_file: pages/_quests/0010/commitments-to-clean-commits.md
source_repo: bamr87/it-journey
source_url: https://github.com/bamr87/it-journey/blob/main/pages/_quests/0010/commitments-to-clean-commits.md
tags:
- clean commits
- Git
- GitHub
- tutorial
- version control
title: 'Commit Hygiene: Crafting Clean, Atomic Commits'
---
**Ah, brave adventurer!** You've mastered the sacred art of branching and the scroll-writing ritual known as the Pull Request. Now, prepare thyself for the next enchanted trial:

* * * *

**📝 Commit Hygiene & the Magic of Tiny Spells (Chapter 2)**
============================================================

Welcome to the Hall of Git Commit Lore, where great developers are remembered not by the size of their changes, but by the clarity of their messages. Here, we embrace the **Tiny Spell Rule**: One spell per scroll. One change per commit.

* * * *

## 🎯 Quest Objectives

By the end of this quest you will be able to:

- [ ] **Make atomic commits**: one logical change in each
- [ ] **Write a commit message** in the `type: description` format, using `feat`, `fix`, `docs`, `refactor`, `test` or `chore`
- [ ] **Spot a commit smell** such as `update stuff` and replace it with a message that says what changed
- [ ] **Know when to reach for `git rebase -i`** to tidy a branch before publishing it

**🪄 The Rule of Atomicity**
----------------------------

A wise coder once said: "Don't mix your potions." Each commit should contain **one logical change**---no more, no less. Fixing a bug and tweaking the font? That's two commits, dear wizard.

### **🧠 Why care?**

-   Easy to track what broke (and who broke it 👀)

-   Easier reviews, easier rollbacks

-   Clean history = happy time-traveling with git blame

* * * *

**📦 Naming Your Spells (a.k.a. Commit Messages)**
--------------------------------------------------

Commits should read like commands from an ancient book. Short, imperative, and focused.

### **✨ The Format:**

```text
[type]: Brief, powerful description

Optional: Details for fellow wizards.
- Use bullet points
- Reference issues like Fixes #42
```

### **🧙‍♂️ Allowed Spell Types:**

-   feat: A dazzling new feature

-   fix: Bug exorcism

-   docs: Documentation enchantments

-   refactor: Code reweaving without changing behavior

-   test: Adding test shields

-   chore: Non-functional but necessary work (e.g., build updates, lint configs)

* * * *

**🧪 Example Commit Scrolls**
-----------------------------

```yaml
fix: Prevent unicorns from breaking login form

Login page now properly handles magical input.
- Added validation for glitter overflow
- Fixed edge case for rainbow passwords

Fixes #99
```
```yaml
feat: Summon dark mode theme toggle

- Adds crescent moon toggle in navbar
- Stores user preference in local storage
```
```bash
chore: Update potion dependencies to latest brew
```

* * * *

**🧹 Commit Smells (Avoid These Cursed Patterns)**
--------------------------------------------------

-   ❌ update stuff

-   ❌ more fixes lol

-   ❌ final version for real

-   ❌ temp pls ignore

These are scrolls written in the ancient language of confusion. Burn them.

* * * *

🎩 **Bonus Spell**: Use git rebase -i to rewrite messy commit history. Clean your spellbook before publishing it to the world.

* * * *

Now go forth and cast tiny, purposeful commits that will echo through the halls of version control! 🏰

Ready to open the next dusty tome? We'll be diving into **Changelogs & Documentation**, the sacred texts of any thriving code kingdom. Shall we?

## 🕸️ Knowledge Graph

*Structured wiki-links connect this quest to the IT-Journey knowledge graph. Open the [[it-journey/pages/_notes/obsidian/graph|Obsidian Graph View]] to explore connections.*

**Level hub:** [[it-journey/pages/_quests/0010/README|Level 0010 - Terminal Enhancement & Shell Mastery]] **Overworld:** [[it-journey/pages/_quests/home|🏰 Overworld - Master Quest Map]] **Obsidian docs:** [[it-journey/pages/_notes/obsidian/index|Obsidian Knowledge Graph and Wiki Links]]

