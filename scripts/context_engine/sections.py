"""
The section index: the lexical leg of stage 7 (ADR 0003 K1, ADR 0005 P2).

Every section `chunk.py` cuts goes into one SQLite FTS5 table in
`.cache/knowledge.db`, a build artifact that is never committed. A build
writes it whole, into a temporary file it then renames, so a reader never
opens half an index; readers open it read-only.

Ranking is BM25 with heavier weights on the page title, the heading trail
and the path than on the text (`WEIGHTS`), multiplied by a prior on the
page's document type (`PRIORS`): agent instructions, READMEs and `docs/` up,
posts, quests and changelogs down. On the gold questions the prior is what
places the expected page in the top five (7 of 8 with it, 2 without; no
choice of column weights moved any of them), so both stay as they are until
a larger gold set can tell them apart.

A query is a list of words: each becomes an FTS5 phrase, so `release-please`
matches those two words side by side, and the phrases are ORed, so a section
that holds more of them ranks higher. Common English words are dropped when
anything else is left. Porter stemming lets `installing` find `install`.
"""

import hashlib
import json
import os
import re
import sqlite3
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence

from .chunk import DOC_TYPES, Section
from .registry import ChunkRules

SCHEMA_VERSION = 1
TOKENIZER = "porter unicode61 remove_diacritics 2"
# Indexed columns, in table order, and their BM25 weights.
COLUMNS = ("title", "headings", "path", "body")
WEIGHTS = (5.0, 3.0, 2.0, 1.0)
PRIORS: Dict[str, float] = {
    "agents": 1.6, "readme": 1.5, "docs": 1.2, "adr": 1.1, "page": 1.0,
    "post": 0.7, "quest": 0.7, "changelog": 0.5,
}
SNIPPET_TOKENS = 24
MAX_LIMIT = 50
STOPWORDS = frozenset(
    "a about an and are as at be by can do does for from has have how i if in "
    "into is it its me my of on or our should that the their them then there "
    "these this to was we what when where which who why will with you your".split())
_WORD = re.compile(r"\w")


class SectionsUnavailable(RuntimeError):
    """No section index to read: not built, or this SQLite has no FTS5."""


def fts5_available() -> bool:
    try:
        sqlite3.connect(":memory:").execute("CREATE VIRTUAL TABLE t USING fts5(x)")
    except sqlite3.OperationalError:
        return False
    return True


def fingerprint(sections: Sequence[Section], rules: ChunkRules) -> str:
    """What the index was built from: the schema, the rules and every section."""
    digest = hashlib.sha256(json.dumps(
        [SCHEMA_VERSION, TOKENIZER, list(WEIGHTS), sorted(PRIORS.items()),
         list(rules.split_at), rules.max_chars, rules.min_chars]).encode("utf-8"))
    for section in sections:
        digest.update(f"\n{section.path}#{section.ordinal}:{section.hash}:"
                      f"{section.doc_type}:{section.commit or ''}".encode("utf-8"))
    return digest.hexdigest()[:16]


def build(sections: Sequence[Section], rules: ChunkRules, path: Path) -> Dict:
    """Write the index for `sections` at `path`. Returns what the manifest records."""
    if not fts5_available():
        raise SectionsUnavailable("this Python's SQLite has no FTS5")
    path.parent.mkdir(parents=True, exist_ok=True)
    scratch = path.with_name(path.name + ".tmp")
    scratch.unlink(missing_ok=True)
    stamp = fingerprint(sections, rules)
    connection = sqlite3.connect(scratch)
    try:
        connection.execute("PRAGMA journal_mode = OFF")
        connection.execute("PRAGMA synchronous = OFF")
        connection.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        connection.execute(
            "CREATE VIRTUAL TABLE sections USING fts5("
            "title, headings, path, body, anchor UNINDEXED, "
            "ordinal UNINDEXED, project UNINDEXED, breadcrumb UNINDEXED, "
            "heading UNINDEXED, doc_type UNINDEXED, tier UNINDEXED, "
            f"commit_sha UNINDEXED, hash UNINDEXED, tokenize = '{TOKENIZER}')")
        connection.executemany(
            "INSERT INTO sections VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ((s.title, " › ".join(s.breadcrumb[2:] or (s.heading,)), s.path, s.text,
              s.anchor, s.ordinal, s.project,
              json.dumps(list(s.breadcrumb), ensure_ascii=False), s.heading,
              s.doc_type, s.tier, s.commit, s.hash) for s in sections))
        connection.execute("INSERT INTO sections(sections) VALUES ('optimize')")
        pages = len({s.path for s in sections})
        summary = {"schema_version": SCHEMA_VERSION, "fingerprint": stamp,
                   "sections": len(sections), "pages": pages}
        connection.executemany("INSERT INTO meta VALUES (?, ?)",
                               ((key, json.dumps(value)) for key, value in summary.items()))
        connection.commit()
    finally:
        connection.close()
    os.replace(scratch, path)
    return summary


def _open(path: Path) -> sqlite3.Connection:
    if not path.is_file():
        raise SectionsUnavailable(
            "the section index is not built: run `python3 -m scripts.context_engine build`")
    return sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)


def status(path: Path) -> Dict:
    """What an index at `path` holds, from its own record; `present: false` without one."""
    try:
        connection = _open(path)
    except SectionsUnavailable:
        return {"present": False}
    try:
        meta = {key: json.loads(value)
                for key, value in connection.execute("SELECT key, value FROM meta")}
    except sqlite3.DatabaseError:
        return {"present": False}
    finally:
        connection.close()
    return {"present": True, **meta}


def match_expression(query: str) -> str:
    """User words -> an FTS5 query: one quoted phrase per word, ORed."""
    words = [w.strip(".,;:!?()[]{}<>'\"") for w in query.split()]
    words = [w for w in words if _WORD.search(w)]
    kept = [w for w in words if w.casefold() not in STOPWORDS] or words
    phrases = []
    for word in kept:
        phrase = '"' + word.replace('"', '""') + '"'
        if phrase not in phrases:
            phrases.append(phrase)
    return " OR ".join(phrases)


def search(query: str, path: Path, project: Optional[str] = None,
           doc_type: Optional[str] = None, limit: int = 10) -> List[Dict]:
    """The sections that best answer `query`, best first."""
    expression = match_expression(query)
    if not expression:
        return []
    if doc_type is not None and doc_type not in DOC_TYPES:
        raise ValueError(f"unknown doc_type {doc_type!r} (known: {', '.join(DOC_TYPES)})")
    prior = "CASE doc_type " + " ".join(
        f"WHEN '{kind}' THEN {weight}" for kind, weight in PRIORS.items()) + " ELSE 1.0 END"
    weights = ", ".join(str(w) for w in WEIGHTS)
    where, params = ["sections MATCH ?"], [expression]
    if project is not None:
        where.append("project = ?")
        params.append(project)
    if doc_type is not None:
        where.append("doc_type = ?")
        params.append(doc_type)
    limit = max(1, min(MAX_LIMIT, int(limit)))
    # A long section is cut into parts that share its anchor: ask for more
    # rows than needed and keep each section's best part.
    params.append(limit * 3)
    sql = (
        "SELECT path, anchor, ordinal, project, breadcrumb, heading, title, doc_type, "
        f"tier, commit_sha, hash, snippet(sections, 3, '**', '**', '…', {SNIPPET_TOKENS}), "
        f"bm25(sections, {weights}) * ({prior}) AS rank "
        f"FROM sections WHERE {' AND '.join(where)} ORDER BY rank, path, ordinal LIMIT ?")
    connection = _open(path)
    try:
        rows = connection.execute(sql, params).fetchall()
    except sqlite3.OperationalError as exc:
        raise SectionsUnavailable(f"the section index cannot answer: {exc}") from exc
    finally:
        connection.close()
    found: Dict[str, Dict] = {}
    for row in rows:
        page, anchor = row[0], row[1]
        key = f"docs/{page}#{anchor}" if anchor else f"docs/{page}"
        if key not in found and len(found) < limit:
            found[key] = _row(key, row)
    return list(found.values())


def _row(key: str, row: Sequence) -> Dict:
    (page, anchor, ordinal, project_name, breadcrumb, heading, title, kind,
     tier, commit, digest, snippet, rank) = row
    return {
        "id": key,
        "type": "section",
        "score": round(-rank, 3),
        "project": project_name,
        "path": f"docs/{page}",
        "anchor": anchor,
        "ordinal": ordinal,
        "title": title,
        "heading": heading,
        "breadcrumb": json.loads(breadcrumb),
        "doc_type": kind,
        "tier": tier,
        "commit": commit,
        "hash": digest,
        "snippet": snippet,
    }


def merge(first: Iterable[Dict], second: Iterable[Dict], limit: int, k: int = 60) -> List[Dict]:
    """Reciprocal rank fusion of two rankings; on a tie the first list's row leads."""
    scored: Dict[str, List] = {}
    for weight_order, rows in enumerate((first, second)):
        for rank, row in enumerate(rows, start=1):
            key = f"{row.get('type')}:{row.get('id')}"
            entry = scored.setdefault(key, [0.0, weight_order, rank, row])
            entry[0] += 1.0 / (k + rank)
    ordered = sorted(scored.values(), key=lambda e: (-e[0], e[1], e[2]))
    return [entry[3] for entry in ordered[:limit]]
