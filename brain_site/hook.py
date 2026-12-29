"""
MkDocs hook: the site side of the second brain.

docs/ stays a plain Obsidian vault; this hook makes the published site read it
the same way. It reads the graph the engine wrote (context/vault/graph.json) and
resolves links with the engine's Resolver, so the site cannot disagree with the
vault. It converts [[wikilinks]], callouts and Jekyll's Liquid links, says so on
a page that moved or has no text of its own, gives every page an address, lists
the projects beside the home page, adds a backlinks panel to each page, and publishes the graph and the browser assets: the views in brain.js
and the workspace in workspace.js, which reads the same graph and the pages
this hook renders.
"""

import html
import json
import posixpath
import re
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from mkdocs.structure.files import File, InclusionLevel
from mkdocs.structure.nav import Link, Navigation, Section

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from brain_site import explorer, views  # noqa: E402
from scripts.context_engine.config import (  # noqa: E402
    BROWSE_DIR, GRAPH_PATH, NAV_DIR, NAV_FLEET_PATH, page_stem,
)
from scripts.context_engine.registry import Registry, load_registry  # noqa: E402
from scripts.context_engine.vault import (  # noqa: E402
    LIQUID, MD_LINK, Resolver, WIKILINK, looks_like_link, map_prose, notes_from_graph, parse_wikilink,
    plain_url,
)

ASSETS = Path(__file__).parent / "assets"
PUBLISHED = "assets/brain"
STYLES = ("brain.css", "workspace.css")
# In load order: brain.js draws with graph-logic.js, and workspace.js registers its
# view with brain.js. The graph engine
# (graph-engine.bundle.js) is published too, but brain.js loads it only on a page
# that draws a graph.
SCRIPTS = ("graph-logic.js", "brain.js", "workspace.js")
PANEL_LIMIT = 40
_CALLOUT = re.compile(r"^(>[ \t]*)\[!(\w+)\]([+-]?)[ \t]*(.*)$")
# Obsidian callout type -> Material admonition type.
CALLOUT_TYPES = {
    "summary": "abstract", "tldr": "abstract", "hint": "tip", "important": "tip",
    "check": "success", "done": "success", "help": "question", "faq": "question",
    "caution": "warning", "attention": "warning", "fail": "failure", "missing": "failure",
    "error": "danger", "cite": "quote",
}

ATLAS_SLOT = '<div class="brain-view" data-brain-view="atlas"></div>'

_UNSEEN = re.compile(r"\{%-?\s*comment\b.*?endcomment\s*-?%\}|<!--.*?-->|<(script|style)\b.*?</\1>",
                     re.S | re.I)
LIQUID_IMAGE = re.compile(r"!\[([^\[\]\n]*)\]\(\s*\{\{[^{}\n]*\}\}[^()\n]*\)")
state: Dict = {"beside": {}, "graph": None, "resolver": None, "incoming": {}, "outgoing": {}, "urls": {},
               "navs": [], "colours": {}}


def _load_navs() -> list:
    """(name, tree) for every navigable corpus, in registry order; empty when the engine has not built."""
    if not NAV_FLEET_PATH.is_file():
        return []
    order = json.loads(NAV_FLEET_PATH.read_text(encoding="utf-8")).get("order") or []
    navs = []
    for name in order:
        path = NAV_DIR / f"{name}.json"
        if path.is_file():
            navs.append((name, json.loads(path.read_text(encoding="utf-8"))))
    return navs


def on_config(config):
    if not GRAPH_PATH.is_file():
        raise SystemExit(f"{GRAPH_PATH} not found: run `python3 -m scripts.context_engine build`")
    graph = json.loads(GRAPH_PATH.read_text(encoding="utf-8"))
    incoming: Dict[str, List[int]] = {}
    outgoing: Dict[str, List[int]] = {}
    nodes = graph["nodes"]
    for source, target in graph["edges"]:
        outgoing.setdefault(nodes[source]["path"], []).append(target)
        incoming.setdefault(nodes[target]["path"], []).append(source)
    navs = _load_navs()
    state.update(graph=graph, resolver=Resolver(notes_from_graph(graph)),
                 incoming=incoming, outgoing=outgoing, navs=navs, repos=repo_groups(load_registry()),
                 colours=site_palette(Path(config["docs_dir"]), [name for name, _ in navs]))
    config.extra_css.extend(f"{PUBLISHED}/{name}" for name in STYLES)
    config.extra_javascript.extend(f"{PUBLISHED}/{name}" for name in SCRIPTS)
    return config


def repo_groups(registry: Registry) -> dict[str, dict]:
    """What the graph can group repositories by: the registry's `kind`, and the site tab they share."""
    return {project.name: {"kind": project.kind, **({"tab": project.nav.tab} if project.nav.tab else {})}
            for project in registry.projects}


def site_palette(docs_dir: Path, order: list[str]) -> dict[str, str]:
    """Each repository's colour: the vault's Obsidian colour groups, so the site and the app agree.

    The engine writes those groups only for repositories with a corpus; one it has not
    built yet falls back to the registry order the groups would have used.
    """
    settings = docs_dir / ".obsidian" / "graph.json"
    if settings.is_file():
        palette = views.obsidian_colours(json.loads(settings.read_text(encoding="utf-8")))
        if palette:
            return palette
    return views.colours(order)


def graph_payload(graph: dict, urls: dict[str, str], navs: list | None = None,
                  palette: dict[str, str] | None = None,
                  repos: dict[str, dict] | None = None) -> dict:
    """The graph as the browser gets it: short keys, and only notes with a page.

    Each note carries where the constellation puts it (`x`, `y`) and how many
    notes it links with either way (`d`: a pair that links both ways counts
    once); `clusters` are the repositories' circles and `colours` the palette.
    `repos` adds to a cluster what the reader can group it by (`repo_groups`).
    `fingerprint` names the build of the vault, so a reader can tell which one a
    deployed site is showing.
    """
    palette = palette or {}
    keep = {i: n for i, n in enumerate(graph["nodes"]) if n["path"] in urls}
    index = {old: new for new, old in enumerate(sorted(keep))}
    edges = [[index[a], index[b]] for a, b in graph["edges"] if a in index and b in index]
    kept = [keep[i] for i in sorted(keep)]
    degree = [0] * len(kept)
    for a, b in {(min(a, b), max(a, b)) for a, b in edges if a != b}:
        degree[a] += 1
        degree[b] += 1
    layout = views.constellation(kept, degree)
    titles = {name: nav.get("title") or name for name, nav in navs or []}
    spoken = views.languages(node["path"] for node in kept)
    nodes = []
    for node, (x, y), d in zip(kept, layout["positions"], degree, strict=True):
        row = {"t": node["title"], "p": node["project"], "k": node["kind"],
               "u": urls[node["path"]], "s": node["summary"],
               "g": node["tags"], "f": node["path"], "w": node["words"], "x": x, "y": y, "d": d}
        repo = posixpath.splitext(posixpath.basename(node["path"]))[0]
        if node["kind"] == "project" and repo in palette:
            row["c"] = palette[repo]   # a project note wears its repository's colour
        if node["path"] in spoken:
            row["l"] = spoken[node["path"]]   # a translation; the graph hides them until asked
        nodes.append(row)
    return {
        "fingerprint": graph.get("fingerprint", ""),
        "nodes": nodes,
        "edges": edges,
        "colours": palette,
        "concept": views.CONCEPT,
        "neutral": views.NEUTRAL,
        "clusters": [{**c, "t": titles.get(c["p"], c["p"] or "(root)"), **(repos or {}).get(c["p"], {})}
                     for c in layout["clusters"]],
    }


def second_addresses(paths: Iterable[str]) -> Dict[str, str]:
    """README.md pages whose address another page holds -> the address they get instead.

    `a/README.md` is served at `a/`, and so are `a/index.md` and `a.md`. MkDocs
    drops the README beside an index and lets the other pair overwrite each other.
    """
    paths = set(paths)
    return {path: f"{path[:-3]}/index.html" for path in sorted(paths)
            if path.endswith("/README.md")
            and {f"{path[:-9]}index.md", f"{path[:-10]}.md"} & paths}


def _give_addresses(files, config) -> Dict[str, str]:
    """Publish the pages `second_addresses` names; returns {the page holding the address: README}."""
    present = {f.src_uri: f for f in files.documentation_pages()}
    beside = {}
    for path, dest in second_addresses(n["path"] for n in state["graph"]["nodes"]).items():
        holder = next((p for p in (f"{path[:-9]}index.md", f"{path[:-10]}.md") if p in present), None)
        if not holder or (config.exclude_docs and config.exclude_docs.match_file(path)):
            continue
        if path in present:
            files.remove(present[path])
        files.append(File(path, config.docs_dir, config.site_dir, config.use_directory_urls,
                          dest_uri=dest, inclusion=InclusionLevel.NOT_IN_NAV))
        beside[holder] = path
    return beside


def on_files(files, config):
    state["beside"] = _give_addresses(files, config)
    for asset in sorted(ASSETS.iterdir()):
        files.append(File.generated(config, f"{PUBLISHED}/{asset.name}",
                                    abs_src_path=str(asset)))
    state["urls"] = {f.src_uri: f.url for f in files.documentation_pages()}
    payload = graph_payload(state["graph"], state["urls"], state["navs"], state["colours"],
                            state["repos"])
    files.append(File.generated(config, f"{PUBLISHED}/graph.json",
                                content=json.dumps(payload, ensure_ascii=False,
                                                   separators=(",", ":"))))
    # The Gephi Lite explorer, when scripts/build_gephi_lite.sh has built the app.
    for path, body in explorer.files(payload, config.site_url or "").items():
        source = {"abs_src_path": str(body)} if isinstance(body, Path) else {"content": body}
        files.append(File.generated(config, path, inclusion=InclusionLevel.NOT_IN_NAV, **source))
    return files


def _relative(target: str, source: str) -> str:
    return posixpath.relpath(target, posixpath.dirname(source) or ".")


def render_wikilinks(markdown: str, source: str, resolver: Resolver) -> str:
    """[[target#anchor|label]] -> a Markdown link MkDocs can validate and rewrite."""
    def repl(match: "re.Match[str]") -> str:
        target, anchor, alias = parse_wikilink(match.group(2))
        if not looks_like_link(target):
            return match.group(0)
        found = resolver.resolve(target, source)
        label = (alias or target).replace("[", "(").replace("]", ")")
        if not found:
            return f'<span class="brain-unresolved" title="No note yet">{html.escape(label)}</span>'
        href = _relative(found, source).replace(" ", "%20").replace(")", "%29")
        if anchor:
            href += "#" + re.sub(r"[^\w-]+", "-", anchor.lower()).strip("-")
        return f"[{label}]({href})"
    return map_prose(markdown, lambda block: WIKILINK.sub(repl, block))


def render_callouts(markdown: str) -> str:
    """Obsidian callouts -> Material admonitions."""
    lines = markdown.split("\n")
    out: List[str] = []
    i = 0
    while i < len(lines):
        match = _CALLOUT.match(lines[i])
        if not match:
            out.append(lines[i])
            i += 1
            continue
        kind = match.group(2).lower()
        kind = CALLOUT_TYPES.get(kind, kind)
        fold = {"+": "???+", "-": "???"}.get(match.group(3), "!!!")
        title = match.group(4).strip().replace('"', "'")
        out.append(f'{fold} {kind} "{title}"' if title else f"{fold} {kind}")
        out.append("")
        i += 1
        while i < len(lines) and lines[i].startswith(">"):
            out.append("    " + lines[i][1:].lstrip())
            i += 1
        out.append("")
    return "\n".join(out)


def render_liquid(markdown: str, source: str, resolver: Resolver) -> str:
    """Jekyll's links -> Markdown links, and its other tags kept from splitting table rows.

    `[label]({{ '/path/' | relative_url }})` is not a link to Markdown, and in a
    table its pipe starts a new column. A page the vault lacks leaves its label.
    """
    def link(match: "re.Match[str]") -> str:
        label, url = match.group(1), match.group(2)
        if not LIQUID.search(url):
            return match.group(0)
        plain = plain_url(url)
        found = resolver.resolve_url(url, source)
        if found:
            anchor = plain.partition("#")[2]
            target = _relative(found, source).replace(" ", "%20").replace(")", "%29")
            return f"[{label}]({target}{'#' + anchor if anchor else ''})"
        if plain.startswith(("https://", "http://")):
            return f"[{label}]({plain})"
        return f'<span class="brain-unresolved" title="Not in the vault">{label}</span>'

    def prose(block: str) -> str:
        block = LIQUID_IMAGE.sub(
            r'<span class="brain-unresolved" title="Image not in the vault">\1</span>', block)
        lines = MD_LINK.sub(link, block).split("\n")
        return "\n".join(LIQUID.sub(lambda m: m.group(0).replace("|", "&#124;"), line)
                         if line.lstrip().startswith("|") else line for line in lines)
    return map_prose(markdown, prose)


def stand_in(markdown: str, meta: Dict, source: str, resolver: Resolver) -> str:
    """What a crawled page without text says instead of nothing.

    Two kinds have none: a redirect (`redirect_to` and no body), and a page its
    own site fills from a layout or a loop. The second kind's template code is
    dropped, because nothing here can run it.
    """
    if not meta.get("source_url"):
        return markdown
    text = _UNSEEN.sub("", markdown)
    text = re.sub(r"<[^>]*>|^\s*#.*$", "", LIQUID.sub("", text), flags=re.M)
    if re.search(r"\w", text):
        return markdown
    moved = meta.get("redirect_to")
    moved = str((moved[0] if isinstance(moved, list) and moved else moved) or "").strip()
    found = resolver.resolve_url(moved, source) if moved else None
    if found:
        target = _relative(found, source).replace(" ", "%20")
        note = f'!!! info "This page moved"\n\n    It is now [{posixpath.splitext(found)[0]}]({target}).'
    elif re.match(r"https?://[^\s<>()]+$", moved):
        note = f'!!! info "This page moved"\n\n    It is now at <{moved}>.'
    else:
        note = ('!!! note "This page has no text of its own"\n\n    Its own site fills it in from a layout '
                "or a list when it is built. The source link below shows what the repository holds.")
    return note if LIQUID.search(markdown) else f"{markdown.rstrip()}\n\n{note}\n"


def on_page_markdown(markdown, page, config, files):
    resolver, path = state["resolver"], page.file.src_uri
    markdown = stand_in(markdown, page.meta, path, resolver)
    return render_callouts(render_liquid(render_wikilinks(markdown, path, resolver), path, resolver))


def _link_list(indices: List[int], page_url: str) -> str:
    nodes = state["graph"]["nodes"]
    rows = sorted({i for i in indices if nodes[i]["path"] in state["urls"]},
                  key=lambda i: nodes[i]["title"].casefold())
    items = []
    for i in rows[:PANEL_LIMIT]:
        href = posixpath.relpath(state["urls"][nodes[i]["path"]] or ".", page_url or ".")
        items.append(f'<li><a href="{html.escape(href)}/">{html.escape(nodes[i]["title"])}</a>'
                     f'<span class="brain-origin">{html.escape(nodes[i]["project"])}</span></li>')
    more = len(rows) - PANEL_LIMIT
    if more > 0:
        items.append(f'<li class="brain-more">and {more} more</li>')
    return f"<ul>{''.join(items)}</ul>"


def _href(path: str, page_url: str) -> str | None:
    url = state["urls"].get(path)
    if url is None:
        return None
    return posixpath.relpath(url or ".", page_url or ".") + "/"


def _illustrate(content: str, page) -> str:
    """The Atlas on its page; a repository's emblem under the H1 of its project note."""
    link = lambda target: _href(target, page.url)  # noqa: E731
    if ATLAS_SLOT in content:
        svg = views.fleet_atlas(state["navs"], state["colours"], link)
        return content.replace(ATLAS_SLOT, f'<div class="brain-view" data-brain-view="atlas">{svg}</div>')
    if page.meta.get("kind") == "project":
        stem = posixpath.splitext(posixpath.basename(page.file.src_uri))[0]
        name = next((known for known, _ in state["navs"] if page_stem(known) == stem), stem)
        nav = dict(state["navs"]).get(name)
        emblem = nav and views.project_emblem(nav, state["colours"].get(name, views.NEUTRAL), link)
        if emblem and "</h1>" in content:
            figure = (f'<figure class="atlas-emblem">{emblem}<figcaption>{html.escape(nav.get("title") or name)}'
                      " by section: each wedge is a folder of its documentation, sized by pages. "
                      "Select one to open it.</figcaption></figure>")
            return content.replace("</h1>", "</h1>" + figure, 1)
    return content


def _landing(item):
    """The page a nav entry opens: itself, its section's own page, or the first page under it."""
    if item.is_page:
        return item
    children = item.children or []
    return (next((c for c in children if c.is_page and c.is_index), None)
            or next((page for page in map(_landing, children) if page), None))


def home_nav(nav: Navigation, projects: Iterable[str]) -> Navigation:
    """The nav as the home page shows it: Home becomes a section that lists every tab.

    The theme's sidebar holds the current tab's section, and Home is one page, so
    the sidebar beside it was empty. A tab that is one project joins "Projects";
    any other is a group of links to what it holds. The tabs stay as they are.
    """
    projects, groups, single = set(projects), [], Section("Projects", [])
    for tab in nav.items:
        if not tab.is_section:
            continue
        landing = _landing(tab)
        if landing is None:
            continue
        own = landing if landing in tab.children else None
        corpora = {_landing(c).file.src_uri.split("/")[0] for c in tab.children if _landing(c)}
        if len(corpora) == 1 and corpora <= projects:
            if not single.children:
                groups.append(single)
            single.children.append(Link(tab.title, landing.url))
            continue
        children = tab.children
        if corpora == {BROWSE_DIR.name} and own:
            children = [own]                    # it repeats every project; its first page lists them
        links = []
        for child in children:
            page = _landing(child)
            # A folder without a page of its own is listed on the tab's page, when there is one.
            if page and (child.is_page or page.is_index or not own):
                links.append(Link(child.title, page.url))
        groups.append(Section(tab.title, links))
    home = Section(nav.homepage.title, [nav.homepage, *groups])
    home.active = True
    return Navigation([home if item is nav.homepage else item for item in nav.items], nav.pages)


def on_page_context(context, page, config, nav):
    if page.is_homepage and page in nav.items:
        context["nav"] = home_nav(nav, (name for name, _ in state["navs"]))
    return context


def on_page_content(content, page, config, files):
    path = page.file.src_uri
    content = _illustrate(content, page)
    if explorer.available():
        content = explorer.link_from_graph_page(content)
    if page.meta.get("kind") == "map" and page.meta.get("hide"):
        return content
    back = state["incoming"].get(path, [])
    out = state["outgoing"].get(path, [])
    source = page.meta.get("source_url")
    origin = ""
    if isinstance(source, str) and source.startswith("https://github.com/"):
        repo = page.meta.get("source_repo", "")
        origin = f'<p class="brain-source">Source: <a href="{html.escape(source)}">{html.escape(str(repo))}</a></p>'
    readme = _href(state["beside"].get(path, ""), page.url)
    if readme:
        origin += f'<p class="brain-source">In the same folder: <a href="{html.escape(readme)}">README</a></p>'
    sections = []
    if back:
        sections.append(f"<details open><summary>Backlinks ({len(set(back))})</summary>"
                        f"{_link_list(back, page.url)}</details>")
    if out:
        sections.append(f"<details><summary>Outgoing links ({len(set(out))})</summary>"
                        f"{_link_list(out, page.url)}</details>")
    if not sections and not origin:
        return content
    return (content + f'<aside class="brain-panel" data-brain-path="{html.escape(path)}">'
            + origin + "".join(sections) + "</aside>")
