"""
Card synthesis (L1 of the pyramid).

Turns a project's fact sheet into a human-readable card. The baseline is
fully heuristic; when an AI provider is supplied, a single enrichment call
distills the facts into an "essence" paragraph (failures fall back to the
heuristic text so builds never depend on an API).

The facts are untrusted upstream text, so the injection screen (screen.py)
sits on both sides of that call: facts that trip it never reach a prompt,
and a completion that trips it, or breaks the output contract, is dropped.

With a completion cache (ai_cache.py), an essence is kept under the hash of
its prompt: a build whose facts did not move reuses it, with or without a
provider, and the cached text passes the same screen as a fresh one.
"""

import json
from typing import Dict, List, Optional

from . import ENGINE_VERSION, screen
from .ai import SYSTEM_PROMPT, AIError, BaseProvider, wrap_facts
from .ai_cache import CompletionCache, cache_key

ESSENCE_MAX_TOKENS = 400


def _heuristic_essence(facts: Dict) -> str:
    project = facts["project"]
    identity = facts.get("identity") or {}
    parts: List[str] = []
    if project.get("registry_description"):
        parts.append(project["registry_description"].rstrip("."))
    summary = identity.get("summary", "")
    if summary and summary[:60].lower() not in (parts[0][:60].lower() if parts else ""):
        parts.append(summary.rstrip("."))
    return (". ".join(parts) + ".") if parts else f"{project['name']} - no summary available yet."


def _essence_prompt(facts: Dict) -> str:
    return (
        "Write a 2-3 sentence essence paragraph for this project's card in the "
        "fleet's consolidated README. State what the project is, what it "
        "contains, and why someone would open it. Describe it in words, not "
        "statistics: use at most one number, written exactly as the facts give "
        "it, and never round a number or qualify it with 'over' or 'about'.\n\n"
        + wrap_facts(json.dumps(facts, indent=2, sort_keys=True)[:6000])
    )


def _ai_essence(facts: Dict, ai: BaseProvider) -> str:
    return ai.complete(_essence_prompt(facts), max_tokens=ESSENCE_MAX_TOKENS).strip()


def build_card(facts: Dict, ai: Optional[BaseProvider] = None,
               findings: Optional[List[Dict]] = None,
               cache: Optional[CompletionCache] = None) -> str:
    """
    Render one project card as markdown with a frontmatter contract.

    `findings`, when given, collects the injection screen's hits for the
    build (subject, field, label). `cache`, when given, supplies an essence
    written earlier for the same facts and keeps a fresh one.
    """
    project = facts["project"]
    identity = facts.get("identity") or {}
    corpus = facts.get("corpus") or {}
    signals = facts.get("signals") or {}
    rollups = facts.get("rollups") or {}
    name = project["name"]

    enrichment = "heuristic"
    enrichment_model = ""
    essence = _heuristic_essence(facts)
    hits = screen.screen_facts(facts)
    if hits:
        enrichment = "quarantined"      # the facts never reach a prompt
    elif ai is not None or cache is not None:
        item = f"card:{name}"
        key = cache_key(SYSTEM_PROMPT, _essence_prompt(facts), ESSENCE_MAX_TOKENS)
        cached = cache.lookup(item, key, ai.identity if ai else None) if cache else None
        completion, origin = None, ("cached " if cached else "")
        if cached:
            completion, provider, model = cached["text"], cached["provider"], cached["model"]
        elif ai is not None:
            try:
                completion = _ai_essence(facts, ai)
            except AIError as exc:
                print(f"[synthesizer] AI enrichment failed for {name}, "
                      f"using heuristic essence: {exc}")
            provider, model = ai.name, ai.model_label
        if completion is not None:
            hits = [(f"{origin}ai essence", label) for label in screen.screen_text(completion)]
            problem = screen.completion_problem(completion, screen.source_text(facts))
            if hits:
                enrichment = "quarantined"
            elif problem:
                print(f"[screen] {name}: {origin}AI essence rejected ({problem}), "
                      "using heuristic essence")
            elif screen.unsupported_numbers(completion, facts):
                print(f"[screen] {name}: {origin}AI essence states "
                      f"{', '.join(screen.unsupported_numbers(completion, facts))}, "
                      "which the facts do not carry; using heuristic essence")
            else:
                essence = screen.one_paragraph(completion)
                enrichment, enrichment_model = f"ai:{provider}", model
                if cache is not None and not cached:
                    cache.store(item, key, essence, provider, model)
    screen.report(name, hits, findings)

    tags = sorted(set(project.get("topics") or []) | set(rollups.get("top_tags") or []))[:12]
    title = identity.get("title") or name

    lines: List[str] = [
        "---",
        f"title: {json.dumps(title)}",
        f"repo: {project['repo']}",
        "category: project-card",
        f"kind: {project.get('kind', 'project')}",
        f"status: {project.get('status', 'active')}",
        "generated: true",
        f"generated_by: context_engine {ENGINE_VERSION}",
        f"enrichment: {enrichment}",
        *([f"enrichment_model: {enrichment_model}"] if enrichment_model else []),
        f"source_fingerprint: {corpus.get('fingerprint', 'n/a')}",
        "tags:",
        *[f"  - {tag}" for tag in tags],
        "---",
        "",
        f"# {title}",
        "",
        f"> {essence}",
        "",
        "| | |",
        "|---|---|",
        f"| Repository | [{project['repo']}]({project['url']}) |",
        f"| Kind | {project.get('kind', 'project')} |",
        f"| Status | {project.get('status', 'active')} |",
        f"| Branch | {project.get('branch') or 'default'} |",
        f"| Corpus | `{corpus.get('path', '')}` - {corpus.get('file_count', 0)} docs |",
        f"| External | {'yes' if project.get('external') else 'no'} |",
        "",
    ]

    signal_labels = {
        "has_schema_md": "carries its own SCHEMA.md pyramid",
        "has_claude_md": "has CLAUDE.md agent guidance",
        "has_agents_md": "has AGENTS.md operating manual",
        "has_contributing": "has a contribution guide",
        "has_changelog": "keeps a changelog",
        "has_security_policy": "has a security policy",
    }
    active_signals = [label for key, label in signal_labels.items() if signals.get(key)]
    lines += ["## Signals", ""]
    if active_signals:
        lines += [f"- {label}" for label in active_signals]
    else:
        lines.append("- no governance signal files detected in the corpus")
    if rollups:
        words = rollups.get("total_words")
        if words:
            lines.append(f"- ~{words:,} words across {rollups.get('indexed_documents', 0)} indexed documents")
        languages = rollups.get("code_languages") or []
        if languages:
            lines.append(f"- code samples in: {', '.join(languages)}")
    lines.append("")

    navigation = facts.get("navigation") or {}
    if navigation.get("present"):
        lines += ["## Navigation", ""]
        lines.append(
            f"{navigation['pages']} published pages in "
            f"{navigation['sections']} sections "
            f"(max depth {navigation['max_depth']}) — "
            f"[browse the full map](../../{navigation['browse']}) · "
            f"[tree as JSON](../nav/{name}.json)")
        lines.append("")
        for section in navigation.get("top_sections") or []:
            lines.append(f"- **{section['title']}** ({section['pages']} pages)")
        lines.append("")
    else:
        top_dirs = (facts.get("structure") or {}).get("top_dirs") or []
        if top_dirs:
            lines += ["## Structure", ""]
            lines += [f"- `{d['name']}/` ({d['doc_count']} docs)" for d in top_dirs[:8]]
            lines.append("")

    key_docs = facts.get("key_docs") or []
    if key_docs:
        lines += ["## Key documents", ""]
        lines += [f"- [`{doc}`](../../docs/{name}/{doc})" for doc in key_docs]
        lines.append("")

    lines += [
        "## Query this context",
        "",
        "```bash",
        f"python3 -m scripts.context_engine query {name}",
        f"python3 -m scripts.context_engine facts {name}",
        f"python3 -m scripts.context_engine nav {name}",
        "```",
        "",
        f"MCP: `get_project` with `{{\"name\": \"{name}\"}}` "
        "(server: `mcp/server.py`, registered in `.mcp.json`).",
        "",
    ]
    return "\n".join(lines)
