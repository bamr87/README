"""
Query layer: builds context/index/context_index.json and manifest.json.

The index carries a compact inverted term index over the context layer
(cards + apex + the navigation trees) so the CLI and the MCP server can
answer searches without re-reading the tree. Indexing section titles means a
search lands on the part of the sidebar that holds the answer, not just on
the project that owns it.

A card is indexed by what it says about its project (`_card_terms`): its
name, description, essence, topics, headings, tags, sections and key
documents, the first of them weighted. The rest of a card and the keys of its
fact sheet are the same for every project, so they would only make every
project match "engine", "server" or "schema".
"""

import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Dict, List, Optional

from . import ENGINE_VERSION
from .chunk import crawled_sources
from .config import CONTEXT_INDEX_PATH, INDEX_DIR, MANIFEST_PATH, page_stem
from .registry import Registry
from .terms import tokens

# How often a card's text counts: what the project is, then what it covers.
_IDENTITY_WEIGHT = 4
_SUBJECT_WEIGHT = 2
_ESSENCE = re.compile(r"^> (.+)$", re.M)


def _tokens(text: str, weight: int = 1) -> Counter:
    return Counter({token: count * weight for token, count in Counter(tokens(text)).items()})


def _section_terms(node: Dict, out: List[str]) -> List[str]:
    """Every section title in a navigation tree, for the term index."""
    for child in node.get("children") or []:
        if child.get("type") != "page":
            out.append(str(child.get("title", "")))
            _section_terms(child, out)
    return out


def _card_terms(facts: Dict, card: str, sections: List[str]) -> Counter:
    """The terms of one project's card, weighted by what they say about it."""
    project = facts.get("project") or {}
    identity = facts.get("identity") or {}
    essence = _ESSENCE.search(card)
    named = [project.get("name"), project.get("repo"), project.get("kind"),
             project.get("registry_description"), identity.get("title")]
    subjects = [*(project.get("topics") or []), *(identity.get("headings") or []),
                *((facts.get("rollups") or {}).get("top_tags") or []),
                identity.get("summary"), essence.group(1) if essence else None]
    rest = [*sections, *(facts.get("key_docs") or []),
            *((facts.get("rollups") or {}).get("code_languages") or [])]
    counts: Counter = Counter()
    for values, weight in ((named, _IDENTITY_WEIGHT), (subjects, _SUBJECT_WEIGHT), (rest, 1)):
        counts += _tokens("\n".join(str(value) for value in values if value), weight)
    return counts


def build_index(registry: Registry, facts_by_name: Dict[str, Dict],
                cards: Dict[str, str], apex_md: str,
                enrichment: str = "heuristic",
                fleet_nav: Optional[Dict] = None,
                crawled: Optional[Dict[str, Dict]] = None) -> Dict:
    """
    The query index. `crawled` is collect's manifest, project -> the commit its
    pages were read at; without it, the committed one.
    """
    crawled = crawled_sources() if crawled is None else crawled
    documents: List[Dict] = []
    term_index: Dict[str, Dict[str, int]] = defaultdict(dict)

    def add_document(doc_id: str, doc: Dict, terms: Counter) -> None:
        documents.append({"id": doc_id, **doc})
        for token, count in terms.items():
            term_index[token][doc_id] = count

    add_document("apex", {
        "type": "apex",
        "path": "context/README.md",
        "title": "bamr87 - consolidated README",
        "project": None,
    }, _tokens(apex_md))

    navs = (fleet_nav or {}).get("projects") or {}
    for project in registry.nav_ordered():
        facts = facts_by_name.get(project.name, {})
        identity = facts.get("identity") or {}
        card_text = cards.get(project.name, "")
        nav = navs.get(project.name) or {}
        sections = _section_terms(nav.get("tree") or {}, [])
        if nav:
            add_document(f"nav:{project.name}", {
                "type": "nav",
                "path": f"context/nav/{project.name}.json",
                "title": f"{nav.get('title', project.name)} navigation",
                "project": project.name,
                "summary": f"{nav['counts']['pages']} pages in "
                           f"{nav['counts']['sections']} sections",
                "browse": f"docs/browse/{page_stem(project.name)}.md",
            }, _tokens("\n".join(sections)))
        add_document(f"card:{project.name}", {
            "type": "card",
            "path": f"context/cards/{project.name}.md",
            "title": identity.get("title") or project.name,
            "project": project.name,
            "summary": project.description or identity.get("summary"),
            "kind": project.kind,
            "topics": project.topics,
            "key_docs": [f"docs/{project.name}/{d}" for d in facts.get("key_docs") or []],
        }, _card_terms(facts, card_text, sections))

    index = {
        "metadata": {
            "generator": "scripts/context_engine",
            "engine_version": ENGINE_VERSION,
            "enrichment": enrichment,
            "project_count": len(registry.active()),
            "nav_manifest": "context/nav/index.json",
        },
        "projects": {
            name: {
                "repo": facts["project"]["repo"],
                "kind": facts["project"]["kind"],
                "status": facts["project"]["status"],
                "description": facts["project"].get("registry_description")
                               or (facts.get("identity") or {}).get("summary") or "",
                **({"self": True} if facts["project"].get("self") else {}),
                "commit": (crawled.get(name) or {}).get("commit") or None,
                "commit_date": (crawled.get(name) or {}).get("commit_date") or None,
                "corpus_files": (facts.get("corpus") or {}).get("file_count", 0),
                "fingerprint": (facts.get("corpus") or {}).get("fingerprint"),
                "card": f"context/cards/{name}.md",
                "facts": f"context/facts/{name}.json",
                "nav": f"context/nav/{name}.json",
                "browse": f"docs/browse/{page_stem(name)}.md",
                "nav_pages": (facts.get("navigation") or {}).get("pages", 0),
                "nav_sections": (facts.get("navigation") or {}).get("sections", 0),
            }
            for name, facts in facts_by_name.items()
        },
        "documents": documents,
        "terms": {token: dict(sorted(hits.items()))
                  for token, hits in sorted(term_index.items())},
    }
    return index


def write_index(index: Dict, corpus: Optional[Dict[str, int]] = None,
                fleet_nav: Optional[Dict] = None,
                quarantined: Optional[Dict[str, List[str]]] = None,
                project_enrichment: Optional[Dict[str, str]] = None,
                sections: Optional[Dict] = None) -> None:
    """
    Write the query index and the freshness manifest. `corpus` is the
    registered projects' page and word totals from their rollups (the
    manifest's `corpus`). `sections` is what the section index was built
    from (its fingerprint and counts; sections.build), so a reader can tell
    whether its local `.cache/knowledge.db` matches. `quarantined` maps a
    project (or `apex`) to the injection screen's hits; the manifest carries
    it only when there are any, so a clean build stays diff-stable.
    `project_enrichment` maps each project to how its card was enriched
    (`heuristic`, `ai:<provider>` or `quarantined`), which can differ from the
    build-wide `enrichment` when a card fell back or was quarantined.
    """
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    CONTEXT_INDEX_PATH.write_text(
        json.dumps(index, indent=2, sort_keys=False) + "\n", encoding="utf-8")

    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "engine_version": ENGINE_VERSION,
        "enrichment": index["metadata"]["enrichment"],
        **({"project_enrichment": dict(sorted(project_enrichment.items()))}
           if project_enrichment is not None else {}),
        **({"quarantined": quarantined} if quarantined else {}),
        "project_count": index["metadata"]["project_count"],
        "fingerprints": {name: info.get("fingerprint")
                         for name, info in index["projects"].items()},
        "corpus": dict(corpus or {}),
        "sections": dict(sections or {"present": False}),
        "navigation": {
            "pages": (fleet_nav or {}).get("counts", {}).get("pages", 0),
            "corpora": (fleet_nav or {}).get("counts", {}).get("projects", 0),
            "fingerprints": {
                name: nav.get("fingerprint")
                for name, nav in ((fleet_nav or {}).get("projects") or {}).items()
            },
        },
    }
    MANIFEST_PATH.write_text(
        json.dumps(manifest, indent=2, sort_keys=False) + "\n", encoding="utf-8")
