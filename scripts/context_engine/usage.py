"""
What real agent sessions did with the context: the feedback half of the eval.

The gold questions say whether search finds a page a person chose. This reads
the sessions Claude Code keeps on this machine (`~/.claude/projects`, one JSON
object per line) and says what agents did with the answers they got:

  calls     each README tool's calls, errors and answer sizes
  searches  which returned row the agent opened next. Opening one is the
            reward and its rank is the score, so `mrr` is the same measure as
            the eval's, over real questions. `elsewhere` is a page of the
            searched project that no row had: a likely miss.
  bypass    pages of the corpus the agent read as files, not through the server

`--propose` turns the searches whose outcome is known into rows for
`evals/questions.yml`. A person confirms each before it is added
(evals/SCHEMA.md), so nothing here changes the gate by itself.

Sessions are private. The report is counts and corpus paths; only `--propose`
prints what was asked. Nothing is written and nothing leaves the machine.

    python3 -m scripts.context_engine usage [--days 30] [--propose] [--json]
"""

import json
import re
import statistics
import time
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Set, Tuple

from .config import DOCS_DIR
from .query import load_index

SESSIONS_DIR = Path.home() / ".claude" / "projects"
SERVER = "mcp__readme-context-engine__"
_ROW_ID = re.compile(r'"id":\s*"(docs/[^"]+)"')
# A shell command that prints files, and the Markdown files named in it.
_PRINTS = re.compile(r"(?:^|[;&|(]\s*)(?:cat|head|tail|sed -n|less)\b")
_MARKDOWN = re.compile(r"[\w./~-]+\.md\b")


class Corpus:
    """Finds the corpus page a file on disk was collected from."""

    def __init__(self, docs: Path, projects: Set[str]):
        self.docs, self.projects = docs, projects

    def page(self, name: str, cwd: str = "") -> Optional[str]:
        """
        `…/<project>/<path>` -> `docs/<project>/<path>` when the corpus has that
        page. The innermost folder named like a project decides: a submodule of
        the hub is its own project.
        """
        parts = Path(cwd, Path(name).expanduser()).parts
        for i in range(len(parts) - 2, -1, -1):
            if parts[i] in self.projects:
                rest = [f"dot-{p[1:]}" if p.startswith(".") else p for p in parts[i + 1:]]
                if ".." not in rest and (self.docs / parts[i]).joinpath(*rest).is_file():
                    return "/".join(["docs", parts[i], *rest])
                return None
        return None


def _text(content) -> str:
    if isinstance(content, str):
        return content
    return "".join(str(part.get("text", "")) for part in content or [] if isinstance(part, dict))


def calls_in(session: Path) -> Iterator[Tuple[str, Dict, str, bool, str]]:
    """`(tool, arguments, answer, is_error, cwd)` for each finished call, in order."""
    asked: Dict[str, Tuple[str, Dict, str]] = {}
    with session.open(encoding="utf-8", errors="replace") as lines:
        for line in lines:
            if '"tool_use"' not in line and '"tool_result"' not in line:
                continue
            try:
                record = json.loads(line)
            except ValueError:
                continue    # a session still being written ends mid-line
            message = record.get("message") if isinstance(record, dict) else None
            content = message.get("content") if isinstance(message, dict) else None
            for block in content if isinstance(content, list) else []:
                if not isinstance(block, dict):
                    continue
                if block.get("type") == "tool_use":
                    asked[block.get("id", "")] = (str(block.get("name")), block.get("input") or {},
                                                  str(record.get("cwd") or ""))
                elif block.get("type") == "tool_result" and block.get("tool_use_id") in asked:
                    tool, arguments, cwd = asked.pop(block["tool_use_id"])
                    yield tool, arguments, _text(block.get("content")), bool(block.get("is_error")), cwd


def _pages_read(tool: str, arguments: Dict, cwd: str, corpus: Corpus) -> List[str]:
    if tool == "Read":
        names = [str(arguments.get("file_path") or "")]
    elif tool == "Bash" and _PRINTS.search(str(arguments.get("command") or "")):
        names = _MARKDOWN.findall(arguments["command"])
    else:
        return []
    return [page for page in (corpus.page(name, cwd) for name in names if name) if page]


def read_session(session: Path, corpus: Corpus) -> Dict:
    """One session's calls, searches with their outcome, and reads around the server."""
    calls: List[Dict] = []
    searches: List[Dict] = []
    bypass: List[Dict] = []
    waiting: Optional[Dict] = None    # the last search, until a page is opened
    for tool, arguments, answer, failed, cwd in calls_in(session):
        opened: List[str] = []
        if tool.startswith(SERVER):
            name = tool[len(SERVER):]
            calls.append({"tool": name, "chars": len(answer), "error": failed})
            if name == "search_context" and not failed:
                waiting = {"query": str(arguments.get("query") or ""),
                           "scope": arguments.get("scope") or "cards",
                           "project": arguments.get("project"),
                           "rows": list(dict.fromkeys(_ROW_ID.findall(answer))),
                           "opened": None, "rank": None}
                if waiting["scope"] == "corpus":
                    searches.append(waiting)
            elif name == "get_doc" and not failed:
                path = str(arguments.get("path") or "")
                opened = [path if path.startswith("docs/") else f"docs/{path}"]
        else:
            opened = _pages_read(tool, arguments, cwd, corpus)
            if opened:
                bypass.append({"page": opened[0], "chars": len(answer)})
        if waiting is None or not opened:
            continue
        pages = [row.split("#", 1)[0] for row in waiting["rows"]]
        hits = [waiting["rows"].index(path) if path in waiting["rows"] else pages.index(page)
                for path in opened for page in [path.split("#", 1)[0]] if page in pages]
        if hits:
            waiting.update(opened=waiting["rows"][min(hits)].split("#", 1)[0], rank=min(hits) + 1)
        elif waiting["project"] and opened[0].startswith(f"docs/{waiting['project']}/"):
            waiting["opened"] = opened[0].split("#", 1)[0]
        else:
            continue    # another subject: this search is still waiting for its page
        waiting = None
    return {"calls": calls, "searches": searches, "bypass": bypass}


def usage(sessions: Path = SESSIONS_DIR, days: int = 30, docs: Path = DOCS_DIR,
          projects: Optional[Set[str]] = None) -> Dict:
    """Every session of the last `days` days, added up."""
    corpus = Corpus(docs, set(load_index()["projects"]) if projects is None else projects)
    since = time.time() - days * 86400
    files = [path for path in sorted(sessions.rglob("*.jsonl")) if path.stat().st_mtime >= since]
    read = [read_session(path, corpus) for path in files]
    tools: Dict[str, List[Dict]] = {}
    for call in (call for one in read for call in one["calls"]):
        tools.setdefault(call["tool"], []).append(call)
    searches = [search for one in read for search in one["searches"]]
    ranked = [search["rank"] for search in searches if search["rank"]]
    known = [search for search in searches if search["opened"]]
    around = [row for one in read for row in one["bypass"]]
    pages: Dict[str, int] = {}
    for row in around:
        pages[row["page"]] = pages.get(row["page"], 0) + 1
    return {
        "days": days, "sessions": len(files),
        "sessions_using_server": sum(1 for one in read if one["calls"]),
        "tools": {name: {"calls": len(rows), "errors": sum(row["error"] for row in rows),
                         "median_chars": int(statistics.median(row["chars"] for row in rows)),
                         "max_chars": max(row["chars"] for row in rows)}
                  for name, rows in sorted(tools.items())},
        "searches": {"total": len(searches), "opened_a_row": len(ranked),
                     "elsewhere": len(known) - len(ranked),
                     "no_page_opened": len(searches) - len(known),
                     "mrr": round(sum(1 / rank for rank in ranked) / len(known), 2)
                     if known else None},
        "bypass": {"reads": len(around), "chars": sum(row["chars"] for row in around),
                   "top": sorted(pages.items(), key=lambda row: (-row[1], row[0]))[:10]},
        "known": known,
    }


def proposals(known: List[Dict]) -> List[Dict]:
    """Searches whose page is known, as gold questions for a person to confirm; misses first."""
    rows: Dict[Tuple[str, str], Dict] = {}
    for search in sorted(known, key=lambda row: -(row["rank"] or 99)):
        project = search["project"] or search["opened"].split("/")[1]
        rows.setdefault((search["query"], search["opened"]), {
            "id": f"{project.lower()}-{len(rows) + 1}", "project": project, "scope": "corpus",
            "question": search["query"], "expected_paths": [search["opened"]],
            "rank": search["rank"]})
    return list(rows.values())


def render(report: Dict, propose: bool = False) -> str:
    found, around = report["searches"], report["bypass"]
    lines = [f"Sessions: {report['sessions']} in {report['days']} days, "
             f"{report['sessions_using_server']} used the server"]
    for name, row in report["tools"].items():
        lines.append(f"  {name}: {row['calls']} calls, {row['errors']} errors, "
                     f"median {row['median_chars']:,} characters, largest {row['max_chars']:,}")
    mrr = "no score yet" if found["mrr"] is None else f"MRR {found['mrr']:.2f}"
    lines.append(f"Section searches: {found['total']}, opened a returned row {found['opened_a_row']}, "
                 f"opened a page no row had {found['elsewhere']}, "
                 f"no page opened {found['no_page_opened']} ({mrr})")
    lines.append(f"Read as files instead: {around['reads']} reads of corpus pages, "
                 f"{around['chars']:,} characters")
    lines += [f"  {count} {page}" for page, count in around["top"]]
    if propose:
        lines.append("Candidates for evals/questions.yml. Add one only after checking that the "
                     "page answers the question:")
        for row in proposals(report["known"]):
            where = f"rank {row['rank']}" if row["rank"] else "not returned"
            lines += [f"  - id: {row['id']}    # {where}", f"    project: {row['project']}",
                      f"    scope: {row['scope']}", f"    question: {json.dumps(row['question'])}",
                      "    expected_paths:", f"      - {row['expected_paths'][0]}"]
    return "\n".join(lines) + "\n"
