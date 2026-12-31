"""
Documentation coverage: the names a program declares, against its documents.

The other gap checks ask whether a document exists and is well formed. None of
them notices a command, an option or an environment variable that no document
mentions, which is what a sparsely documented repository is short of. This one
reads what the source declares (nothing is imported or run) and looks each
name up in the repository's authored documents:

* `command`, `option` - argparse parsers in Python (`add_parser`,
  `add_argument`), read from the syntax tree;
* `environment` - variables read through `os.environ`, `os.getenv` or
  `process.env`, less the ones the platform sets;
* `config` - keys of a committed example file (`*.example.toml`,
  `.env.example`), commented ones included;
* `metric` - Prometheus names given with their type;
* `script` - the scripts of the root `package.json`.

A name counts as documented when a document shows it as code. A command or an
option must also share that document with its program (and the option with its
command), so another tool's `--json` does not count. A changelog, a PRD and a
backlog record work rather than explain a program, so a mention there does not
count either.

It is a floor, not a verdict: a name that is mentioned can still be explained
badly. What it lists as missing is certain.
"""

import ast
import json
import posixpath
import re
from dataclasses import dataclass
from typing import Dict, Iterable, Iterator, List, Optional, Set, Tuple

from .checks import check
from .finding import Finding

KINDS = ("command", "option", "environment", "config", "metric", "script")
LABELS = {
    "command": "commands", "option": "command-line options",
    "environment": "environment variables", "config": "configuration keys",
    "metric": "exported metrics", "script": "package scripts",
}
MAX_SOURCES = 400           # source files read per repository
MAX_LISTED = 40             # names one finding carries as evidence
WARN_BELOW = 0.5            # under this share documented, a gap is a warning

# Code that is not this program's surface: tests, vendored copies, build output.
SKIP_PARTS = {
    "test", "tests", "spec", "specs", "__tests__", "fixtures", "testdata", "vendor", "vendored",
    "third_party", "node_modules", "dist", "build", "_site", "site-packages", "migrations",
    "archive", "archives", ".archives", "legacy", "docs", "examples",
}
# Copied from the hub byte for byte: documented there, and reported there.
VENDORED = {"tools/unwrap-prose.py", "tools/docs_index.py", "verify/runner.mjs"}
SCRIPT_SUFFIXES = (".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx")
# Documents that record work instead of explaining the program.
RECORDS = re.compile(r"^(changelog|changes|history|prd|backlog|licen[cs]e|copying|notice|attribution)"
                     r"(\.\w+)?$", re.I)
DOCUMENT = re.compile(r"\.(md|markdown|rst|adoc)$", re.I)
# Set by the system, the shell, a runner or a language runtime, not by the reader.
PLATFORM_ENV = re.compile(
    r"^(HOME|PATH|USER|USERNAME|LOGNAME|SHELL|TERM|COLORTERM|COLUMNS|LINES|NO_COLOR|FORCE_COLOR|PWD|"
    r"TMP|TEMP|TMPDIR|LANG|LANGUAGE|TZ|EDITOR|VISUAL|PAGER|DISPLAY|WAYLAND_DISPLAY|HOSTNAME|CI|APPDATA|"
    r"LOCALAPPDATA|USERPROFILE|SYSTEMROOT|COMSPEC|VIRTUAL_ENV|NODE_ENV|FLATPAK_ID|PS1|"
    r"(LC|XDG|HOST_XDG|DBUS|SSH|RUNNER|PYTHON|npm|INVOCATION|JOURNAL|SYSTEMD)_?\w*|"
    r"GITHUB_(?!TOKEN$)\w+)$")
METRIC_NAME = re.compile(r"^[a-z][a-z0-9]*(_[a-z0-9]+)+$")
METRIC_TYPES = {"gauge", "counter", "histogram", "summary"}


@dataclass(frozen=True)
class Declared:
    """One name the program declares, and where."""

    kind: str
    name: str                    # `media add`, `--zone`, `RYUOCTL_ADB`, `screen.unit`
    path: str
    line: int
    program: str = ""            # what a reader types to reach a command or an option
    command: str = ""            # the command an option belongs to

    @property
    def label(self) -> str:
        """The name as a reader would type it."""
        if self.kind in ("command", "option"):
            return " ".join(p for p in (self.program, self.command, self.name) if p)
        return self.name


# --- reading the source ------------------------------------------------------

def _text(node) -> Optional[str]:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def _keyword(call: ast.Call, name: str):
    return next((k.value for k in call.keywords if k.arg == name), None)


def _hidden(call: ast.Call) -> bool:
    """`help=argparse.SUPPRESS`: the author chose not to show it."""
    value = _keyword(call, "help")
    return getattr(value, "attr", getattr(value, "id", "")) == "SUPPRESS"


def _dotted(node) -> str:
    parts: List[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
    return ".".join(reversed(parts))


class _Python(ast.NodeVisitor):
    """
    Follows each parser variable to the command it stands for.

    `sub = p.add_subparsers()` and `m = sub.add_parser("ls")` are assignments,
    so a name maps to a command path and a rebinding (`s = ...` again) moves
    it. Statements are visited in source order, which is the order they run in.
    """

    def __init__(self, path: str) -> None:
        self.path = path
        self.program = posixpath.basename(path)
        if self.program == "__main__.py" or self.program == "cli.py":
            self.program = posixpath.basename(posixpath.dirname(path)) or self.program
        self.parsers: Dict[str, Tuple[str, ...]] = {}
        self.found: List[Declared] = []

    def visit_Assign(self, node: ast.Assign) -> None:
        self.visit(node.value)
        where = self._command_of(node.value)
        for target in node.targets:
            if isinstance(target, (ast.Name, ast.Attribute)):
                if where is None:
                    self.parsers.pop(_dotted(target), None)
                else:
                    self.parsers[_dotted(target)] = where

    def _command_of(self, node) -> Optional[Tuple[str, ...]]:
        """The command path an expression stands for, or None when it is no parser."""
        if isinstance(node, (ast.Name, ast.Attribute)):
            return self.parsers.get(_dotted(node))
        if not isinstance(node, ast.Call):
            return None
        method = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
        if method == "ArgumentParser":
            return ()
        if not isinstance(node.func, ast.Attribute):
            return None
        owner = self._command_of(node.func.value)
        if method == "add_parser" and node.args and _text(node.args[0]):
            return (owner or ()) + (_text(node.args[0]),)
        if method in ("add_subparsers", "add_argument_group", "add_mutually_exclusive_group"):
            return owner or ()
        return None

    def visit_Call(self, node: ast.Call) -> None:
        self.generic_visit(node)
        name = _dotted(node.func)
        method = name.rsplit(".", 1)[-1] or getattr(node.func, "attr", "")
        first = _text(node.args[0]) if node.args else None
        if method == "ArgumentParser":
            prog = _text(_keyword(node, "prog"))
            if prog:
                self.found = [d if not d.program else Declared(d.kind, d.name, d.path, d.line, prog, d.command)
                              for d in self.found]
                self.program = prog
        elif method == "add_parser" and first and not _hidden(node):
            self._add("command", " ".join(self._command_of(node) or (first,)), node, program=self.program)
        elif method == "add_argument" and not _hidden(node):
            flags = [t for t in map(_text, node.args) if t and t.startswith("--")]
            if flags:
                where = self._command_of(node.func.value) or ()
                self._add("option", flags[0], node, program=self.program, command=" ".join(where))
        elif name in ("os.getenv", "getenv", "os.environ.get", "environ.get") and first:
            self._environment(first, node)
        if first and METRIC_NAME.match(first):
            second = _text(node.args[1]) if len(node.args) > 1 else None
            if second in METRIC_TYPES or method.lower() in METRIC_TYPES:
                self._add("metric", first, node)

    def visit_Subscript(self, node: ast.Subscript) -> None:
        self.generic_visit(node)
        # Python 3.8 wraps the key in ast.Index; from 3.9 it is the constant itself.
        key = _text(getattr(node.slice, "value", node.slice)) or _text(node.slice)
        if key and isinstance(node.ctx, ast.Load) and _dotted(node.value) in ("os.environ", "environ"):
            self._environment(key, node)

    def _environment(self, name: str, node) -> None:
        if re.match(r"^[A-Z][A-Z0-9_]+$", name) and not PLATFORM_ENV.match(name):
            self._add("environment", name, node)

    def _add(self, kind: str, name: str, node, program: str = "", command: str = "") -> None:
        self.found.append(Declared(kind, name, self.path, node.lineno, program, command))


def _from_python(path: str, text: str) -> List[Declared]:
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return []                # a template or another version's syntax: nothing to read
    visitor = _Python(path)
    visitor.visit(tree)
    return visitor.found


def _from_script(path: str, text: str) -> Iterator[Declared]:
    for number, line in enumerate(text.splitlines(), 1):
        for match in re.finditer(r"\bprocess\.env(?:\.([A-Z][A-Z0-9_]+)|\[['\"]([A-Z][A-Z0-9_]+)['\"]\])", line):
            name = match.group(1) or match.group(2)
            if not PLATFORM_ENV.match(name):
                yield Declared("environment", name, path, number)


def _from_example(path: str, text: str) -> Iterator[Declared]:
    """Keys of an example file; a commented `# key = value` is a key it offers."""
    section, toml = "", path.endswith(".toml")
    for number, line in enumerate(text.splitlines(), 1):
        bare = re.sub(r"^\s*#\s?", "", line).strip()
        if toml:
            table = re.match(r"^\[{1,2}([\w.-]+)\]{1,2}\s*(#.*)?$", bare)
            if table:
                section = table.group(1)
                continue
            key = re.match(r"^([A-Za-z][\w-]*)\s=\s\S", bare)
            if key:
                yield Declared("config", ".".join(p for p in (section, key.group(1)) if p), path, number)
        else:
            key = re.match(r"^(?:export\s+)?([A-Z][A-Z0-9_]+)=", bare)
            if key and not PLATFORM_ENV.match(key.group(1)):
                yield Declared("environment", key.group(1), path, number)


def _from_package(path: str, text: str) -> Iterator[Declared]:
    try:
        scripts = json.loads(text).get("scripts") or {}
    except (ValueError, AttributeError):
        return
    for name in scripts if isinstance(scripts, dict) else ():
        # npm runs these itself, around the script or the install they are named for.
        if not re.match(r"^(pre|post)|^prepare$", name):
            line = text[:max(text.find(f'"{name}"'), 0)].count("\n") + 1
            yield Declared("script", name, path, line)


def _reader(path: str):
    """The function that reads this file's declarations, or None."""
    parts = path.lower().split("/")
    base = parts[-1]
    if path == "package.json":
        return _from_package
    if path in VENDORED or any(p.startswith(".") for p in parts[:-1]):
        return None              # `.github/`, `.claude/`: automation and agent skills, not the program
    if SKIP_PARTS & set(parts[:-1]) or re.match(r"^(test_.*|.*_test|conftest)\.py$|.*\.(test|spec)\.\w+$", base):
        return None
    if base.endswith(".example.toml") or base in (".env.example", ".env.sample", "example.env", ".env.template"):
        return _from_example
    if base.endswith(".py"):
        return _from_python
    if base.endswith(SCRIPT_SUFFIXES) and not base.endswith((".min.js", ".d.ts")):
        return _from_script
    return None


def _nested_projects(source) -> Tuple[str, ...]:
    """Folders that are programs of their own: they carry their own README and licence."""
    tree = source.tree_set
    return tuple(sorted(
        f"{posixpath.dirname(p)}/" for p in tree
        if "/" in p and posixpath.basename(p) == "LICENSE" and f"{posixpath.dirname(p)}/README.md" in tree))


def declared(source) -> List[Declared]:
    """Every name the repository's own source declares, one row per name."""
    nested = _nested_projects(source)
    paths = [p for p in source.tree if _reader(p) and not p.startswith(nested or ("\0",))]
    paths = sorted(paths, key=lambda p: (p.count("/"), p))[:MAX_SOURCES]
    source.prefetch(paths)
    seen: Set[Tuple[str, ...]] = set()
    out: List[Declared] = []
    for path in paths:
        for item in _reader(path)(path, source.read(path) or ""):
            key = (item.kind, item.program, item.command, item.name)
            if key not in seen:
                seen.add(key)
                out.append(item)
    return sorted(out, key=lambda d: (KINDS.index(d.kind), d.path, d.line, d.name))


# --- reading the documents ---------------------------------------------------

@dataclass
class _Document:
    path: str
    text: str
    code: List[str]              # inline code and the lines of fenced blocks


def _code(text: str) -> List[str]:
    out: List[str] = []
    prose: List[str] = []
    fence = ""
    for line in text.splitlines():
        mark = re.match(r"^\s{0,3}(`{3,}|~{3,})", line)
        if mark and not fence:
            fence = mark.group(1)
        elif mark and mark.group(1)[0] == fence[0] and len(mark.group(1)) >= len(fence):
            fence = ""
        elif fence:
            out.append(line)
        else:
            prose.append(line)
    for match in re.finditer(r"(`+)(.+?)\1", "\n".join(prose), re.S):
        out.append(" ".join(match.group(2).replace("\\|", "|").split()))
    return out


def documents(source) -> List[_Document]:
    """The authored documents a reader of this repository would open."""
    from .framework import inventory          # imported here: framework imports checks too
    nested = _nested_projects(source)
    paths = {doc["path"] for doc in inventory(source)}
    paths |= {p for p in source.tree
              if posixpath.basename(p) in ("README.md", "AGENTS.md", "SCHEMA.md")
              and not p.startswith("docs/") and not SKIP_PARTS & set(p.lower().split("/")[:-1])}
    if "docs/README.md" in source.tree_set:
        paths.add("docs/README.md")
    wanted = sorted(p for p in paths if DOCUMENT.search(p) and not RECORDS.match(posixpath.basename(p))
                    and not p.startswith(nested or ("\0",)))
    source.prefetch(wanted)
    bodies = ((p, source.read(p) or "") for p in wanted)
    return [_Document(p, text, _code(text)) for p, text in bodies if text]


def _word(name: str) -> "re.Pattern":
    return re.compile(rf"(?<![\w-]){re.escape(name)}(?![\w-])")


def _shows_command(doc: _Document, program: str, command: str) -> bool:
    """The command's words in order in one piece of code, after its program or at its start."""
    words = command.split()
    program_word = _word(program)
    for code in doc.code:
        where = program_word.search(code)
        rest = code[where.end():] if where else code
        first = _word(words[0]).search(rest)
        if not first or (not where and first.start() != 0):
            continue
        if all(_word(w).search(rest, first.start()) for w in words[1:]):
            return True
    return False


def _mentioned(item: Declared, docs: Iterable[_Document]) -> bool:
    name, last = _word(item.name), item.name.rsplit(".", 1)[-1]
    leaf = _word(last)
    for doc in docs:
        if last.split()[0] not in doc.text or item.program not in doc.text:
            continue             # the cheap test first: most documents name neither
        if item.kind == "command":
            if _word(item.program).search(doc.text) and _shows_command(doc, item.program, item.name):
                return True
        elif item.kind == "option":
            if (_word(item.program).search(doc.text) and any(name.search(c) for c in doc.code)
                    and (not item.command or _shows_command(doc, item.program, item.command))):
                return True
        elif item.kind == "config":
            # `unit` is a common word: it counts under its section's name, or written `screen.unit`.
            section = item.name.rpartition(".")[0]
            if any(name.search(c) for c in doc.code):
                return True
            if section and re.search(rf"\[{{1,2}}{re.escape(section)}\]", doc.text) \
                    and any(leaf.search(c) for c in doc.code):
                return True
        elif any(name.search(c) for c in doc.code):
            return True
    return False


def coverage(source) -> Dict[str, Dict]:
    """Per kind: how many names are declared, how many are documented, which are not."""
    items = declared(source)
    docs = documents(source) if items else []
    out: Dict[str, Dict] = {}
    for kind in KINDS:
        rows = [d for d in items if d.kind == kind]
        if rows:
            missing = [d for d in rows if not _mentioned(d, docs)]
            out[kind] = {"declared": len(rows), "documented": len(rows) - len(missing), "missing": missing}
    return out


def render(name: str, result: Dict[str, Dict]) -> str:
    """The writer's list: every name no document shows, with the line that declares it."""
    if not result:
        return f"{name}: declares no command, option, variable, configuration key, metric or script"
    total = sum(r["declared"] for r in result.values())
    done = sum(r["documented"] for r in result.values())
    lines = [f"{name}: {done} of {total} declared names are documented ({100 * done // total}%)"]
    for kind, row in result.items():
        lines.append(f"\n{LABELS[kind]}: {row['documented']}/{row['declared']}")
        lines += [f"  {d.label:<44} {d.path}:{d.line}" for d in row["missing"]]
    return "\n".join(lines)


@check("G11", "Every declared name is documented", "gap", "warn", component="structure")
def check_surface(source, ctx) -> List[Finding]:
    out: List[Finding] = []
    for kind, row in coverage(source).items():
        missing = row["missing"]
        if not missing:
            continue
        share = row["documented"] / row["declared"]
        shown = ", ".join(f"`{d.label}`" for d in missing[:5]) + (", …" if len(missing) > 5 else "")
        out.append(Finding(
            check="G11", cls="gap", severity="warn" if share < WARN_BELOW else "info",
            repo=source.name, subject=kind, path=missing[0].path,
            message=f"{len(missing)} of {row['declared']} {LABELS[kind]} appear in no document: {shown}",
            remedy="Describe each where a reader looks for it; `survey --local PATH --coverage` "
                   "lists them with the line that declares them.",
            evidence={"declared": row["declared"], "documented": row["documented"],
                      "missing": [d.label for d in missing[:MAX_LISTED]]},
        ))
    return out
