"""
Build orchestration: registry -> extract -> brain -> navigate -> synthesize ->
assemble -> index -> graph, with lifecycle hooks between stages.

`navigate` sits between extraction and synthesis because the navigation tree
is both an output (nav.yml, context/nav/, docs/browse/) and an input: cards
and facts describe a project's structure using the same sections the sidebar
shows, so the two can never drift.

`brain` comes before `navigate` so its notes get sidebar entries, and `graph`
comes last so it covers every note the build wrote.

One page store (pages.py) holds docs/ for the whole build. It is refreshed
before each stage that reads it, so a stage sees what the stages and hooks
before it wrote, and a page that did not change is read and parsed once.

`chunk` comes after `assemble`: it cuts the corpus into sections and writes
the section index (`.cache/knowledge.db`, never committed), whose
fingerprint the manifest then records.

Model-written prose comes from the completion cache (ai_cache.py) whenever
its input is unchanged, so the build-wide `enrichment` the index and the
manifest record describes the cards as written, not the provider of this
run: a keyless rebuild reproduces a keyed one.
"""

import re
from typing import Dict, Optional

from .ai import BaseProvider, get_provider, reset_budget, usage
from .ai_cache import CompletionCache
from .brain import generate as generate_brain
from .assembler import (
    build_apex, fleet_table, inject_auto_span, write_context_tree,
    write_site_index,
)
from .extractor import attach_nav_facts, extract_facts
from .hooks import run_hooks
from .indexer import build_index, write_index
from .navigator import navigate
from .pages import PageStore
from .registry import Registry, load_registry, sync_kilocodeignore, sync_repos_txt
from .synthesizer import build_card
from . import config, screen
from . import sections as section_index
from .chunk import chunk_corpus, crawled_commits
from .vault import build_graph, scan, write_graph

# The `enrichment:` line of a card's frontmatter (synthesizer.build_card).
_CARD_ENRICHMENT = re.compile(r"^enrichment: (\S+)$", re.M)


def _content_enrichment(project_enrichment: Dict[str, str]) -> str:
    """How the cards are written: `heuristic`, the one `ai:<provider>`, or `ai:mixed`."""
    providers = sorted({value for value in project_enrichment.values()
                        if value.startswith("ai:")})
    if not providers:
        return "heuristic"
    return providers[0] if len(providers) == 1 else "ai:mixed"


def _index_sections(registry: Registry, store: PageStore) -> Dict:
    """Chunk the corpus and write the section index; what the manifest records."""
    path = config.KNOWLEDGE_DB_PATH
    found = chunk_corpus(store, registry, crawled_commits(config.COLLECT_MANIFEST_PATH))
    try:
        summary = section_index.build(found, registry.processing.chunk, path)
    except section_index.SectionsUnavailable as exc:
        print(f"[sections] skipped: {exc}")
        return {"present": False}
    size = path.stat().st_size / 1_000_000
    print(f"[sections] {summary['sections']} sections of {summary['pages']} pages "
          f"-> {path.relative_to(path.parents[1])} ({size:.0f} MB)")
    return summary


def build_all(ai_spec: str = "auto", registry: Optional[Registry] = None,
              run_stage_hooks: bool = True, sync: bool = True,
              update_readme: bool = True, update_site_index: bool = True,
              update_nav: bool = True) -> Dict:
    """Run the full pipeline; returns a summary dict."""
    registry = registry or load_registry()
    provider: Optional[BaseProvider] = get_provider(ai_spec)
    if provider is not None:
        provider.prepare()      # fail before spending anything when it cannot serve
    reset_budget(provider.default_deadline_s if provider else None)
    enrichment = f"ai:{provider.name}" if provider else "heuristic"
    cache = CompletionCache()

    def hooks(stage: str) -> None:
        if run_stage_hooks:
            run_hooks(stage, {"CONTEXT_ENRICHMENT": enrichment})

    hooks("pre_build")

    if sync:
        changed = sync_repos_txt(registry)
        print(f"[sync] repos.txt {'regenerated' if changed else 'up to date'}")
        changed = sync_kilocodeignore(registry)
        print(f"[sync] .kilocodeignore {'regenerated' if changed else 'up to date'}")

    store = PageStore()
    facts_by_name = {project.name: extract_facts(project, store=store)
                     for project in registry.active()}
    corpus = {
        "pages": sum((f.get("rollups") or {}).get("indexed_documents", 0)
                     for f in facts_by_name.values()),
        "words": sum((f.get("rollups") or {}).get("total_words", 0)
                     for f in facts_by_name.values()),
    }
    print(f"[extract] {len(facts_by_name)} projects, "
          f"{corpus['pages']} pages, {corpus['words']} words")
    hooks("post_extract")

    brain = generate_brain(registry, ai=provider, store=store)   # refreshes it first
    print(f"[brain] {brain['concepts']} concepts ({brain['stubs']} stubs), "
          f"{brain['projects']} project notes, {brain['ai_summaries']} AI summaries")
    hooks("post_brain")

    store.refresh()
    fleet_nav = navigate(registry, write_mkdocs=update_nav, write_browse=update_nav,
                         store=store)
    for name, facts in facts_by_name.items():
        attach_nav_facts(facts, fleet_nav["projects"].get(name))
    print(f"[navigate] {fleet_nav['counts']['pages']} pages across "
          f"{fleet_nav['counts']['projects']} corpora"
          + (f" (+{len(fleet_nav['extras'])} unregistered)" if fleet_nav["extras"] else "")
          + ("" if update_nav else "; nav.yml/browse skipped"))
    hooks("post_navigate")

    findings = []   # injection screen hits, filled by build_card and build_apex
    cards = {name: build_card(facts, ai=provider, findings=findings, cache=cache)
             for name, facts in facts_by_name.items()}
    project_enrichment = {}
    for name, card in cards.items():
        found = _CARD_ENRICHMENT.search(card)
        project_enrichment[name] = found.group(1) if found else "heuristic"
    written = _content_enrichment(project_enrichment)
    print(f"[synthesize] {len(cards)} cards ({written}; {cache.hits} from the cache"
          + (f", {cache.stored} written by {enrichment})" if provider else ")"))
    # Cards that asked for AI but fell back to the heuristic essence (budget
    # exhausted or provider error); each card's frontmatter records it too.
    ai_skipped = sorted(name for name, card in cards.items()
                        if provider and "\nenrichment: heuristic\n" in card)
    if ai_skipped:
        print(f"[synthesize] {len(ai_skipped)} card(s) fell back to heuristic: "
              + ", ".join(ai_skipped))
    hooks("post_synthesize")

    apex_md = build_apex(registry, facts_by_name, ai=provider, findings=findings, cache=cache)
    if provider is not None and cache.save():
        print(f"[cache] {cache.path.relative_to(cache.path.parents[2])} updated")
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

    store.refresh()
    sections = _index_sections(registry, store)
    hooks("post_chunk")

    index = build_index(registry, facts_by_name, cards, apex_md, written,
                        fleet_nav=fleet_nav)
    write_index(index, corpus=corpus, fleet_nav=fleet_nav, quarantined=quarantined,
                project_enrichment=project_enrichment, sections=sections)
    print(f"[index] {len(index['terms'])} terms across {len(index['documents'])} documents")
    hooks("post_index")

    store.refresh()
    graph = build_graph(scan(store=store)[0])
    write_graph(graph)
    print(f"[graph] {graph['counts']['notes']} notes, {graph['counts']['edges']} edges, "
          f"{graph['counts']['unresolved']} unresolved targets")
    print(f"[pages] {len(store)} pages, {store.reads} file reads "
          f"(each page once, plus the ones this build wrote)")

    for identity, row in usage().items():
        print(f"[ai] {identity}: {row['calls']} call(s), {row['tokens_in']} tokens in, "
              f"{row['tokens_out']} out"
              + (", $0 metered (local model)" if identity.startswith("local:") else ""))

    hooks("post_build")
    return {
        "projects": len(facts_by_name),
        "enrichment": written,
        "provider": enrichment,
        "quarantined": quarantined,
        "terms": len(index["terms"]),
        "nav_pages": fleet_nav["counts"]["pages"],
        "graph": graph["counts"],
        "ai_skipped": ai_skipped,
    }
