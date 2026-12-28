"""Tests for the Gephi Lite graph explorer (brain_site/explorer.py)."""

import json
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from brain_site import explorer  # noqa: E402
from scripts.context_engine import brain  # noqa: E402

NS = {"g": "http://gexf.net/1.3", "viz": "http://gexf.net/1.3/viz"}
SITE = "https://example.org/README/"
INDEX = ('<!doctype html>\n<html>\n  <head>\n    <meta charset="utf-8" />\n'
         '    <script type="module" src="./assets/app.js"></script>\n  </head>\n</html>\n')


def _node(title, project, kind="doc", **extra):
    return {"t": title, "p": project, "k": kind, "u": f"{project}/{title}/", "s": "", "g": [],
            "f": f"{project}/{title}.md", "w": 10, "x": 1.5, "y": -2.0, "d": 1, **extra}


def _payload(nodes, edges):
    return {"nodes": nodes, "edges": edges, "colours": {"a": "#102030", "b": "#405060"},
            "concept": "#ffd54f", "neutral": "#b0b0b0"}


class TestGexf(unittest.TestCase):
    def _graph(self, nodes, edges=()):
        root = ET.fromstring(explorer.gexf(_payload(nodes, list(edges)), SITE))
        return root.find("g:graph", NS)

    def _fields(self, graph, element, owner):
        names = {a.get("id"): a.get("title")
                 for a in graph.findall(f"g:attributes[@class='{owner}']/g:attribute", NS)}
        return {names[v.get("for")]: v.get("value") for v in element.findall("g:attvalues/g:attvalue", NS)}

    def test_a_note_carries_what_the_app_filters_and_links_by(self):
        graph = self._graph([_node("One", "a", g=["x", "y"], s="A summary.", w=42, d=4)])
        node = graph.find("g:nodes/g:node", NS)
        self.assertEqual(node.get("label"), "One")
        self.assertEqual(self._fields(graph, node, "node"),
                         {"repository": "a", "kind": "doc", "tags": "x,y", "words": "42", "links": "4",
                          "summary": "A summary.", "page": "https://example.org/README/a/One/"})
        position = node.find("viz:position", NS)
        self.assertEqual((position.get("x"), position.get("y")), ("1.5", "-2.0"))

    def test_an_empty_field_is_left_out(self):
        graph = self._graph([_node("One", "a")])
        fields = self._fields(graph, graph.find("g:nodes/g:node", NS), "node")
        self.assertNotIn("tags", fields)
        self.assertNotIn("summary", fields)

    def test_colours_are_the_graph_views(self):
        graph = self._graph([_node("n", "a"), _node("c", "brain", "concept"), _node("z", "unknown"),
                             _node("p", "brain", "project", c="#010203")])
        found = [tuple(int(c.get(k)) for k in "rgb") for c in graph.findall("g:nodes/g:node/viz:color", NS)]
        self.assertEqual(found, [(16, 32, 48), (255, 213, 79), (176, 176, 176), (1, 2, 3)])

    def test_links_keep_their_direction_and_say_what_they_join(self):
        graph = self._graph([_node("0", "a"), _node("1", "a"), _node("2", "b"), _node("3", "brain")],
                            [[0, 1], [1, 0], [2, 0], [3, 2]])
        self.assertEqual(graph.get("defaultedgetype"), "directed")
        edges = graph.findall("g:edges/g:edge", NS)
        self.assertEqual([(e.get("source"), e.get("target")) for e in edges],
                         [("0", "1"), ("1", "0"), ("2", "0"), ("3", "2")])
        self.assertEqual([self._fields(graph, e, "edge")["relation"] for e in edges],
                         ["same repository", "same repository", "between repositories", "generated note"])

    def test_a_link_has_a_solid_colour(self):
        # Gephi Lite reads a translucent colour (a="0.3") as text and draws every link grey.
        graph = self._graph([_node("0", "a"), _node("1", "b")], [[0, 1], [1, 0]])
        found = [c.attrib for c in graph.findall("g:edges/g:edge/viz:color", NS)]
        self.assertTrue(all(set(c) == {"r", "g", "b"} for c in found))
        self.assertNotEqual(found[0], found[1], "a link wears the colour of the repository it starts in")

    def test_upstream_text_cannot_break_the_file(self):
        # Titles and summaries come from other repositories.
        graph = self._graph([_node('<b>"A" & \'B\'</b>', "a", s='"/><node id="9"/> \x00\x0b end')])
        self.assertEqual(len(graph.findall("g:nodes/g:node", NS)), 1)
        self.assertEqual(graph.find("g:nodes/g:node", NS).get("label"), '<b>"A" & \'B\'</b>')

    def test_an_entity_in_a_title_reads_as_its_character(self):
        self.assertEqual(self._graph([_node("Edit&amp;Go", "a")]).find("g:nodes/g:node", NS).get("label"),
                         "Edit&Go")

    def test_it_is_deterministic(self):
        payload = _payload([_node("0", "a"), _node("1", "b")], [[0, 1]])
        self.assertEqual(explorer.gexf(payload, SITE), explorer.gexf(payload, SITE))


class TestGuard(unittest.TestCase):
    def test_the_app_opens_this_graph_and_calls_no_other_host(self):
        page = explorer.guarded(INDEX)
        self.assertIn("""http-equiv="Content-Security-Policy" content="connect-src 'self'\"""", page)
        # Both apply before the app's own script runs.
        app = page.index("./assets/app.js")
        self.assertLess(page.index("Content-Security-Policy"), app)
        self.assertLess(page.index("history.replaceState"), app)
        named = re.search(r'set\("file", "([^"]+)"\)', page).group(1)
        self.assertEqual((Path("/") / explorer.APP_URL / named).resolve(),
                         (Path("/") / explorer.GRAPH).resolve())

    def test_a_page_it_cannot_guard_stops_the_build(self):
        with self.assertRaises(ValueError):
            explorer.guarded(INDEX.replace(' charset="utf-8"', ""))


class TestFiles(unittest.TestCase):
    PAYLOAD = _payload([_node("0", "a")], [])

    def test_no_app_no_explorer(self):
        with tempfile.TemporaryDirectory() as temp, mock.patch.object(explorer, "APP", Path(temp) / "none"):
            self.assertFalse(explorer.available())
            self.assertEqual(explorer.files(self.PAYLOAD, SITE), {})

    def test_the_app_is_published_with_its_licence_source_and_guard(self):
        with tempfile.TemporaryDirectory() as temp, mock.patch.object(explorer, "APP", Path(temp)):
            app = Path(temp)
            (app / "assets").mkdir()
            (app / "assets" / "app.js").write_text("app", encoding="utf-8")
            (app / "index.html").write_text(INDEX, encoding="utf-8")
            (app / "LICENSE.txt").write_text("GPL", encoding="utf-8")
            (app / "source.json").write_text(json.dumps(
                {"version": "9.9.9", "commit": "abc", "url": "https://example.org/tree/abc"}), encoding="utf-8")
            files = explorer.files(self.PAYLOAD, SITE)
            self.assertEqual(files[f"{explorer.APP_URL}/assets/app.js"], app / "assets" / "app.js")
            self.assertEqual(files[f"{explorer.APP_URL}/index.html"], explorer.guarded(INDEX))
        self.assertIn(f"{explorer.APP_URL}/LICENSE.txt", files)
        self.assertIn(explorer.GRAPH, files)
        page = files[explorer.PAGE]
        self.assertIn("9.9.9", page)
        self.assertIn("https://example.org/tree/abc", page)
        self.assertIn("GNU GPL v3", page)

    def test_the_graph_view_links_to_it(self):
        # The engine writes the graph view's page; the link goes in at its slot.
        self.assertIn(explorer.GRAPH_PAGE_SLOT,
                      Path(brain.__file__).read_text(encoding="utf-8"))
        content = explorer.link_from_graph_page(f"<h1>Graph</h1>{explorer.GRAPH_PAGE_SLOT}")
        self.assertIn('href="../explorer/"', content)
        self.assertTrue(content.endswith(explorer.GRAPH_PAGE_SLOT))
        self.assertEqual(explorer.link_from_graph_page("<p>Another page</p>"), "<p>Another page</p>")


if __name__ == "__main__":
    unittest.main()
