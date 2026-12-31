#!/usr/bin/env python3
"""The fleet feature catalog (scripts/context_engine/features.py): what every project's
features/features.yml says, read at collect, searched by the CLI and the MCP server.

Offline: a temporary git checkout stands in for a project; no network.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from scripts.context_engine import features  # noqa: E402

INDEX = """schema: features/v1
features:
  - id: ALPHA-001
    title: "Markdown renderer with front matter"
    description: "Renders Markdown pages into HTML; token ghp_abcdefghijklmnopqrstuvwxyz0123456789 must not survive"
    status: shipped
    prd: [FR1]
    surface: cli
    tags: [markdown, render]
    link: alpha/render.py
  - id: ALPHA-002
    title: "Offline sync queue"
    description: "Queue edits offline"
    status: planned
    prd: FR2
  - title: "no id: dropped"
"""


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True,
                   env={"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
                        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
                        "PATH": "/usr/bin:/bin:/opt/homebrew/bin:/usr/local/bin", "HOME": str(repo)})


class TestFeaturesCatalog(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.repo = self.tmp / "alpha"
        (self.repo / "features").mkdir(parents=True)
        (self.repo / "features" / "features.yml").write_text(INDEX, encoding="utf-8")
        git(self.repo, "init", "-q")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "seed")

    def test_read_index_normalises_and_screens(self):
        rel, rows, err = features.read_index(self.repo, ["features/features.yml"])
        self.assertEqual(rel, "features/features.yml")
        self.assertIsNone(err)
        self.assertEqual([r["id"] for r in rows], ["ALPHA-001", "ALPHA-002"])
        self.assertIn("[REDACTED:", rows[0]["description"])
        self.assertNotIn("ghp_", rows[0]["description"])
        self.assertEqual(rows[1]["prd"], ["FR2"])

    def test_untracked_index_is_not_read(self):
        self.assertEqual(features.read_index(self.repo, []), (None, [], None))

    def test_bad_yaml_is_an_error_not_a_crash(self):
        (self.repo / "features" / "features.yml").write_text("features: [\n", encoding="utf-8")
        rel, rows, err = features.read_index(self.repo, ["features/features.yml"])
        self.assertEqual(rows, [])
        self.assertIn("does not parse", err)

    def test_catalog_keeps_uncrawled_projects_and_is_stable(self):
        path = self.tmp / "features.json"
        _, rows, _ = features.read_index(self.repo, ["features/features.yml"])
        features.update_catalog(path, {"alpha": {"file": "features/features.yml", "commit": "abc", "features": rows},
                                       "beta": {"file": None, "commit": "def", "features": []}})
        first = path.read_text(encoding="utf-8")
        doc = features.update_catalog(path, {"alpha": {"file": "features/features.yml", "commit": "abc",
                                                       "features": rows}})
        self.assertEqual(path.read_text(encoding="utf-8"), first)     # no timestamp: same crawl, same bytes
        self.assertEqual(sorted(doc["projects"]), ["alpha", "beta"])
        doc = features.update_catalog(path, {}, keep=["alpha"])
        self.assertEqual(sorted(doc["projects"]), ["alpha"])
        self.assertEqual(doc["features"], 2)

    def test_search_ranks_title_hits_and_filters(self):
        _, rows, _ = features.read_index(self.repo, ["features/features.yml"])
        cat = {"schema": features.SCHEMA, "projects": {"alpha": {"file": "features/features.yml", "features": rows}}}
        hits = features.search(cat, ["markdown"])
        self.assertEqual([h["id"] for h in hits], ["ALPHA-001"])
        self.assertEqual(hits[0]["score"], 3)
        self.assertEqual(features.search(cat, ["markdown", "nowhere"]), [])
        self.assertEqual(features.search(cat, ["queue"], status="shipped"), [])
        self.assertEqual([h["id"] for h in features.search(cat, ["alpha-002"])], ["ALPHA-002"])
        self.assertEqual(features.search(cat, ["markdown"], project="beta"), [])

    def test_mcp_find_features_fences_upstream_text(self):
        sys.path.insert(0, str(ROOT / "mcp"))
        import importlib.util
        spec = importlib.util.spec_from_file_location("readme_mcp_server_features", ROOT / "mcp" / "server.py")
        server = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(server)
        _, rows, _ = features.read_index(self.repo, ["features/features.yml"])
        cat_path = self.tmp / "features.json"
        features.update_catalog(cat_path, {"alpha": {"file": "features/features.yml", "commit": "abc",
                                                     "features": rows}})
        with mock.patch("scripts.context_engine.query.FEATURES_PATH", cat_path):
            out = server._tool_find_features({"query": "markdown"})
            self.assertFalse(out.get("isError"))
            (row,) = json.loads(out["content"][0]["text"])["features"]
            self.assertEqual(row["id"], "ALPHA-001")
            self.assertIn("<untrusted", row["title"])
            (source,) = out["_meta"][server.PROVENANCE_META_KEY]
            self.assertEqual(source["trust"], server.TRUST_UPSTREAM)
            self.assertTrue(server._tool_find_features({"query": ""}).get("isError"))


if __name__ == "__main__":
    unittest.main()
