"""
Build orchestration: registry -> extract -> brain -> navigate -> synthesize ->
assemble -> index -> graph, with lifecycle hooks between stages.

`navigate` sits between extraction and synthesis because the navigation tree
is both an output (nav.yml, context/nav/, docs/browse/) and an input: cards
and facts describe a project's structure using the same sections the sidebar
shows, so the two can never drift.

`brain` comes before `navigate` so its notes get sidebar entries, and `graph`
comes last so it covers every note the build wrote.
"""

import re
from typing import Dict, Optional

from .ai import BaseProvider, get_provider, reset_budget
from .brain import generate as generate_brain
from .assembler import (
    build_apex, fleet_table, inject_auto_span, write_context_tree,
    write_site_index,
)
from .extractor import attach_nav_facts, extract_facts, load_docs_index
from .hooks import run_hooks
from .indexer import build_index, write_index
from .navigator import navigate
from .registry import Registry, load_registry, sync_kilocodeignore, sync_repos_txt
from .synthesizer import build_card
from . import screen
from .vault import build_graph, scan, write_graph

# The `enrichment:` line of a card's frontmatter (synthesizer.build_card).
_CARD_ENRICHMENT = re.compile(r"^enrichment: (\S+)$", re.M)


def build_all(ai_spec: str = "auto", registry: Optional[Registry] = None,
              run_stage_hooks: bool = True, sync: bool = True,
              update_readme: bool = True, update_site_index: bool = True,
              update_nav: bool = True) -> Dict:
    """Run the full pipeline; returns a summary dict."""
    registry = registry or load_registry()
    provider: Optional[BaseProvider] = get_provider(ai_spec)
    reset_budget()
    enrichment = f"ai:{provider.name}" if provider else "heuristic"

    def hooks(stage: str) -> None:
        if run_stage_hooks:
            run_hooks(stage, {"CONTEXT_ENRICHMENT": enrichment})

    hooks("pre_build")

    if sync:
        changed = sync_repos_txt(registry)
        print(f"[sync] repos.txt {'regenerated' if changed else 'up to date'}")
        changed = sync_kilocodeignore(registry)
        print(f"[sync] .kilocodeignore {'regenerated' if changed else 'up to date'}")

    docs_index = load_docs_index()
    facts_by_name = {
        project.name: extract_facts(project, docs_index=docs_index)
        for project in registry.active()
    }
    print(f"[extract] {len(facts_by_name)} projects "
          f"(corpus index: {'present' if docs_index else 'absent'})")
    hooks("post_extract")

    brain = generate_brain(registry, ai=provider)
    print(f"[brain] {brain['concepts']} concepts ({brain['stubs']} stubs), "
          f"{brain['projects']} project notes, {brain['ai_summaries']} AI summaries")
    hooks("post_brain")

    fleet_nav = navigate(registry, write_mkdocs=update_nav, write_browse=update_nav)
    for name, facts in facts_by_name.items():
        attach_nav_facts(facts, fleet_nav["projects"].get(name))
    print(f"[navigate] {fleet_nav['counts']['pages']} pages across "
          f"{fleet_nav['counts']['projects']} corpora"
          + (f" (+{len(fleet_nav['extras'])} unregistered)" if fleet_nav["extras"] else "")
          + ("" if update_nav else "; nav.yml/browse skipped"))
    hooks("post_navigate")

    findings = []   # injection screen hits, filled by build_card and build_apex
    cards = {name: build_card(facts, ai=provider, findings=findings)
             for name, facts in facts_by_name.items()}
    print(f"[synthesize] {len(cards)} cards ({enrichment})")
    # Cards that asked for AI but fell back to the heuristic essence (budget
    # exhausted or provider error); each card's frontmatter records it too.
    ai_skipped = sorted(name for name, card in cards.items()
                        if provider and "\nenrichment: heuristic\n" in card)
    if ai_skipped:
        print(f"[synthesize] {len(ai_skipped)} card(s) fell back to heuristic: "
              + ", ".join(ai_skipped))
    hooks("post_synthesize")

    apex_md = build_apex(registry, facts_by_name, ai=provider, findings=findings)
    quarantined = screen.quarantined(findings)
    if quarantined:
        print(f"[screen] quarantined: {', '.join(quarantined)}")
    write_context_tree(apex_md, cards, facts_by_name)
    if update_readme:
        span_changed = inject_auto_span(fleet_table(registry, facts_by_name))
        print(f"[assemble] README AUTO span {'updated' if span_changed else 'unchanged'}")
    if update_site_index:
        write_site_index(registry, facts_by_name)
    print("[assemble] context/ tree written")
    hooks("post_assemble")

    index = build_index(registry, facts_by_name, cards, apex_md, enrichment,
                        fleet_nav=fleet_nav)
    project_enrichment = {}
    for name, card in cards.items():
        found = _CARD_ENRICHMENT.search(card)
        project_enrichment[name] = found.group(1) if found else enrichment
    write_index(index, docs_index, fleet_nav=fleet_nav, quarantined=quarantined,
                project_enrichment=project_enrichment)
    print(f"[index] {len(index['terms'])} terms across {len(index['documents'])} documents")
    hooks("post_index")

    graph = build_graph(scan()[0])
    write_graph(graph)
    print(f"[graph] {graph['counts']['notes']} notes, {graph['counts']['edges']} edges, "
          f"{graph['counts']['unresolved']} unresolved targets")

    hooks("post_build")
    return {
        "projects": len(facts_by_name),
        "enrichment": enrichment,
        "quarantined": quarantined,
        "terms": len(index["terms"]),
        "nav_pages": fleet_nav["counts"]["pages"],
        "graph": graph["counts"],
        "ai_skipped": ai_skipped,
    }
