"""
The fleet's feature catalog: what every project says it does, as the crawl found it.

The crawl takes Markdown, so a project's feature index (`features/features.yml`,
schema `features/v1`, the hub's verify kit) never reached the corpus, and no
client could ask "which repositories already do X" before building it again.
This module reads each project's index from the same checkout `collect` reads
its pages from, keeps the fields a reader needs, screens every string for
credentials, and writes one diff-stable file:

  context/vault/features.json   `fleet-features/v1`: project -> {file, commit, features: [...]}

  read_index(root, tracked)      one checkout's index → (file, rows, error)
  update_catalog(path, found)    fold one crawl's projects in; a project not crawled keeps its rows
  search(catalog, terms, ...)    ranked features across the fleet (the CLI's `features`, the MCP `find_features`)

The hub's weekly feature review (bamr87/bamr87 docs/FEATURE-REVIEW.md) judges
these indexes; this catalog only reports them. Upstream text stays untrusted:
the MCP server fences it.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

from .redact import redact
from .terms import STOPWORDS

SCHEMA = "fleet-features/v1"
FEATURE_FILES = ("features/features.yml", "docs/features/features.yml", "_data/features.yml")
STATUSES = ("shipped", "partial", "planned", "deprecated", "tbd")
MAX_FEATURES = 300
TEXT_LIMITS = {"title": 160, "description": 600}
_WORD = re.compile(r"[a-z0-9][a-z0-9+#.-]*")


def _clean(value, limit: int) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    text, _ = redact(text)
    return text[:limit].rstrip()


def _list(value) -> List[str]:
    if isinstance(value, list):
        return [_clean(v, 80) for v in value if isinstance(v, (str, int, float)) and str(v).strip()]
    if isinstance(value, (str, int, float)) and str(value).strip():
        return [_clean(value, 80)]
    return []


def normalise(row: Dict) -> Optional[Dict]:
    """One index row → the catalog's shape, or None when it has no id."""
    if not isinstance(row, dict) or not str(row.get("id") or "").strip():
        return None
    status = str(row.get("status") or "").strip()
    out = {
        "id": _clean(row["id"], 40),
        "title": _clean(row.get("title"), TEXT_LIMITS["title"]),
        "description": _clean(row.get("description"), TEXT_LIMITS["description"]),
        "status": status if status in STATUSES else ("tbd" if not status else _clean(status, 20)),
        "surface": _clean(row.get("surface"), 20) or None,
        "prd": _list(row.get("prd")),
        "tags": _list(row.get("tags"))[:12],
        "link": _clean(row.get("link"), 200) or None,
        "docs": _clean(row.get("docs"), 200) or None,
    }
    return out


def read_index(root: Path, tracked: Iterable[str]) -> Tuple[Optional[str], List[Dict], Optional[str]]:
    """(the index's path, its rows, an error) from one checkout; only a git-tracked index is read."""
    # Here, not at the top: the MCP server searches the catalog without PyYAML (PRD NFR3).
    import yaml

    tracked = set(tracked)
    for rel in FEATURE_FILES:
        if rel not in tracked:
            continue
        path = root / rel
        if path.is_symlink() or not path.is_file():
            continue
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8", errors="replace"))
        except yaml.YAMLError as exc:
            return rel, [], f"does not parse: {str(exc).splitlines()[0][:160]}"
        rows = data.get("features") if isinstance(data, dict) else data if isinstance(data, list) else None
        if not isinstance(rows, list):
            return rel, [], "has no `features:` list"
        out = [r for r in (normalise(x) for x in rows[:MAX_FEATURES]) if r]
        return rel, out, None
    return None, [], None


def load(path: Path) -> Dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"schema": SCHEMA, "projects": {}}
    if not isinstance(data, dict) or data.get("schema") != SCHEMA or not isinstance(data.get("projects"), dict):
        return {"schema": SCHEMA, "projects": {}}
    return data


def update_catalog(path: Path, found: Dict[str, Dict], keep: Optional[Iterable[str]] = None) -> Dict:
    """Fold one crawl into the catalog. `found` is project -> {file, commit, features, error}; a project absent from
    it keeps its last rows, and one not in `keep` (when given: the active registry) is dropped. No timestamps: the
    file changes only when an index or its commit does."""
    doc = load(path)
    projects = dict(doc["projects"])
    projects.update(found)
    if keep is not None:
        wanted = set(keep)
        projects = {k: v for k, v in projects.items() if k in wanted}
    ordered = {name: projects[name] for name in sorted(projects)}
    total = sum(len(p.get("features") or []) for p in ordered.values())
    out = {"schema": SCHEMA, "projects_with_index": sum(1 for p in ordered.values() if p.get("file")),
           "features": total, "projects": ordered}
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(out, indent=2, sort_keys=False, ensure_ascii=False) + "\n"
    if not path.is_file() or path.read_text(encoding="utf-8") != text:
        path.write_text(text, encoding="utf-8")
    return out


def _words(text: str) -> List[str]:
    return [w.strip(".-") for w in _WORD.findall(str(text or "").lower()) if len(w.strip(".-")) > 1]


def search(catalog: Dict, terms: List[str], *, status: Optional[str] = None, project: Optional[str] = None,
           limit: int = 10) -> List[Dict]:
    """Features whose id, title, tags or description carry the terms, best first. A title or tag hit weighs 3, an id
    hit 3, a description hit 1; every term must hit somewhere."""
    asked = [t for t in (w for term in terms for w in _words(term)) if t]
    want = [t for t in asked if t not in STOPWORDS] or asked      # "what serves MCP" asks for two words
    if not want:
        return []
    rows: List[Dict] = []
    for name, entry in (catalog.get("projects") or {}).items():
        if project and name != project:
            continue
        for f in entry.get("features") or []:
            if status and f.get("status") != status:
                continue
            title = set(_words(f.get("title"))) | set(_words(" ".join(f.get("tags") or [])))
            desc = set(_words(f.get("description")))
            ident = str(f.get("id") or "").lower()
            score = 0
            for t in want:
                hit = 3 if (t in title or t == ident) else (1 if t in desc else 0)
                if not hit:
                    break
                score += hit
            else:
                rows.append({"project": name, "file": entry.get("file"), "score": score, **f})
    rows.sort(key=lambda r: (-r["score"], r.get("status") != "shipped", r["project"], r["id"]))
    return rows[: max(1, limit)]
