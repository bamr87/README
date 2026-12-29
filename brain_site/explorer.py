"""
The graph explorer: the vault's graph opened in Gephi Lite, at /brain/explorer/.

Gephi Lite is a finished network-analysis app, not a library, so nothing of it is
in this repository: scripts/build_gephi_lite.sh builds it from a pinned upstream
commit into APP, which git ignores. When that directory is there, the MkDocs hook
publishes what files() returns: the app, the graph as GEXF for it to open, and the
page around it. When it is not, files() is empty and the site has no explorer.

It never imports MkDocs, so the unit suite tests it without the site dependencies,
and it is deterministic: the same graph gives the same GEXF, byte for byte.
"""

import html
import json
import math
import posixpath
import re
from pathlib import Path
from xml.sax.saxutils import quoteattr

from brain_site import views

APP = Path(__file__).parent / "gephi-lite"
APP_URL = "assets/gephi-lite"
# GEXF under an .xml name: GitHub Pages compresses XML, and the app tells the format by its content.
GRAPH = "assets/brain/fleet-graph.xml"
PAGE = "brain/explorer.md"
GRAPH_PAGE_SLOT = '<div class="brain-view" data-brain-view="graph"></div>'

HUB = "brain"   # the generated notes: a link to or from one was written by the engine, not an author
# A link is its note's colour, mostly grey, so thousands of them stay behind the notes in light and dark.
# Solid, not translucent: the app reads a fractional opacity as text and drops the colour.
EDGE_GREY, EDGE_FADE = "#b4b4b4", 0.65
_NOT_XML = re.compile("[^\t\n\r\u0020-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")
# (column in the app, GEXF type). Tags are comma-separated, which the app reads as keywords.
NODE_FIELDS = (("repository", "string"), ("kind", "string"), ("tags", "string"), ("words", "integer"),
               ("links", "integer"), ("summary", "string"), ("page", "string"))

# The app runs code it finds in a Gephi Lite JSON file, and opens whatever file its address
# names. On this site it opens the fleet's graph and nothing else: the script replaces a file
# named in the address, and the policy stops every request to another host.
_HEAD = '<meta charset="utf-8" />'
_GUARD = f"""
    <!-- Added by bamr87/README (brain_site/explorer.py): this copy opens one graph and calls no other host. -->
    <meta http-equiv="Content-Security-Policy" content="connect-src 'self'" />
    <script>
      (function () {{
        var url = new URL(location.href);
        url.searchParams.delete("gexf");
        url.searchParams.set("file", "{posixpath.relpath(GRAPH, APP_URL)}");
        history.replaceState(null, "", url);
      }})();
    </script>"""


def _attr(value: object) -> str:
    return quoteattr(_NOT_XML.sub("", str(value)))


def _viz(colour: str) -> str:
    r, g, b = (int(colour[i:i + 2], 16) for i in (1, 3, 5))
    return f'<viz:color r="{r}" g="{g}" b="{b}"/>'


def relation(source: dict, target: dict) -> str:
    """What a link joins: an engine-written note, two repositories, or one repository to itself."""
    if HUB in (source["p"], target["p"]):
        return "generated note"
    return "same repository" if source["p"] == target["p"] else "between repositories"


def gexf(payload: dict, site_url: str) -> str:
    """The browser's graph (hook.graph_payload) as GEXF 1.3, with its colours and layout.

    Links keep their direction, which the graph view does not show, and carry a
    `relation`; both are there to filter by.
    """
    base = site_url.rstrip("/") + "/"
    nodes = payload["nodes"]

    def colour(node: dict) -> str:
        if node["k"] == "concept":
            return payload["concept"]
        return node.get("c") or payload["colours"].get(node["p"]) or payload["neutral"]

    colours = [colour(node) for node in nodes]
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<gexf xmlns="http://gexf.net/1.3" xmlns:viz="http://gexf.net/1.3/viz" version="1.3">',
           '<graph defaultedgetype="directed">', '<attributes class="node">']
    out += [f'<attribute id="{i}" title="{name}" type="{kind}"/>'
            for i, (name, kind) in enumerate(NODE_FIELDS)]
    out += ['</attributes>', '<attributes class="edge">',
            '<attribute id="0" title="relation" type="string"/>', '</attributes>', '<nodes>']
    for i, node in enumerate(nodes):
        values = (node["p"], node["k"], ",".join(node["g"]), node["w"], node["d"], node["s"],
                  base + node["u"])
        fields = "".join(f'<attvalue for="{j}" value={_attr(value)}/>'
                         for j, value in enumerate(values) if value != "")
        out.append(f'<node id="{i}" label={_attr(html.unescape(node["t"]))}><attvalues>{fields}</attvalues>'
                   f'{_viz(colours[i])}<viz:position x="{node["x"]}" y="{node["y"]}"/>'
                   f'<viz:size value="{4 + 2 * math.sqrt(node["d"]):.1f}"/></node>')
    out += ['</nodes>', '<edges>']
    for i, (a, b) in enumerate(payload["edges"]):
        out.append(f'<edge id="{i}" source="{a}" target="{b}"><attvalues>'
                   f'<attvalue for="0" value="{relation(nodes[a], nodes[b])}"/></attvalues>'
                   f'{_viz(views._mix(colours[a], EDGE_GREY, EDGE_FADE))}</edge>')
    out += ['</edges>', '</graph>', '</gexf>', '']
    return "\n".join(out)


def guarded(index: str) -> str:
    """The app's index.html, limited to this site's graph. Refuses a page it cannot guard."""
    if index.count(_HEAD) != 1:
        raise ValueError(f"Gephi Lite's index.html no longer has one {_HEAD}: update brain_site/explorer.py")
    return index.replace(_HEAD, _HEAD + _GUARD)


def page(source: dict) -> str:
    """The explorer's page, as Markdown for MkDocs to render: one paragraph per item."""
    app = f"../../{APP_URL}/index.html"
    return "\n\n".join((
        "---\ntitle: Graph explorer\nkind: map\nhide:\n- navigation\n- toc\n---",
        "# Graph explorer",
        "The notes and links of the [graph view](graph.md), opened in [Gephi Lite](https://gephi.org/lite/). "
        "Select a note to read its summary and open its page. Filter by repository, kind, tag or type of link, "
        "find communities, rank notes by PageRank or betweenness, and use the Data tab to read every note as a row. "
        "This is a prototype beside the graph view, not a replacement for it.",
        f'<div class="brain-explorer"><iframe src="{app}" title="The fleet\'s graph in Gephi Lite" '
        'allow="fullscreen"></iframe></div>',
        f'<a href="{app}" target="_blank">Open it in its own tab</a> · '
        f'<a href="../../{GRAPH}" download="bamr87-fleet.gexf">Download the graph (GEXF)</a>, '
        "which desktop Gephi opens too. What you change stays in your browser: nothing here writes to the vault.",
        f'Gephi Lite {html.escape(source["version"])} is free software under the '
        f'[GNU GPL v3](../{APP_URL}/LICENSE.txt), built from [this commit]({html.escape(source["url"])}). '
        "This site adds only a [start-up guard]"
        "(https://github.com/bamr87/README/blob/main/brain_site/explorer.py) that limits it to this graph.",
    )) + "\n"


def link_from_graph_page(content: str) -> str:
    """The graph view's page, with a way to the explorer above the graph."""
    link = ('<p class="brain-explorer-link"><a href="../explorer/">Open this graph in Gephi Lite</a> '
            "(prototype): communities, centrality, more filters and a table of every note.</p>")
    return content.replace(GRAPH_PAGE_SLOT, link + GRAPH_PAGE_SLOT)


def available() -> bool:
    return (APP / "index.html").is_file()


def files(payload: dict, site_url: str) -> dict[str, str | Path]:
    """Site path -> its content, or the file to copy there. Empty when the app is not built."""
    if not available():
        return {}
    source = json.loads((APP / "source.json").read_text(encoding="utf-8"))
    out: dict[str, str | Path] = {GRAPH: gexf(payload, site_url), PAGE: page(source)}
    for path in sorted(p for p in APP.rglob("*") if p.is_file()):
        out[f"{APP_URL}/{path.relative_to(APP).as_posix()}"] = path
    out[f"{APP_URL}/index.html"] = guarded((APP / "index.html").read_text(encoding="utf-8"))
    return out
