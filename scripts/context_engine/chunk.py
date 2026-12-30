"""
Chunk (stage 4 of ADR 0005): every indexed page cut into sections.

A section is the text under one heading at a split level (H1-H3 unless the
registry's `processing.chunk` says otherwise), cut at paragraph breaks to at
most `max_chars`. A section shorter than `min_chars` joins the one before it
on the same page when the two fit, so a heading with one line under it does
not become a chunk of its own; one with no text and nothing before it lives
on in the breadcrumbs of the sections that follow. A heading inside fenced
code is text, not a split.

Each section carries what an answer needs to cite it: the page, the
heading's anchor on the published site (Python-Markdown's slugs, which
MkDocs uses), a breadcrumb (project, page, heading trail), the page's
document type and tier, and the commit the page was crawled at.

Indexed: the corpus of every active registry project, and this repository's
own records (`docs/README.md`, the constitution, `adr/`, `amendments/`), which
count as pages of the registry's `self: true` project. Not indexed: the pages the build writes (`brain/`, `browse/`, `results/`,
`index.md`) and folders the registry does not name.
"""

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Sequence, Set, Tuple

from .config import COLLECT_MANIFEST_PATH
from .pages import Page, PageStore
from .registry import ChunkRules, Registry

# This repository's own pages: first-party, written in docs/ rather than crawled into it.
OWN_RECORDS = ("README.md", "constitution.md")
OWN_FOLDERS = ("adr/", "amendments/")


def own_record(path: str) -> bool:
    """Is `path` (relative to docs/) a page this repository wrote in docs/ itself?"""
    return path in OWN_RECORDS or path.startswith(OWN_FOLDERS)


_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
# A CommonMark ATX heading: up to three spaces, 1-6 `#`, then a space or the end.
_HEADING = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*$")
_CLOSING_HASHES = re.compile(r"(?:^|[ \t]+)#+$")
_ATTR_ID = re.compile(r"[ \t]*\{[^}]*#([\w-]+)[^}]*\}$")
_LINK = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")
_WIKILINK = re.compile(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]")
_TAG = re.compile(r"<[^>]+>")
_CODE_SPAN = re.compile(r"(`+)(.+?)\1")
# Paired emphasis; a `_` inside a word or a lone `*` is text (Python-Markdown's betterem).
_EMPHASIS = (re.compile(r"\*\*(.+?)\*\*"), re.compile(r"(?<!\w)__(.+?)__(?!\w)"),
             re.compile(r"\*(?!\s)(.+?)(?<!\s)\*"), re.compile(r"(?<!\w)_(?!\s)(.+?)(?<!\s)_(?!\w)"))
_PARAGRAPH_BREAK = re.compile(r"\n[ \t]*\n")
_ID_COUNT = re.compile(r"^(.*)_([0-9]+)$")

DOC_TYPES = ("agents", "readme", "docs", "adr", "page", "post", "quest", "changelog")


@dataclass(frozen=True)
class Section:
    """One chunk of one page."""

    path: str                       # the page, relative to docs/
    anchor: str                     # the heading's id on the site; "" above the first heading
    ordinal: int                    # position on the page, from 0
    project: Optional[str]          # None for own records when no project is `self: true`
    title: str                      # the page's title
    heading: str                    # the heading the text sits under (the title above the first)
    breadcrumb: Tuple[str, ...]     # project, page, heading trail
    doc_type: str
    tier: str                       # authored | derived (ADR 0005 § 3)
    commit: Optional[str]           # the commit the page was crawled at
    text: str

    @property
    def hash(self) -> str:
        return hashlib.sha256(self.text.encode("utf-8")).hexdigest()[:16]


def clean_heading(raw: str) -> Tuple[str, Optional[str]]:
    """A heading's text as a reader sees it, and an `{#id}` it declares."""
    text = raw.strip()
    declared = _ATTR_ID.search(text)
    if declared:
        text = text[:declared.start()]
    text = _CLOSING_HASHES.sub("", text)
    text = _WIKILINK.sub(r"\1", text)
    text = _LINK.sub(r"\1", text)
    text = _TAG.sub("", text)
    # Code spans keep their text as written; elsewhere emphasis marks go.
    def plain(span: str) -> str:
        for pattern in _EMPHASIS:
            span = pattern.sub(r"\1", span)
        return span

    parts, last = [], 0
    for code in _CODE_SPAN.finditer(text):
        parts.append(plain(text[last:code.start()]))
        parts.append(code.group(2).strip())
        last = code.end()
    parts.append(plain(text[last:]))
    return " ".join("".join(parts).split()), (declared.group(1) if declared else None)


def slugify(text: str) -> str:
    """Python-Markdown's default `toc` slug, which MkDocs gives every heading."""
    value = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    value = re.sub(r"[^\w\s-]", "", value).strip().lower()
    return re.sub(r"[-\s]+", "-", value)


def _unique(slug: str, taken: Set[str]) -> str:
    """Python-Markdown's rule for a repeated id: `_1`, `_2`, and so on."""
    while slug in taken or not slug:
        found = _ID_COUNT.match(slug)
        slug = f"{found.group(1)}_{int(found.group(2)) + 1}" if found else f"{slug}_1"
    taken.add(slug)
    return slug


@dataclass(frozen=True)
class Heading:
    """One heading of a page, and where its line starts and ends in the body."""

    level: int
    text: str
    anchor: str
    start: int
    end: int


def headings(body: str) -> List[Heading]:
    """
    Every heading outside fenced code, in page order. Each gets an id, as on
    the site, so an anchor counts the headings above it.
    """
    out: List[Heading] = []
    taken: Set[str] = set()
    fence: Optional[str] = None
    start = end = 0
    for line in body.splitlines(keepends=True):
        start, end = end, end + len(line)
        marker = _FENCE.match(line)
        if fence is not None:
            if marker and marker.group(1)[0] == fence[0] and len(marker.group(1)) >= len(fence):
                fence = None
            continue
        if marker:
            fence = marker.group(1)
            continue
        found = _HEADING.match(line)
        if not found:
            continue
        text, declared = clean_heading(found.group(2) or "")
        slug = declared if declared else _unique(slugify(text), taken)
        if declared:
            taken.add(declared)
        out.append(Heading(len(found.group(1)), text, slug, start, end))
    return out


def split_sections(body: str, split_at: Sequence[int]) -> List[Tuple[int, str, str, str]]:
    """
    `(level, heading, anchor, text)` for each run of text between headings
    at the split levels, the text above the first one with level 0 and no
    heading.
    """
    levels = set(split_at)
    out: List[Tuple[int, str, str, str]] = []
    level, heading, anchor, begin = 0, "", "", 0
    for found in headings(body):
        if found.level not in levels:
            continue
        out.append((level, heading, anchor, body[begin:found.start]))
        level, heading, anchor, begin = found.level, found.text, found.anchor, found.end
    out.append((level, heading, anchor, body[begin:]))
    return out


def _cut(text: str, limit: int) -> List[str]:
    """Paragraph-sized parts of at most `limit` characters each."""
    parts: List[str] = []
    current = ""
    for paragraph in _PARAGRAPH_BREAK.split(text):
        paragraph = paragraph.strip("\n")
        if not paragraph.strip():
            continue
        candidate = f"{current}\n\n{paragraph}" if current else paragraph
        if len(candidate) <= limit:
            current = candidate
            continue
        if current:
            parts.append(current)
        current = paragraph
        while len(current) > limit:
            cut = current.rfind(" ", 0, limit)
            cut = cut if cut > limit // 2 else limit
            parts.append(current[:cut].rstrip())
            current = current[cut:].lstrip()
    if current:
        parts.append(current)
    return parts


def doc_type(path: str, project: Optional[str]) -> str:
    """A page's kind from where it sits; ranking leans on it (sections.PRIORS)."""
    rel = path[len(project) + 1:] if project and path.startswith(f"{project}/") else path
    parts = rel.lower().split("/")
    name, folders = parts[-1], parts[:-1]
    if name in ("agents.md", "claude.md", "gemini.md", "copilot-instructions.md"):
        return "agents"
    if name in ("readme.md", "index.md", "home.md"):
        return "readme"
    if name in ("changelog.md", "history.md", "releases.md"):
        return "changelog"
    if any(folder in ("_posts", "posts", "blog") for folder in folders):
        return "post"
    if any(folder in ("_quests", "quests", "_quest-reports") for folder in folders):
        return "quest"
    if any(folder in ("adr", "decisions", "amendments") for folder in folders):
        return "adr"
    if "docs" in folders:
        return "docs"
    return "page"


def _title(page: Page) -> str:
    title = page.meta.get("title")
    if isinstance(title, (str, int, float)) and str(title).strip():
        return " ".join(str(title).split())
    return page.path.rsplit("/", 1)[-1][:-3].replace("-", " ").replace("_", " ").title()


def chunk_page(page: Page, project: Optional[str], project_title: str,
               commit: Optional[str], rules: ChunkRules) -> List[Section]:
    """One page's sections, in page order."""
    title = _title(page)
    kind = doc_type(page.path, project)
    tier = "derived" if "/_derived/" in f"/{page.path}" else "authored"
    built: List[Dict] = []
    trail: Dict[int, str] = {}
    for level, heading, anchor, text in split_sections(page.body, rules.split_at):
        if level:
            trail = {lv: h for lv, h in trail.items() if lv < level}
            trail[level] = heading
        crumbs = [trail[lv] for lv in sorted(trail)]
        if crumbs and crumbs[0].casefold() == title.casefold():
            crumbs = crumbs[1:]
        body = text.strip("\n")
        if len(body.strip()) < rules.min_chars:
            if built:
                prev = built[-1]
                joined = body if not level else f"{'#' * level} {heading}\n\n{body}".rstrip()
                merged = f"{prev['text']}\n\n{joined}".strip("\n")
                if len(merged) <= rules.max_chars:
                    prev["text"] = merged
                    continue
            elif not body.strip():
                continue                        # nothing yet: its heading lives on in the trail
        for part in _cut(body, rules.max_chars) or [body]:
            built.append({"anchor": anchor, "heading": heading or title,
                          "crumbs": crumbs, "text": part})
    return [Section(path=page.path, anchor=row["anchor"], ordinal=ordinal,
                    project=project, title=title, heading=row["heading"],
                    breadcrumb=tuple([project_title, title, *row["crumbs"]]),
                    doc_type=kind, tier=tier, commit=commit, text=row["text"])
            for ordinal, row in enumerate(built)]


def indexed_pages(store: PageStore, registry: Registry) -> Iterator[Tuple[Page, Optional[str]]]:
    """Every page the section index covers, with its project. This repository's
    own records belong to the `self: true` project, or to none without one."""
    names = {project.name for project in registry.active()}
    own = registry.self_project()
    for page in store:
        top = page.path.split("/", 1)[0]
        if "/" in page.path and top in names:
            yield page, top
        elif own_record(page.path):
            yield page, own.name if own else None


def crawled_sources(path: Path = COLLECT_MANIFEST_PATH) -> Dict[str, Dict]:
    """Collect's manifest: project -> what its last crawl read; {} before a crawl."""
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(manifest, dict):
        return {}
    return {name: entry for name, entry in manifest.items() if isinstance(entry, dict)}


def crawled_commits(path: Path = COLLECT_MANIFEST_PATH) -> Dict[str, str]:
    """Each project's crawled commit, from collect's manifest; {} before a crawl."""
    return {name: entry["commit"] for name, entry in crawled_sources(path).items()
            if isinstance(entry.get("commit"), str)}


def chunk_corpus(store: PageStore, registry: Registry,
                 commits: Optional[Dict[str, str]] = None) -> List[Section]:
    """Every indexed page's sections, in path order. `commits`: project -> crawled commit."""
    commits = commits or {}
    titles = {project.name: project.nav_title for project in registry.active()}
    rules = registry.processing.chunk
    sections: List[Section] = []
    for page, project in indexed_pages(store, registry):
        sections.extend(chunk_page(page, project, titles.get(project, "README") if project
                                   else "README", commits.get(project or ""), rules))
    return sections
