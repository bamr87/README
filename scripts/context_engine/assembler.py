"""
Apex assembly (L0 of the pyramid) and generated-surface injection.

Produces:
  - context/README.md      the consolidated README describing the fleet
  - README.md AUTO span    fleet table between AUTO:projects markers
  - docs/index.md          MkDocs site home mirrored from the apex
  - context/SCHEMA.md      schema for the generated context tree

The navigation surfaces (nav.yml, context/nav/, docs/browse/) are written by
navigator.py; this module only links to them.

Generated surfaces carry no timestamps so re-runs are diff-stable unless
the underlying facts changed.
"""

import json
from pathlib import Path
from typing import Dict, List, Optional

from . import ENGINE_VERSION, screen
from .ai import SYSTEM_PROMPT, AIError, BaseProvider, wrap_facts
from .ai_cache import CompletionCache, cache_key
from .config import (
    APEX_PATH, AUTO_BEGIN, AUTO_END, CONTEXT_DIR, GENERATED_NOTICE,
    ROOT_README_PATH, SITE_INDEX_PATH, page_stem,
)
from .registry import Registry

PYRAMID_DIAGRAM = """```
        ▲  L0  context/README.md   - consolidated README (apex)
       ▲▲  L1  context/cards/      - one distilled card per project
      ▲▲▲  L2  context/facts/      - structured facts (machine layer)
     ▲▲▲▲  L3  docs/               - aggregated markdown corpus (base)
    ─────  navigate: context/nav/ · nav.yml (site) · docs/browse/ (maps)
    ─────  query:    context/index/ · CLI `query` · MCP server (mcp/server.py)
```"""


def _short_summary(facts: Dict, limit: int = 110) -> str:
    identity = facts.get("identity") or {}
    text = (facts["project"].get("registry_description")
            or identity.get("summary") or "")
    text = " ".join(text.split())
    return text[: limit - 1] + "…" if len(text) > limit else text


def fleet_table(registry: Registry, facts_by_name: Dict[str, Dict],
                card_base: str = "context/cards/") -> str:
    """Fleet table used in both the apex and the root README AUTO span."""
    rows = [
        "| Project | Kind | Status | Docs | Sections | What it is |",
        "|---|---|---|---|---|---|",
    ]
    for project in registry.nav_ordered():
        facts = facts_by_name.get(project.name, {})
        corpus = facts.get("corpus") or {}
        navigation = facts.get("navigation") or {}
        card_link = f"{card_base}{project.name}.md"
        rows.append(
            f"| [{project.name}]({card_link}) "
            f"| {project.kind} | {project.status} "
            f"| {corpus.get('file_count', 0)} "
            f"| {navigation.get('sections', '—') if navigation.get('present') else '—'} "
            f"| {_short_summary(facts)} |"
        )
    return "\n".join(rows)


OVERVIEW_MAX_TOKENS = 400


def _fleet_overview(registry: Registry, facts_by_name: Dict[str, Dict],
                    ai: Optional[BaseProvider],
                    findings: Optional[List[Dict]] = None,
                    cache: Optional[CompletionCache] = None) -> str:
    hub = registry.hub or {}
    heuristic = " ".join(str(hub.get("description", "")).split()) or (
        "Consolidated context for the project fleet."
    )
    if ai is None and cache is None:
        return heuristic
    digest = {
        name: {
            "kind": facts["project"].get("kind"),
            "summary": _short_summary(facts, 160),
        }
        for name, facts in facts_by_name.items()
    }
    # The digest is upstream text too: screened before the prompt, and the
    # completion after it, exactly like a card's essence.
    hits = screen.screen_facts(digest)
    if hits:
        screen.report("apex", hits, findings)
        return heuristic
    prompt = (
        "Write a 2-3 sentence overview paragraph for the consolidated README "
        "of this project fleet - what the fleet collectively covers and how "
        "the pieces relate. Describe it in words, not statistics: use at most "
        "one number, written exactly as the facts give it, and never round it.\n\n"
        + wrap_facts(json.dumps(digest, indent=2, sort_keys=True))
    )
    key = cache_key(SYSTEM_PROMPT, prompt, OVERVIEW_MAX_TOKENS)
    cached = cache.lookup("apex", key, ai.identity if ai else None) if cache else None
    origin = "cached " if cached else ""
    if cached:
        completion = cached["text"]
    elif ai is None:
        return heuristic
    else:
        try:
            completion = ai.complete(prompt, max_tokens=OVERVIEW_MAX_TOKENS).strip()
        except AIError as exc:
            print(f"[assembler] AI fleet overview failed, using registry text: {exc}")
            return heuristic
    hits = [(f"{origin}ai overview", label) for label in screen.screen_text(completion)]
    if hits:
        screen.report("apex", hits, findings)
        return heuristic
    problem = screen.completion_problem(completion, screen.source_text(digest))
    if problem:
        print(f"[screen] apex: {origin}AI overview rejected ({problem}), using registry text")
        return heuristic
    unsupported = screen.unsupported_numbers(completion, digest)
    if unsupported:
        print(f"[screen] apex: {origin}AI overview states {', '.join(unsupported)}, "
              "which the facts do not carry; using registry text")
        return heuristic
    overview = screen.one_paragraph(completion)
    if cache is not None and not cached and ai is not None:
        cache.store("apex", key, overview, ai.name, ai.model_label)
    return overview


def build_apex(registry: Registry, facts_by_name: Dict[str, Dict],
               ai: Optional[BaseProvider] = None,
               findings: Optional[List[Dict]] = None,
               cache: Optional[CompletionCache] = None) -> str:
    hub = registry.hub or {}
    overview = _fleet_overview(registry, facts_by_name, ai, findings, cache)
    lines: List[str] = [
        "---",
        'title: "bamr87 - consolidated README"',
        "category: apex",
        "generated: true",
        f"generated_by: context_engine {ENGINE_VERSION}",
        "---",
        GENERATED_NOTICE,
        "",
        f"# {hub.get('name', 'bamr87')} - consolidated README",
        "",
        f"> {overview}",
        "",
        f"Hub: [{hub.get('repo', 'bamr87/bamr87')}]({hub.get('url', 'https://github.com/bamr87/bamr87')})"
        " · This page is the apex of a context pyramid regenerated by"
        " `python3 -m scripts.context_engine build`.",
        "",
        PYRAMID_DIAGRAM,
        "",
        "## The fleet",
        "",
        fleet_table(registry, facts_by_name, card_base="cards/"),
        "",
    ]
    for project in registry.nav_ordered():
        facts = facts_by_name.get(project.name, {})
        identity = facts.get("identity") or {}
        corpus = facts.get("corpus") or {}
        lines += [
            f"### {identity.get('title') or project.name}",
            "",
            _short_summary(facts, 400) or "(no summary yet)",
            "",
            f"- Repository: [{project.repo}]({project.url})"
            + (f" (branch `{project.branch}`)" if project.branch else ""),
            f"- Card: [context/cards/{project.name}.md](cards/{project.name}.md)"
            f" · Facts: [context/facts/{project.name}.json](facts/{project.name}.json)",
            f"- Corpus: [`docs/{project.name}/`](../docs/{project.name}/)"
            f" ({corpus.get('file_count', 0)} documents)",
        ]
        navigation = facts.get("navigation") or {}
        if navigation.get("present"):
            lines.append(
                f"- Navigation: [tree](nav/{project.name}.json) ·"
                f" [content map](../docs/browse/{page_stem(project.name)}.md) —"
                f" {navigation['pages']} pages in {navigation['sections']} sections")
        topics = (facts.get("project") or {}).get("topics") or project.topics
        if topics:
            lines.append(f"- Topics: {', '.join(topics)}")
        lines.append("")

    lines += [
        "## Query this context",
        "",
        "```bash",
        "python3 -m scripts.context_engine query <terms>    # which project (cards)",
        "python3 -m scripts.context_engine query <terms> --scope corpus --project <project>"
        "   # which section answers",
        "python3 -m scripts.context_engine card <project>   # print a card",
        "python3 -m scripts.context_engine nav <project>    # navigation tree",
        "python3 -m scripts.context_engine status           # freshness manifest",
        "```",
        "",
        "AI clients connect through the read-only MCP server (`mcp/server.py`, registered in"
        " `.mcp.json`). Find a project with `list_projects` or `search_context`; read it with"
        " `get_project`, `get_nav` and `get_doc`; follow links with `get_note` and"
        " `get_neighbours`; ask who already built something with `find_features`; check"
        " currency with `context_status`, `get_hot` and `vault_lint`. `get_readme` returns"
        " this page and `get_schema` a directory's structure contract.",
        "",
    ]
    return "\n".join(lines)


def inject_auto_span(table_md: str, readme_path: Path = ROOT_README_PATH) -> bool:
    """Regenerate the AUTO:projects span in the root README. True if changed."""
    text = readme_path.read_text(encoding="utf-8")
    begin = text.find(AUTO_BEGIN)
    end = text.find(AUTO_END)
    if begin == -1 or end == -1 or end < begin:
        raise ValueError(
            f"{readme_path.name} is missing the {AUTO_BEGIN} / {AUTO_END} markers"
        )
    updated = (
        text[: begin + len(AUTO_BEGIN)]
        + "\n" + GENERATED_NOTICE + "\n" + table_md + "\n"
        + text[end:]
    )
    if updated == text:
        return False
    readme_path.write_text(updated, encoding="utf-8")
    return True


def build_site_index(registry: Registry, facts_by_name: Dict[str, Dict]) -> str:
    """docs/index.md - the MkDocs site home, mirrored from the apex."""
    lines: List[str] = [
        "---",
        "title: Documentation Home",
        "description: Consolidated documentation for the bamr87 project fleet",
        "generated: true",
        "---",
        GENERATED_NOTICE,
        "",
        "# bamr87 documentation",
        "",
        "Aggregated, continuously refreshed documentation for every project in the"
        " [bamr87](https://github.com/bamr87) fleet. This page is generated from"
        " the fleet registry by the README context engine.",
        "",
        "The left sidebar mirrors each corpus's own folder hierarchy — see the"
        " [content map](browse/index.md) to browse any project in full.",
        "",
        "To see how it all connects, open the [Second Brain](brain/index.md): the"
        " [graph](brain/graph.md), [concepts that span repositories](brain/index.md#concepts)"
        " and [what changed lately](brain/hot.md). Press `Ctrl+O` anywhere to jump to a note.",
        "",
        "## Documentation by project",
        "",
    ]
    for project in registry.nav_ordered():
        facts = facts_by_name.get(project.name, {})
        identity = facts.get("identity") or {}
        corpus = facts.get("corpus") or {}
        navigation = facts.get("navigation") or {}
        # Prefer the navigator's landing page: it is the page the site actually
        # builds (MkDocs drops a README.md shadowed by a sibling index.md).
        target = navigation.get("index") or (
            f"{project.name}/{identity.get('readme', '')}".rstrip("/"))
        detail = f"*({corpus.get('file_count', 0)} documents"
        if navigation.get("present"):
            detail += f", {navigation['sections']} sections"
        detail += ")*"
        lines += [
            f"### [{identity.get('title') or project.name}]({target})",
            "",
            (_short_summary(facts, 240) or "(no summary yet)") + " " + detail,
            "",
        ]
        if navigation.get("present"):
            lines += [f"[Content map](browse/{page_stem(project.name)}.md)", ""]
    lines += [
        "---",
        "",
        "## Browse and reports",
        "",
        "- [Content map — every corpus, section by section](browse/index.md)",
        "- [Quality and analysis results](results/index.md)",
        "",
    ]
    return "\n".join(lines)


def build_context_schema() -> str:
    """SCHEMA.md for the generated context tree."""
    return "\n".join([
        "---",
        'schema: "0.1"',
        "coverage: full",
        "---",
        GENERATED_NOTICE,
        "",
        "# SCHEMA - context",
        "",
        "> The context pyramid: generated distillation of the fleet's docs,",
        "> regenerated by `python3 -m scripts.context_engine build`.",
        "",
        "## Structure",
        "",
        "| entry | kind | purpose | rules |",
        "|---|---|---|---|",
        "| `README.md` | file | L0 apex - the consolidated fleet README | generated |",
        "| `SCHEMA.md` | file | This file | generated |",
        "| `cards/` | dir | L1 - one distilled card per project | generated |",
        "| `facts/` | dir | L2 - structured facts per project | generated |",
        "| `nav/` | dir | Navigation trees per corpus + the fleet manifest | generated |",
        "| `index/` | dir | Query layer - context_index.json + manifest.json | generated |",
        "| `reports/` | dir | Analysis reports - fleet documentation health and the fleet documentation review | generated |",
        "| `sources/` | dir | Source manifests, one per surveyed repository | generated |",
        "| `enrich/` | dir | Model output kept under the hash of its input: `distill.json` holds card essences and the apex overview (ADR 0005) | generated |",
        "| `vault/` | dir | The note graph, crawl manifest, change log and cached AI summaries | generated |",
        "",
        "## Forbidden",
        "",
        "- No hand edits anywhere under context/ - change the registry, the",
        "  corpus, or the engine and rebuild.",
        "",
    ])


def write_context_tree(apex_md: str, cards: Dict[str, str],
                       facts_by_name: Dict[str, Dict]) -> None:
    """Write the apex, schema, cards, and facts into context/."""
    from .config import CARDS_DIR, FACTS_DIR

    CONTEXT_DIR.mkdir(exist_ok=True)
    CARDS_DIR.mkdir(exist_ok=True)
    FACTS_DIR.mkdir(exist_ok=True)
    APEX_PATH.write_text(apex_md, encoding="utf-8")
    (CONTEXT_DIR / "SCHEMA.md").write_text(build_context_schema(), encoding="utf-8")
    for name, card_md in cards.items():
        (CARDS_DIR / f"{name}.md").write_text(card_md, encoding="utf-8")
    for name, facts in facts_by_name.items():
        (FACTS_DIR / f"{name}.json").write_text(
            json.dumps(facts, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    # Drop artifacts for projects no longer in the registry.
    keep_cards = {f"{name}.md" for name in cards}
    keep_facts = {f"{name}.json" for name in facts_by_name}
    for stale in CARDS_DIR.glob("*.md"):
        if stale.name not in keep_cards:
            stale.unlink()
    for stale in FACTS_DIR.glob("*.json"):
        if stale.name not in keep_facts:
            stale.unlink()


def write_site_index(registry: Registry, facts_by_name: Dict[str, Dict],
                     path: Path = SITE_INDEX_PATH) -> None:
    path.write_text(build_site_index(registry, facts_by_name), encoding="utf-8")
