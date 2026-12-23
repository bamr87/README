"""
Facts extraction (L2 of the pyramid).

Distills each project's aggregated corpus (docs/<name>/) plus its registry
entry into a structured, machine-readable fact sheet. Works entirely
offline from the committed corpus, in one pass over each project's pages:
the pass that lists them also counts their words, tags and code languages
(the rollups), which used to come from a separate, committed corpus index.

`attach_nav_facts` folds the navigator's tree in afterwards, so a project's
facts describe its structure with the same sections the published sidebar
shows - one shape, not two.
"""

import hashlib
import re
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import yaml

from . import ENGINE_VERSION
from .config import DOCS_DIR
from .registry import Project

FACTS_SCHEMA_VERSION = "1.0"

# Files that signal how a project is governed / operated.
SIGNAL_FILES = (
    "SCHEMA.md", "CLAUDE.md", "AGENTS.md", "CONTRIBUTING.md",
    "CHANGELOG.md", "SECURITY.md", "CODE_OF_CONDUCT.md",
)

README_CANDIDATES = ("README.md", "readme.md", "index.md", "home.md")

_BOILERPLATE_LINE = re.compile(r"^(\[!\[|!\[|<|\||#|---|===|```|\{%|\{\{)")
_WORD = re.compile(r"\w+")
# libyaml when PyYAML has it: the same parse as SafeLoader on every page of
# the corpus, at about an eighth of the time, which the rollups need.
_YAML_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
_CODE_FENCE = re.compile(r"```(\w*)\n(.*?)```", re.DOTALL)


def _split_frontmatter(text: str) -> Tuple[Dict, str]:
    if text.startswith("---"):
        match = re.search(r"\n---\s*\n", text[3:])
        if match:
            try:
                fm = yaml.load(text[3 : match.start() + 3], Loader=_YAML_LOADER)
                if isinstance(fm, dict):
                    return fm, text[3 + match.end():]
            except yaml.YAMLError:
                # Malformed front matter reads as none; the validate stage
                # (scripts/check_frontmatter.py) reports it as invalid YAML.
                return {}, text
    return {}, text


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
        text = re.sub(r"[*_`>]", "", text)
        text = " ".join(text.split())
        if len(text) >= 20:
            return text[: limit - 1] + "…" if len(text) > limit else text
    return ""


def _find_readme(corpus_dir: Path) -> Optional[Path]:
    for name in README_CANDIDATES:
        candidate = corpus_dir / name
        if candidate.is_file():
            return candidate
    for candidate in sorted(corpus_dir.glob("*.md")):
        return candidate
    return None


# One page's contribution to the rollups: words, tags, fenced-code languages.
PageStats = Tuple[int, List[str], List[str]]


def _page_stats(text: str) -> PageStats:
    """
    Word count of a page's body, its front-matter tags and the languages of
    its fenced code blocks (`plaintext` when a fence names none).

    A `tags:` value that is not a list counts no tags; malformed front
    matter counts as body, as `_split_frontmatter` reads it.
    """
    fm, body = _split_frontmatter(text)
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


def extract_facts(project: Project, docs_dir: Path = DOCS_DIR) -> Dict:
    """Build the L2 fact sheet for one project."""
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

    entries: List[Tuple[str, int]] = []       # (relpath, size) for every md file
    stats: Dict[str, PageStats] = {}
    top_dirs: Counter = Counter()
    signals = {name: False for name in SIGNAL_FILES}
    for path in sorted(corpus_dir.rglob("*.md")):
        if not path.is_file():
            continue
        rel = path.relative_to(corpus_dir).as_posix()
        entries.append((rel, path.stat().st_size))
        stats[rel] = _page_stats(path.read_text(encoding="utf-8", errors="replace"))
        parts = rel.split("/")
        if len(parts) > 1:
            top_dirs[parts[0]] += 1
        for signal in SIGNAL_FILES:
            if path.name == signal:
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

    readme = _find_readme(corpus_dir)
    if readme is not None:
        fm, body = _split_frontmatter(readme.read_text(encoding="utf-8", errors="replace"))
        facts["identity"] = {
            "readme": readme.relative_to(corpus_dir).as_posix(),
            "title": _extract_title(fm, body, project.name),
            "summary": _extract_summary(body),
            "headings": re.findall(r"^##\s+(.+)$", body, re.MULTILINE)[:10],
        }

    # Key documents: root-level signal files and the largest substantive docs.
    ranked = sorted(entries, key=lambda item: item[1], reverse=True)
    key_docs: List[str] = []
    if readme is not None:
        key_docs.append(readme.relative_to(corpus_dir).as_posix())
    for signal in SIGNAL_FILES:
        rel = signal
        if signals[signal] and rel not in key_docs and (corpus_dir / rel).is_file():
            key_docs.append(rel)
    for rel, size in ranked:
        if len(key_docs) >= 8:
            break
        if size < 500 or rel in key_docs or rel.count("/") > 2:
            continue
        key_docs.append(rel)
    facts["key_docs"] = key_docs[:8]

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
        "browse": f"docs/browse/{nav.get('project')}.md",
        "top_sections": sections[:12],
    }
    return facts
