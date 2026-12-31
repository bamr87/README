"""
Read-side API over the committed context tree.

Used by both the CLI (`python3 -m scripts.context_engine query ...`) and
the MCP server (mcp/server.py). Purely read-only: it never rebuilds.
"""

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from . import ENGINE_VERSION
from .config import (
    APEX_PATH, BRAIN_DIR, CARDS_DIR, COLLECT_MANIFEST_PATH, CONTEXT_INDEX_PATH, DOCS_DIR,
    FEATURES_PATH, FACTS_DIR, GRAPH_PATH, MANIFEST_PATH, NAV_DIR,
    NAV_FLEET_PATH, ROOT, SECRET_SCREEN_PATH,
)
from . import config as _config
from . import features as _features
from . import sections as _sections
from .chunk import crawled_sources, headings, own_record
from .pages import page_body, read_page
from .terms import tokens
from .vault import Resolver, notes_from_graph

# get_doc returns at most this many characters by default: of a page, and of one section.
DOC_MAX_CHARS = 20000
SECTION_MAX_CHARS = 4000
# The refresh is weekly: past two missed runs, the context is called stale.
STALE_AFTER_DAYS = 14


class ContextMissing(RuntimeError):
    """The context tree has not been built yet."""


def _require(path: Path,
             fix: str = "python3 -m scripts.context_engine build") -> Path:
    if not path.is_file():
        # Never put an absolute path in the message: it can reach MCP clients.
        shown = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path.name
        raise ContextMissing(f"{shown} not found - run `{fix}` first")
    return path


def _confined(base: Path, name: str, suffix: str) -> Path:
    """
    `base/<name><suffix>`, refusing any name that is not a plain file stem
    or that resolves outside `base` (relative segments, absolute paths,
    symlinks). The refusal names neither the base nor the resolved path.
    """
    name = str(name or "")
    candidate = base / f"{name}{suffix}"
    if (not name or name in (".", "..") or "/" in name or "\\" in name
            or "\0" in name
            or not candidate.resolve().is_relative_to(base.resolve())):
        raise ContextMissing("unknown name: expected a plain project name")
    return candidate


def load_index() -> Dict:
    return json.loads(_require(CONTEXT_INDEX_PATH).read_text(encoding="utf-8"))


def get_apex() -> str:
    return _require(APEX_PATH).read_text(encoding="utf-8")


def get_card(name: str) -> str:
    return _require(_confined(CARDS_DIR, name, ".md")).read_text(encoding="utf-8")


def get_facts(name: str) -> Dict:
    return json.loads(_require(_confined(FACTS_DIR, name, ".json")).read_text(encoding="utf-8"))


def get_nav(name: Optional[str] = None) -> Dict:
    """Navigation tree for one corpus, or the fleet navigation manifest."""
    path = NAV_FLEET_PATH if not name else _confined(NAV_DIR, name, ".json")
    return json.loads(_require(path).read_text(encoding="utf-8"))


def list_nav(index: Optional[Dict] = None) -> List[Dict]:
    """Every navigable corpus with its page/section counts, in sidebar order."""
    fleet = get_nav()
    projects = fleet.get("projects", {})
    ordered = [n for n in fleet.get("order", []) if n in projects]
    ordered += [n for n in projects if n not in ordered]
    return [{"name": name, **projects[name]} for name in ordered]


def nav_paths(node: Dict, out: Optional[List[Dict]] = None,
              trail: Optional[List[str]] = None) -> List[Dict]:
    """Flatten a navigation tree into `{path, title, breadcrumb}` rows."""
    out = [] if out is None else out
    trail = trail or []
    for child in node.get("children") or []:
        if child.get("type") == "page":
            out.append({"path": child.get("path"), "title": child.get("title"),
                        "breadcrumb": trail + [child.get("title", "")]})
        else:
            nav_paths(child, out, trail + [child.get("title", "")])
    return out


def nav_outline(node: Dict, depth: int, limit: int, under: str = "") -> Dict:
    """
    A navigation tree cut to `depth` section levels and `limit` pages, with
    what was left out counted where it was. Pages are handed out level by
    level, so a large first section cannot hide the ones after it. `under`
    keeps the pages in one folder of the corpus.
    """
    def pages_in(section: Dict) -> int:
        return sum(1 for row in nav_paths(section) if row["path"].startswith(under))

    root: Dict = {"title": node.get("title"), "pages": pages_in(node)}
    level = [(node, root)]
    left = limit
    for remaining in range(depth, -1, -1):
        below = []
        for section, shown in level:
            children = section.get("children") or []
            pages = [c for c in children if c.get("type") == "page" and c["path"].startswith(under)]
            inner = [(c, count) for c in children if c.get("type") != "page"
                     for count in [pages_in(c)] if count]
            if not remaining:
                continue
            listed = pages[:left]
            left -= len(listed)
            if listed:
                shown["children"] = [{"title": p.get("title"), "path": p["path"]} for p in listed]
            if len(pages) > len(listed):
                shown["pages_omitted"] = len(pages) - len(listed)
            if inner:
                shown["sections"] = [{"title": c.get("title"), "pages": count} for c, count in inner]
                below += [(c, row) for (c, _), row in zip(inner, shown["sections"])]
        level = below
    return root


def _corpus_page(path: str) -> Path:
    """
    The file under docs/ for a corpus page path, or ContextMissing.

    Accepts the path as get_nav and search_context give it (`<project>/...`,
    or `docs/<project>/...` from key_docs). A corpus page is a Markdown file
    inside docs/, the generated and public corpus. A path that is empty,
    absolute, not `.md`, has an empty, `.`/`..` or dot-prefixed segment (which
    MkDocs does not publish either), or resolves outside docs/ (a symlink) is
    refused before the file is opened, as is a page that does not exist; the
    refusal never echoes a filesystem path.
    """
    rel = str(path or "").strip()
    if rel.startswith("docs/"):
        rel = rel[len("docs/"):]
    candidate = DOCS_DIR / rel
    if (not rel.endswith(".md") or "\\" in rel or "\0" in rel
            or any(not part or part.startswith(".") for part in rel.split("/"))
            or not candidate.resolve().is_relative_to(DOCS_DIR.resolve())
            or not candidate.is_file()):
        raise ContextMissing(
            "unknown document: pass the path of a Markdown page under docs/ "
            "(get_nav with flat=true, or search_context key_docs)")
    return candidate


def _page_and_anchor(path: str) -> Tuple[str, str]:
    """`page.md#anchor` -> the page and the anchor; a path that ends in `.md` has none."""
    rel = str(path or "").strip()
    if rel.endswith(".md") or "#" not in rel:
        return rel, ""
    page, _, anchor = rel.rpartition("#")
    return page, anchor


def get_doc(path: str, max_chars: Optional[int] = None) -> Dict:
    """
    One corpus page, or with `page.md#anchor` one section of it: the heading,
    its text and its subsections. Front matter is dropped. Without `max_chars`
    a page is cut at DOC_MAX_CHARS and a section at SECTION_MAX_CHARS.

    `note` says how much a cut left out and `more` lists the anchors of the
    sections not shown whole, so the next read can name one. `project` and
    `repo` are the registry project the page belongs to (`page_project`), or
    None for a page the engine generated.
    """
    page, anchor = _page_and_anchor(path)
    target = _corpus_page(page)
    rel = target.relative_to(DOCS_DIR).as_posix()
    body = page_body(read_page(target).text).lstrip("\n")
    found = headings(body)
    start, end = 0, len(body)
    if anchor:
        at = next((i for i, head in enumerate(found) if head.anchor == anchor), None)
        if at is None:
            raise ContextMissing(
                "unknown section: the page has no heading with that anchor (take the id of a "
                "search_context row, or read the page without the anchor)")
        level, start = found[at].level, found[at].start
        end = next((head.start for head in found[at + 1:] if head.level <= level), end)
    total = end - start
    limit = max(1, int(max_chars or (SECTION_MAX_CHARS if anchor else DOC_MAX_CHARS)))
    truncated = total > limit
    text, note, more = body[start:end], "", []
    if truncated:
        text = text[:limit].rstrip()
        note = f"[truncated: {limit} of {total} characters]"
        inside = [head for head in found if start <= head.start < end]
        ends = [head.start for head in inside[1:]] + [end]
        more = [head.anchor for head, stop in zip(inside, ends)
                if stop > start + limit and head.anchor != anchor]
    try:
        projects = load_index().get("projects", {})
    except ContextMissing:
        projects = {}
    project = page_project(rel, projects)
    return {
        "project": project,
        "repo": projects[project].get("repo") if project else None,
        "path": f"docs/{rel}#{anchor}" if anchor else f"docs/{rel}",
        "chars": total,
        "truncated": truncated,
        "text": text,
        "note": note,
        "more": more,
    }


def page_project(rel: str, projects: Dict[str, Dict]) -> Optional[str]:
    """
    The project a page (relative to docs/) belongs to: the corpus it sits in, or
    this repository's own project for the records it writes in docs/ itself.
    None for a generated page, and for own records when no project is `self`.
    """
    if own_record(rel):
        return next((name for name, info in projects.items() if info.get("self")), None)
    segment = rel.split("/", 1)[0] if "/" in rel else ""
    return segment if segment in projects else None


def get_manifest() -> Dict:
    return json.loads(_require(MANIFEST_PATH).read_text(encoding="utf-8"))


# Provenance trust markers (README-011): text an upstream repository wrote,
# versus text this engine wrote itself.
TRUST_UPSTREAM = "untrusted-third-party"
TRUST_ENGINE = "first-party"


def _json_or_empty(path: Path) -> Dict:
    """A JSON object from `path`, or {} when it is absent or unreadable."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def project_enrichment(name: str, manifest: Dict) -> Optional[str]:
    """
    How a project's card was enriched: the manifest's per-project record
    (`heuristic`, `ai:<provider>` or `quarantined`), else the build-wide mode
    a manifest older than that record carries.
    """
    return ((manifest.get("project_enrichment") or {}).get(name)
            or manifest.get("enrichment"))


def provenance(project: Optional[str], path: str,
               manifest: Optional[Dict] = None,
               index: Optional[Dict] = None) -> Dict:
    """
    Where an answer comes from: always the six keys `source`, `repo`,
    `commit`, `path`, `enrichment`, `trust`.

    With a `project`, the content is derived from that repository and `commit`
    is the one the crawl read it at (null when no crawl recorded one: never
    another commit, and never a fingerprint). `trust` is untrusted-third-party,
    except for the project that is this repository, whose text is first-party
    like the engine's own. Without a `project`, the engine wrote it.
    """
    if manifest is None:
        manifest = _json_or_empty(MANIFEST_PATH)
    if not project:
        return {"source": "engine", "repo": None, "commit": None, "path": path,
                "enrichment": manifest.get("enrichment"), "trust": TRUST_ENGINE}
    if index is None:
        index = _json_or_empty(CONTEXT_INDEX_PATH)
    info = (index.get("projects") or {}).get(project) or {}
    own = bool(info.get("self"))
    return {
        "source": "engine" if own else "upstream",
        "repo": info.get("repo"),
        # The index records the commit its cards were built from; an index
        # written before it did leaves the crawl's own record.
        "commit": (info.get("commit")
                   or (crawled_sources(COLLECT_MANIFEST_PATH).get(project) or {}).get("commit")
                   or None),
        "path": path,
        "enrichment": project_enrichment(project, manifest),
        "trust": TRUST_ENGINE if own else TRUST_UPSTREAM,
    }


def with_provenance(results: List[Dict], manifest: Optional[Dict] = None,
                    index: Optional[Dict] = None) -> List[Dict]:
    """Search rows, each with the provenance of the document it points at."""
    if manifest is None:
        manifest = _json_or_empty(MANIFEST_PATH)
    if index is None:
        index = _json_or_empty(CONTEXT_INDEX_PATH)
    rows = []
    for row in results:
        source = provenance(row.get("project"), row.get("path") or row.get("id"),
                            manifest, index)
        if row.get("type") == "section" and row.get("commit") and row.get("project"):
            source["commit"] = row["commit"]    # the commit its text was crawled at
        rows.append({**row, "provenance": source})
    return rows


def project_status(manifest: Optional[Dict] = None) -> Dict[str, Dict]:
    """
    Per project: the commit and date it was crawled at, its corpus fingerprint,
    its enrichment mode and its screen result.

    `screen.status` is `quarantined` (with the injection screen's `q4_hits`)
    or `clean` when the manifest carries the per-project record that only a
    screening build writes, with `redactions`, the credentials collect's
    secret screen redacted; an older manifest gives `not screened`.
    """
    manifest = get_manifest() if manifest is None else manifest
    per_project = manifest.get("project_enrichment")
    quarantined = manifest.get("quarantined") or {}
    redactions: Dict[str, int] = {}
    for hit in _json_or_empty(SECRET_SCREEN_PATH).get("hits") or []:
        if isinstance(hit, dict) and hit.get("project"):
            redactions[hit["project"]] = redactions.get(hit["project"], 0) + 1
    fingerprints = manifest.get("fingerprints") or {}
    indexed = _json_or_empty(CONTEXT_INDEX_PATH).get("projects") or {}
    names = sorted(set(fingerprints) | set(per_project or {}))
    status: Dict[str, Dict] = {}
    for name in names:
        if per_project is None:
            screen: Dict = {"status": "not screened"}
        else:
            hits = list(quarantined.get(name) or [])
            screen = {"status": "quarantined" if hits else "clean",
                      "q4_hits": hits, "redactions": redactions.get(name, 0)}
        info = indexed.get(name) or {}
        status[name] = {"commit": info.get("commit"), "commit_date": info.get("commit_date"),
                        "fingerprint": fingerprints.get(name),
                        "enrichment": project_enrichment(name, manifest), "screen": screen}
    return status


def freshness(manifest: Dict, now: Optional[datetime] = None) -> Dict:
    """
    Whether the committed pyramid needs refreshing, and what refreshes it.

    `age_days` counts from the build. A build does not read the repositories
    again, so what an answer was read from is its commit, not this age.
    """
    reasons: List[str] = []
    if manifest.get("engine_version") != ENGINE_VERSION:
        reasons.append(f"built by engine {manifest.get('engine_version')}, this is "
                       f"{ENGINE_VERSION}: run `python3 -m scripts.context_engine build`")
    age: Optional[int] = None
    try:
        built = datetime.fromisoformat(str(manifest.get("generated_at")))
        age = ((now or datetime.now(timezone.utc)) - built).days
    except (TypeError, ValueError):
        reasons.append("no build time recorded: run `python3 -m scripts.context_engine build`")
    if age is not None and age > STALE_AFTER_DAYS:
        reasons.append(f"built {age} days ago and the refresh is weekly: run "
                       "`python3 -m scripts.context_engine collect`, then `build`")
    return {"age_days": age, "stale": bool(reasons), "reasons": reasons}


def list_projects(index: Optional[Dict] = None) -> List[Dict]:
    index = index or load_index()
    return [
        {"name": name, **info}
        for name, info in sorted(index.get("projects", {}).items())
    ]


# BM25 over the card index: how fast repetition stops counting, how much a long
# document is held back, and what a word that only starts like the query's is worth.
_K1, _B = 1.2, 0.75
_PREFIX_WEIGHT = 0.5
_PREFIX_MIN = 3


def _candidates(token: str, term_index: Dict[str, Dict[str, int]]) -> List[Tuple[str, float]]:
    """The indexed terms a query word may mean, each with its weight."""
    found = [(token, 1.0)] if token in term_index else []
    stem = token[:-1] if len(token) > _PREFIX_MIN and token.endswith("s") else token
    if len(stem) >= _PREFIX_MIN:
        found += [(term, _PREFIX_WEIGHT) for term in term_index
                  if term.startswith(stem) and term != token]
    return found


def search(terms: List[str], index: Optional[Dict] = None, limit: int = 10) -> List[Dict]:
    """
    Rank context documents by BM25. A query word counts once per document, as
    its best match (itself, its singular, or a word it starts), so a rare word
    outweighs one every project uses and a question in plain English works.
    """
    index = index or load_index()
    term_index = index.get("terms", {})
    documents = {doc["id"]: doc for doc in index.get("documents", [])}
    lengths: Dict[str, int] = {}
    for hits in term_index.values():
        for doc_id, count in hits.items():
            lengths[doc_id] = lengths.get(doc_id, 0) + count
    total = max(len(lengths), 1)
    average = sum(lengths.values()) / total

    scores: Dict[str, float] = {}
    matched: Dict[str, set] = {}
    for token in dict.fromkeys(tokens(" ".join(terms))):
        best: Dict[str, float] = {}
        for candidate, weight in _candidates(token, term_index):
            hits = term_index[candidate]
            rarity = math.log(1 + (total - len(hits) + 0.5) / (len(hits) + 0.5))
            for doc_id, count in hits.items():
                held = _K1 * (1 - _B + _B * lengths[doc_id] / average)
                score = weight * rarity * count * (_K1 + 1) / (count + held)
                best[doc_id] = max(best.get(doc_id, 0.0), score)
                matched.setdefault(doc_id, set()).add(candidate)
        for doc_id, score in best.items():
            scores[doc_id] = scores.get(doc_id, 0.0) + score

    ranked = sorted(((doc_id, round(score, 2)) for doc_id, score in scores.items()),
                    key=lambda item: (-item[1], item[0]))[:limit]
    results = []
    for doc_id, score in ranked:
        doc = documents.get(doc_id, {"id": doc_id})
        results.append({
            "id": doc_id,
            "score": score,
            "matched_terms": sorted(matched.get(doc_id, ())),
            "type": doc.get("type"),
            "project": doc.get("project"),
            "path": doc.get("path"),
            "title": doc.get("title"),
            "summary": doc.get("summary"),
            "key_docs": doc.get("key_docs", [])[:5],
        })
    return results


SCOPES = ("cards", "corpus", "all")


def search_sections(terms: List[str], project: Optional[str] = None,
                    doc_type: Optional[str] = None, limit: int = 10) -> List[Dict]:
    """The corpus sections that best answer `terms` (sections.py), best first."""
    try:
        return _sections.search(" ".join(terms), _config.KNOWLEDGE_DB_PATH,
                                project=project, doc_type=doc_type, limit=limit)
    except _sections.SectionsUnavailable as exc:
        raise ContextMissing(str(exc)) from exc


def search_scoped(terms: List[str], scope: str = "cards", project: Optional[str] = None,
                  doc_type: Optional[str] = None, limit: int = 10,
                  index: Optional[Dict] = None) -> List[Dict]:
    """
    `cards`: the pyramid (cards, apex, navigation), as `search`. `corpus`: the
    section index. `all`: both, merged by reciprocal rank fusion. `project`
    keeps one project's rows; `doc_type` applies to sections only.
    """
    if scope not in SCOPES:
        raise ValueError(f"unknown scope {scope!r} (known: {', '.join(SCOPES)})")
    cards: List[Dict] = []
    if scope in ("cards", "all"):
        cards = search(terms, index=index, limit=limit if project is None else 200)
        if project is not None:
            cards = [row for row in cards if row.get("project") == project]
        cards = cards[:limit]
    if scope == "cards":
        return cards
    found = search_sections(terms, project=project, doc_type=doc_type, limit=limit)
    return found if scope == "corpus" else _sections.merge(cards, found, limit)


def sections_status(manifest: Optional[Dict] = None) -> Dict:
    """
    The local section index against the build that wrote the committed
    manifest: `stale` when its fingerprint differs (pull, then rebuild).
    """
    if manifest is None:
        manifest = _json_or_empty(MANIFEST_PATH)
    local = _sections.status(_config.KNOWLEDGE_DB_PATH)
    built = manifest.get("sections") or {}
    report = {"path": ".cache/knowledge.db", **local}
    if local.get("present") and built.get("fingerprint"):
        report["stale"] = local.get("fingerprint") != built.get("fingerprint")
    return report


def load_graph() -> Dict:
    return json.loads(_require(GRAPH_PATH).read_text(encoding="utf-8"))


def _locate(target: str, graph: Dict) -> Optional[int]:
    """A path, title, alias or stem -> node index, as a [[wikilink]] would resolve."""
    found = Resolver(notes_from_graph(graph)).resolve(target)
    if found is None:
        return None
    return next(i for i, node in enumerate(graph["nodes"]) if node["path"] == found)


def _brief(node: Dict) -> Dict:
    return {key: node[key] for key in ("path", "title", "project", "kind", "summary")}


def get_note(target: str, graph: Optional[Dict] = None) -> Optional[Dict]:
    """One note with its text, backlinks and outgoing links; None when unknown."""
    graph = graph or load_graph()
    index = _locate(target, graph)
    if index is None:
        return None
    nodes = graph["nodes"]
    links = [_brief(nodes[t]) for s, t in graph["edges"] if s == index]
    backlinks = [_brief(nodes[s]) for s, t in graph["edges"] if t == index]
    return {
        **nodes[index],
        "text": (DOCS_DIR / nodes[index]["path"]).read_text(encoding="utf-8", errors="replace"),
        "links": links, "backlinks": backlinks,
    }


def get_neighbours(target: str, depth: int = 1, graph: Optional[Dict] = None) -> List[Dict]:
    """Notes within `depth` links of a note, nearest first, in either direction."""
    graph = graph or load_graph()
    start = _locate(target, graph)
    if start is None:
        return []
    adjacent: Dict[int, set] = {}
    for source, dest in graph["edges"]:
        adjacent.setdefault(source, set()).add(dest)
        adjacent.setdefault(dest, set()).add(source)
    seen = {start: 0}
    frontier = [start]
    for level in range(1, depth + 1):
        frontier = sorted({n for i in frontier for n in adjacent.get(i, ())} - set(seen))
        seen.update({i: level for i in frontier})
    del seen[start]
    return [{**_brief(graph["nodes"][i]), "distance": d}
            for i, d in sorted(seen.items(), key=lambda row: (row[1], row[0]))]


def get_hot() -> str:
    """The hot cache: what an agent reads first to catch up."""
    return _require(BRAIN_DIR / "hot.md").read_text(encoding="utf-8")


def vault_lint(graph: Optional[Dict] = None, limit: int = 50) -> Dict:
    """Deterministic vault health: counts, the `limit` worst unresolved targets, orphans."""
    graph = graph or load_graph()
    connected = {i for edge in graph["edges"] for i in edge}
    orphans = [n["path"] for i, n in enumerate(graph["nodes"])
               if i not in connected and n["project"] != "brain"]
    unresolved = sorted(graph["unresolved"].items(), key=lambda row: (-len(row[1]), row[0]))
    return {
        "counts": graph["counts"],
        "unresolved": [{"target": t, "pages": len(p), "example": p[0]}
                       for t, p in unresolved[:limit]],
        "orphans": len(orphans), "orphan_sample": orphans[:limit],
    }


def find_features(terms: List[str], status: Optional[str] = None, project: Optional[str] = None,
                  limit: int = 10) -> List[Dict]:
    """Features across the fleet whose id, title, tags or description carry every term, best first, from the
    catalog the crawl writes (context/vault/features.json); [] before the first crawl that read one."""
    return _features.search(_features.load(FEATURES_PATH), terms, status=status, project=project, limit=limit)
