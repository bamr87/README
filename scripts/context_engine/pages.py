"""
The page store: docs/ read once, through the one front-matter parser.

`parse_front_matter` is the only place a page's leading `---` block is split
from its body: in the engine (collect, the vault, the extractor, the
navigator, `get_doc`, the eval and the survey) and in the validate-stage
scripts alike, so no two readers can take the same page two ways.

`PageStore` holds every Markdown file under a root, read once. A build opens
one and refreshes it before each stage that reads the corpus. A refresh lists
the tree and re-reads only the pages whose size or modification time moved,
so each stage still sees docs/ as it is on disk when the stage starts, as it
did when every stage scanned for itself, and a page nobody changed is neither
read nor parsed again.

A page's text is what `Path.read_text(encoding="utf-8", errors="replace")`
returns: universal newlines, undecodable bytes replaced. Its size is its size
on disk.

PyYAML is imported where a block is parsed, not when this module loads: the
MCP server reaches this module through `query.py` and runs on the standard
library alone (PRD NFR3). `page_body` is the one read it needs.
"""

import re
import stat
import time
from pathlib import Path
from typing import Dict, Iterator, List, NamedTuple, Optional, Tuple

from .config import DOCS_DIR

# A leading `---` line, then the block, then the first line that is `---`
# alone (trailing spaces allowed), or the end of the text. The block may be
# empty.
_FENCES = re.compile(r"\A---[ \t]*\n(?:(.*?)\n)?---[ \t]*(?:\n|\Z)", re.S)
# A block that starts like a mapping: blank lines and comments, then `key:`, or
# nothing at all. Only `page_body` asks, and only where PyYAML is missing.
_MAPPING_START = re.compile(r"(?:[ \t]*(?:#[^\n]*)?\n)*(?:[\w\"'][^\n:]*:(?:\s|\Z)|[ \t]*(?:#[^\n]*)?\Z)")
# A page read less than this long after it was last modified may change again
# without its modification time moving, on a filesystem that keeps whole or
# even seconds (HFS+, FAT). Such a page is read again at the next refresh.
RACY_NS = 2_000_000_000


class FrontMatter(NamedTuple):
    """What a page's leading `---` block holds."""

    meta: Dict              # the mapping; {} when the page has none
    body_start: int         # where the body starts; 0 when the page has no front matter
    block: Optional[str]    # the text between the fences; None when there are no fences
    fence_end: int          # where the closing fence's line ends; 0 when there are no fences
    error: str              # why a fenced block is not front matter; "" when it is


def _load(block: str):
    """
    The block as YAML, or ValueError saying why it is not.

    libyaml when PyYAML has it, about eight times faster. It refuses a few
    things the pure-Python loader takes (JSON-style surrogate escapes such as
    "\\ud83d"), so a block it refuses is read again by the pure-Python loader:
    every block parses exactly as `yaml.safe_load` parses it, with or without
    libyaml.
    """
    import yaml

    fast = getattr(yaml, "CSafeLoader", None)
    if fast is not None:
        try:
            return yaml.load(block, Loader=fast)
        except (yaml.YAMLError, ValueError):
            pass
    try:
        return yaml.load(block, Loader=yaml.SafeLoader)
    except yaml.YAMLError as exc:
        raise ValueError(str(exc)) from exc


def parse_front_matter(text: str) -> FrontMatter:
    """
    Split a page's front matter from its body.

    A fenced block that is not valid YAML, or holds something other than a
    mapping, is not front matter: the page reads as having none and the block
    stays in its body, so nothing is lost, and `error` says why for the
    validate stage (`scripts/check_frontmatter.py`). An empty block is front
    matter with no keys.
    """
    match = _FENCES.match(text)
    if not match:
        return FrontMatter({}, 0, None, 0, "")
    block = match.group(1) or ""
    try:
        data = _load(block)
    except ValueError as exc:
        reason = " ".join(str(exc).split())
        return FrontMatter({}, 0, block, match.end(), f"invalid YAML: {reason}")
    if data is None:
        return FrontMatter({}, match.end(), block, match.end(), "")
    if not isinstance(data, dict):
        return FrontMatter({}, 0, block, match.end(),
                           f"not a mapping: {type(data).__name__}")
    return FrontMatter(data, match.end(), block, match.end(), "")


def split_front_matter(text: str) -> Tuple[Dict, str]:
    """A page's front matter and its body (see `parse_front_matter`)."""
    front = parse_front_matter(text)
    return front.meta, text[front.body_start:]


def page_body(text: str) -> str:
    """
    A page's body, for a reader that needs nothing else (`get_doc`).

    The same body `split_front_matter` gives. Without PyYAML the block cannot
    be parsed, so it is front matter when it starts like a mapping. `collect`
    writes a valid block on every page it keeps, so the two readings agree on
    the whole corpus, and a test holds them to it.
    """
    try:
        return split_front_matter(text)[1]
    except ModuleNotFoundError:
        match = _FENCES.match(text)
        if match and _MAPPING_START.match(match.group(1) or ""):
            return text[match.end():]
        return text


def decode(raw: bytes) -> str:
    """Bytes as `Path.read_text(encoding="utf-8", errors="replace")` reads them."""
    return raw.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")


class Page:
    """One Markdown file: its text, its size on disk and its front matter."""

    __slots__ = ("path", "text", "size", "_front")

    def __init__(self, path: str, text: str, size: int):
        self.path = path            # relative to the store's root, `/`-separated
        self.text = text
        self.size = size
        self._front: Optional[FrontMatter] = None

    @property
    def front(self) -> FrontMatter:
        """Parsed on first use, once. Its `meta` is shared: read it, never change it."""
        if self._front is None:
            self._front = parse_front_matter(self.text)
        return self._front

    @property
    def meta(self) -> Dict:
        return self.front.meta

    @property
    def body(self) -> str:
        return self.text[self.front.body_start:]

    def __repr__(self) -> str:
        return f"Page({self.path!r}, {self.size} bytes)"


def read_page(path: Path, rel: str = "") -> Page:
    """One file as a page, outside any store."""
    raw = path.read_bytes()
    return Page(rel or path.name, decode(raw), len(raw))


def _path_order(rel: str) -> List[str]:
    """Folder by folder, the order `sorted(Path.rglob(...))` gives."""
    return rel.split("/")


class PageStore:
    """
    Every `*.md` file under `root` (or only under `root/scope`), read once.

    Paths are relative to `root`. Pages come back in path order, folder by
    folder, which is the order every reader used when it walked the tree.
    """

    def __init__(self, root: Path = DOCS_DIR, scope: str = ""):
        self.root = Path(root)
        self.scope = scope.strip("/")
        self._pages: Dict[str, Page] = {}
        self._stamps: Dict[str, Tuple[int, int, int]] = {}   # size, mtime_ns, read at
        self.reads = 0                                       # files read, all refreshes
        self.refresh()

    def refresh(self) -> int:
        """Match the disk: read new and changed pages, drop deleted ones. Returns files read."""
        base = self.root / self.scope if self.scope else self.root
        found = []
        for path in base.rglob("*.md") if base.is_dir() else ():
            try:
                info = path.stat()
            except OSError:
                continue
            if stat.S_ISREG(info.st_mode):
                found.append((path.relative_to(self.root).as_posix(), path, info))
        found.sort(key=lambda item: _path_order(item[0]))

        pages: Dict[str, Page] = {}
        stamps: Dict[str, Tuple[int, int, int]] = {}
        read = 0
        for rel, path, info in found:
            stamp = self._stamps.get(rel)
            if stamp is not None and stamp[:2] == (info.st_size, info.st_mtime_ns) \
                    and stamp[2] - info.st_mtime_ns >= RACY_NS:
                pages[rel], stamps[rel] = self._pages[rel], stamp
                continue
            started = time.time_ns()
            try:
                raw = path.read_bytes()
            except OSError:
                continue
            read += 1
            page = Page(rel, decode(raw), len(raw))
            old = self._pages.get(rel)
            if old is not None and old.text == page.text:
                page = old                      # same text: keep what was parsed
            pages[rel] = page
            stamps[rel] = (info.st_size, info.st_mtime_ns, started)
        self._pages, self._stamps = pages, stamps
        self.reads += read
        return read

    def get(self, rel: str) -> Optional[Page]:
        return self._pages.get(rel)

    def pages(self, under: str = "") -> List[Page]:
        """Every page, or those inside the folder `under` (relative to the root)."""
        if not under:
            return list(self._pages.values())
        prefix = under.strip("/") + "/"
        return [page for rel, page in self._pages.items() if rel.startswith(prefix)]

    def __iter__(self) -> Iterator[Page]:
        return iter(list(self._pages.values()))

    def __len__(self) -> int:
        return len(self._pages)

    def __contains__(self, rel: object) -> bool:
        return rel in self._pages
