"""
Facts extraction (L2 of the pyramid).

Distills each project's aggregated corpus (docs/<name>/) plus its registry
entry into a structured, machine-readable fact sheet. Works entirely
offline from the committed corpus, in one pass over each project's pages in
the page store (pages.py): the pass that lists them also counts their words,
tags and code languages (the rollups), which used to come from a separate,
committed corpus index.

`attach_nav_facts` folds the navigator's tree in afterwards, so a project's
facts describe its structure with the same sections the published sidebar
shows - one shape, not two.
"""

import hashlib
import posixpath
import re
from collections import Counter
from pathlib import Path
from typing import Dict, FrozenSet, Iterable, List, Optional, Tuple

from . import ENGINE_VERSION
from .config import DOCS_DIR, page_stem
from .pages import Page, PageStore
from .registry import Project
from .vault import Note, Resolver, drop_emphasis, extract_links

FACTS_SCHEMA_VERSION = "1.0"

# Files that signal how a project is governed / operated.
SIGNAL_FILES = (
    "SCHEMA.md", "CLAUDE.md", "AGENTS.md", "CONTRIBUTING.md",
    "CHANGELOG.md", "SECURITY.md", "CODE_OF_CONDUCT.md",
)

# What to read first after the README, in this order. A CLAUDE.md that only
# imports AGENTS.md (nearly all of the fleet's) says nothing of its own.
LEAD_DOCS = ("AGENTS.md", "CLAUDE.md", "SCHEMA.md", "CONTRIBUTING.md")
CLAUDE_STUB_BYTES = 1000
# Every repository has these and they say little about the project; `signals`
# records that they exist, so they do not take a key-document slot.
ROUTINE_DOCS = frozenset({"CHANGELOG.md", "CLAUDE.md", "CODE_OF_CONDUCT.md", "SECURITY.md"})
KEY_DOCS_MAX = 8

README_CANDIDATES = ("README.md", "readme.md", "index.md", "home.md")

_BOILERPLATE_LINE = re.compile(r"^(\[!\[|!\[|<|\||#|---|===|```|\{%|\{\{)")
_WORD = re.compile(r"\w+")
_CODE_FENCE = re.compile(r"```(\w*)\n(.*?)```", re.DOTALL)


def _extract_title(fm: Dict, body: str, fallback: str) -> str:
    title = fm.get("title")
    if isinstance(title, str) and title.strip():
        return title.strip()
    h1 = re.search(r"^#\s+(.+)$", body, re.MULTILINE)
    if h1:
        return h1.group(1).strip()
    return fallback


def _extract_summary(body: str, limit: int = 320) -> str:
    """First substantive paragraph of a markdown body."""
    for block in re.split(r"\n\s*\n", body):
        lines = [ln.strip() for ln in block.strip().splitlines()]
        lines = [ln for ln in lines if ln and not _BOILERPLATE_LINE.match(ln)]
        if not lines:
            continue
        text = " ".join(lines)
        text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)          # images
        text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)       # links -> text
        text = drop_emphasis(text).replace(">", "")
        text = " ".join(text.split())
        if len(text) >= 20:
            return text[: limit - 1] + "…" if len(text) > limit else text
    return ""


def _find_readme(pages: Dict[str, Page]) -> Optional[str]:
    """The page that introduces a corpus, by path relative to the corpus."""
    for name in README_CANDIDATES:
        if name in pages:
            return name
    return next((rel for rel in pages if "/" not in rel), None)


# One page's contribution to the rollups: words, tags, fenced-code languages.
PageStats = Tuple[int, List[str], List[str]]


def _page_stats(page: Page) -> PageStats:
    """
    Word count of a page's body, its front-matter tags and the languages of
    its fenced code blocks (`plaintext` when a fence names none).

    A `tags:` value that is not a list counts no tags; malformed front
    matter counts as body, as `pages.parse_front_matter` reads it.
    """
    fm, body = page.meta, page.body
    tags = fm.get("tags")
    return (
        len(_WORD.findall(body)),
        [t.lower() for t in tags if isinstance(t, str)] if isinstance(tags, list) else [],
        [(m.group(1) or "plaintext").lower() for m in _CODE_FENCE.finditer(body)],
    )


def _rollups(name: str, stats: Dict[str, PageStats]) -> Dict:
    """
    Per-project rollups over its pages, keyed by path relative to the corpus.

    Pages are visited in path order, so tags or languages used equally often
    rank the same way on every build. `categories` is the page count under
    the project's own name, the shape the retired corpus index gave it.
    """
    if not stats:
        return {}
    tags: Counter = Counter()
    languages: Counter = Counter()
    for rel in sorted(stats):
        _, page_tags, page_languages = stats[rel]
        tags.update(page_tags)
        languages.update(page_languages)
    return {
        "indexed_documents": len(stats),
        "total_words": sum(words for words, _, _ in stats.values()),
        "top_tags": [t for t, _ in tags.most_common(15)],
        "categories": {name: len(stats)},
        "code_languages": [l for l, _ in languages.most_common(8)],
    }


def _linked_from(page: Page, pages: Iterable[Page]) -> FrozenSet[str]:
    """The paths of the project's own pages that `page` links to."""
    def bare(each: Page) -> Note:
        return Note(path=each.path, title="", project=each.path.split("/")[0],
                    permalink=str(each.meta.get("permalink") or ""))
    note = bare(page)
    extract_links(note, page.body, Resolver(map(bare, pages)))
    return frozenset(note.links)


def _key_docs(readme: Optional[str], entries: List[Tuple[str, int]],
              linked: FrozenSet[str] = frozenset()) -> List[str]:
    """
    What to open first: the README, the lead documents, then the pages the
    README links to and the rest, the largest first in each. A project changes
    its list by what its README points at.
    """
    sizes = dict(entries)
    found = [readme] if readme is not None else []
    for rel in LEAD_DOCS:
        stub = rel == "CLAUDE.md" and "AGENTS.md" in sizes and sizes.get(rel, 0) < CLAUDE_STUB_BYTES
        if rel in sizes and rel not in found and not stub:
            found.append(rel)
    for rel, size in sorted(entries, key=lambda item: (item[0] not in linked, -item[1], item[0])):
        if len(found) >= KEY_DOCS_MAX:
            break
        if (size < 500 or rel in found or rel.count("/") > 2
                or posixpath.basename(rel) in ROUTINE_DOCS):
            continue
        found.append(rel)
    return found[:KEY_DOCS_MAX]


def extract_facts(project: Project, docs_dir: Path = DOCS_DIR,
                  store: Optional[PageStore] = None) -> Dict:
    """
    Build the L2 fact sheet for one project.

    `store` holds docs/ as its owner last refreshed it; without one, the
    project's corpus under docs_dir is read now.
    """
    if store is not None:
        docs_dir = store.root
    corpus_dir = docs_dir / project.name
    facts: Dict = {
        "schema_version": FACTS_SCHEMA_VERSION,
        "engine_version": ENGINE_VERSION,
        "project": {
            "name": project.name,
            "repo": project.repo,
            "url": project.url,
            "branch": project.branch,
            "status": project.status,
            "kind": project.kind,
            "external": project.external,
            **({"self": True} if project.is_self else {}),
            "registry_description": project.description,
            "topics": list(project.topics),
        },
        "corpus": {"present": corpus_dir.is_dir(), "path": f"docs/{project.name}"},
        "identity": {},
        "signals": {},
        "structure": {},
        "navigation": {"present": False},
        "rollups": {},
        "key_docs": [],
    }
    if not corpus_dir.is_dir():
        return facts

    if store is None:
        store = PageStore(docs_dir, scope=project.name)
    prefix = f"{project.name}/"
    pages = {page.path[len(prefix):]: page for page in store.pages(project.name)}
    entries: List[Tuple[str, int]] = []       # (relpath, size) for every md file
    stats: Dict[str, PageStats] = {}
    top_dirs: Counter = Counter()
    signals = {name: False for name in SIGNAL_FILES}
    for rel, page in pages.items():
        entries.append((rel, page.size))
        stats[rel] = _page_stats(page)
        parts = rel.split("/")
        if len(parts) > 1:
            top_dirs[parts[0]] += 1
        name = posixpath.basename(rel)
        for signal in SIGNAL_FILES:
            if name == signal:
                signals[signal] = True

    fingerprint = hashlib.sha256(
        "\n".join(f"{rel}:{size}" for rel, size in entries).encode("utf-8")
    ).hexdigest()[:16]

    facts["corpus"].update({
        "file_count": len(entries),
        "total_bytes": sum(size for _, size in entries),
        "fingerprint": fingerprint,
    })
    facts["signals"] = {
        "has_schema_md": signals["SCHEMA.md"],
        "has_claude_md": signals["CLAUDE.md"],
        "has_agents_md": signals["AGENTS.md"],
        "has_contributing": signals["CONTRIBUTING.md"],
        "has_changelog": signals["CHANGELOG.md"],
        "has_security_policy": signals["SECURITY.md"],
    }
    facts["structure"] = {
        "top_dirs": [
            {"name": name, "doc_count": count}
            for name, count in top_dirs.most_common(10)
        ],
        "root_docs": [rel for rel, _ in entries if "/" not in rel][:15],
    }

    readme = _find_readme(pages)
    linked: FrozenSet[str] = frozenset()
    if readme is not None:
        linked = frozenset(path[len(prefix):] for path in
                           _linked_from(pages[readme], pages.values()))
        fm, body = pages[readme].meta, pages[readme].body
        facts["identity"] = {
            "readme": readme,
            "title": _extract_title(fm, body, project.name),
            "summary": _extract_summary(body),
            "headings": re.findall(r"^##\s+(.+)$", body, re.MULTILINE)[:10],
        }

    facts["key_docs"] = _key_docs(readme, entries, linked)

    facts["rollups"] = _rollups(project.name, stats)
    return facts


def attach_nav_facts(facts: Dict, nav: Optional[Dict]) -> Dict:
    """Fold one project's navigation tree into its fact sheet."""
    if not nav:
        facts["navigation"] = {"present": False}
        return facts
    counts = nav.get("counts") or {}
    sections = [
        {
            "title": child.get("title"),
            "type": child.get("type"),
            "pages": child.get("pages", 0),
            "path": child.get("rel") or child.get("folder"),
            "index": child.get("index"),
        }
        for child in (nav.get("tree") or {}).get("children") or []
        if child.get("type") != "page"
    ]
    facts["navigation"] = {
        "present": True,
        "title": nav.get("title"),
        "pages": counts.get("pages", 0),
        "sections": counts.get("sections", 0),
        "max_depth": counts.get("max_depth", 0),
        "skipped": counts.get("skipped", 0),
        "fingerprint": nav.get("fingerprint"),
        "index": ((nav.get("tree") or {}).get("index")
                  or (nav.get("tree") or {}).get("children", [{}])[0].get("path")),
        "tree": f"context/nav/{nav.get('project')}.json",
        "browse": f"docs/browse/{page_stem(str(nav.get('project')))}.md",
        "top_sections": sections[:12],
    }
    return facts
