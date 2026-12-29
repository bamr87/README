"""Eval harness: retrieval, card faithfulness, and agent-trace attribution."""

import tempfile
import unittest
from pathlib import Path

from scripts.context_engine.evaluate import (
    CiteContext, faithfulness_one, load_questions, load_traces, render,
    run_eval, score_agent, score_retrieval, score_sections, score_trace,
)
from scripts.context_engine.sections import fts5_available


def _question():
    return {
        "id": "ledger",
        "project": "djangoerp",
        "question": "double-entry accounting",
        "expected_paths": ["docs/djangoerp/README.md"],
    }


def _facts():
    return {
        "project": {"repo": "bamr87/djangoerp", "kind": "app", "status": "active"},
        "corpus": {"fingerprint": "abc", "file_count": 23},
        "key_docs": ["README.md"],
        "navigation": {"browse": "docs/browse/djangoerp.md", "pages": 23},
        "identity": {"summary": "double-entry accounting"},
    }


def _card():
    return """---
repo: bamr87/djangoerp
kind: app
status: active
source_fingerprint: abc
---

# DjangoERP

23 docs and one ledger.

- [`README.md`](../../docs/djangoerp/README.md)
- [browse](../../docs/browse/djangoerp.md)

## Query this context

99999 is boilerplate and must not count.
"""


class TestRetrieval(unittest.TestCase):
    def test_rank_is_the_first_hit_that_carries_the_expected_path(self):
        results = [
            {"project": "other", "path": "context/cards/other.md", "key_docs": []},
            {"project": "djangoerp", "path": "context/cards/djangoerp.md",
             "key_docs": ["docs/djangoerp/README.md"]},
        ]
        from scripts.context_engine.evaluate import retrieval_rank
        self.assertEqual(retrieval_rank(_question(), results, 5), 2)
        self.assertIsNone(retrieval_rank(_question(), results[:1], 5))

    def test_recall_over_a_tiny_index(self):
        index = {
            "terms": {"ledger": {"card:djangoerp": 2}},
            "documents": [{
                "id": "card:djangoerp",
                "type": "card",
                "project": "djangoerp",
                "path": "context/cards/djangoerp.md",
                "title": "DjangoERP",
                "summary": "ledger",
                "key_docs": ["docs/djangoerp/README.md"],
            }],
        }
        scored = score_retrieval([_question()], index, 5)
        # The question's terms are "double-entry" and "accounting", not "ledger".
        self.assertEqual(scored["hits"], 0)

        question = dict(_question(), question="ledger")
        scored = score_retrieval([question], index, 5)
        self.assertEqual(scored["hits"], 1)
        self.assertEqual(scored["rows"][0]["rank"], 1)
        self.assertEqual(scored["recall"], 1.0)


class TestFaithfulness(unittest.TestCase):
    def test_a_card_drawn_from_its_facts_has_no_findings(self):
        self.assertEqual(faithfulness_one("djangoerp", _card(), _facts()), [])

    def test_an_invented_number_and_a_foreign_path_are_findings(self):
        card = _card().replace("23 docs", "23 docs and 424242 widgets")
        card = card.replace(
            "../../docs/djangoerp/README.md",
            "../../docs/djangoerp/missing.md")
        claims = {row["claim"] for row in faithfulness_one("djangoerp", card, _facts())}
        self.assertEqual(claims, {"number", "path"})


class TestTraces(unittest.TestCase):
    def test_four_attributions(self):
        question = _question()
        hit = score_trace(question, {
            "tool_calls": [{"key_docs": ["docs/djangoerp/README.md"]}],
            "answer": "See docs/djangoerp/README.md.",
        })
        self.assertEqual(hit["attribution"], "retrieval_hit")

        ignored = score_trace(question, {
            "tool_calls": [{"key_docs": ["docs/djangoerp/README.md"]}],
            "answer": "The ledger is in the models.",
        })
        self.assertEqual(ignored["attribution"], "agent_ignored")

        miss = score_trace(question, {
            "tool_calls": [{"key_docs": ["docs/other/README.md"]}],
            "answer": "See docs/other/README.md.",
        })
        self.assertEqual(miss["attribution"], "retrieval_miss")

        empty = score_trace(question, {"tool_calls": [], "answer": "I guessed."})
        self.assertEqual(empty["attribution"], "no_retrieval")

    def test_a_cited_path_the_tools_did_not_return_is_unsupported(self):
        scored = score_trace(_question(), {
            "tool_calls": [{"key_docs": ["docs/djangoerp/README.md"]}],
            "answer": "See docs/djangoerp/README.md and docs/djangoerp/secret.md.",
        })
        self.assertEqual(scored["attribution"], "retrieval_hit")
        self.assertEqual(scored["unsupported_cites"], ["docs/djangoerp/secret.md"])

    def test_cite_context_helps_only_when_retrieval_returned_the_page(self):
        index = {
            "terms": {"ledger": {"card:djangoerp": 1}},
            "documents": [{
                "id": "card:djangoerp",
                "type": "card",
                "project": "djangoerp",
                "path": "context/cards/djangoerp.md",
                "title": "DjangoERP",
                "key_docs": ["docs/djangoerp/README.md"],
            }],
        }
        question = dict(_question(), question="ledger")
        scored = score_agent([question], index, CiteContext(), 5)
        self.assertTrue(scored["rows"][0]["helped"])
        self.assertEqual(scored["rows"][0]["with"], "retrieval_hit")
        self.assertEqual(scored["rows"][0]["without"], "no_retrieval")

    def test_example_trace_is_a_retrieval_hit(self):
        root = Path(__file__).resolve().parents[3]
        traces = load_traces(root / "evals" / "example-trace.json")
        questions = load_questions(root / "evals" / "questions.yml")
        by_id = {row["id"]: row for row in questions["questions"]}
        scored = score_trace(by_id["djangoerp-ledger"], traces[0])
        self.assertEqual(scored["attribution"], "retrieval_hit")
        self.assertEqual(scored["unsupported_cites"], [])


@unittest.skipUnless(fts5_available(), "this Python's SQLite has no FTS5")
class TestSectionScores(unittest.TestCase):
    """Section search against the gold set: the page and the project, at 1 and k."""

    def test_page_and_project_ranks_are_counted_apart(self):
        from scripts.context_engine.chunk import Section
        from scripts.context_engine.registry import ChunkRules
        from scripts.context_engine import sections

        def section(path, project, text):
            return Section(path=path, anchor="", ordinal=0, project=project, title="t",
                           heading="t", breadcrumb=("p", "t"), doc_type="page",
                           tier="authored", commit=None, text=text)

        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "k.db"
            sections.build([section("djangoerp/docs/ledger.md", "djangoerp",
                                    "double-entry accounting ledger double-entry accounting"),
                            section("djangoerp/README.md", "djangoerp", "accounting")],
                           ChunkRules(), db)
            scored = score_sections([_question()], db, 5)
        self.assertEqual(scored["rows"], [{"id": "ledger", "page_rank": 2, "project_rank": 1,
                                           "top": "docs/djangoerp/docs/ledger.md"}])
        self.assertEqual((scored["page_hit_1"], scored["page_hit_k"], scored["project_hit_1"]),
                         (0, 1, 1))
        self.assertEqual(scored["mrr"], 0.5)

    def test_a_corpus_question_is_asked_of_its_projects_sections(self):
        from scripts.context_engine.chunk import Section
        from scripts.context_engine.registry import ChunkRules
        from scripts.context_engine import sections

        def section(project):
            return Section(path=f"{project}/docs/ledger.md", anchor="", ordinal=0, project=project,
                           title="t", heading="t", breadcrumb=("p", "t"), doc_type="page",
                           tier="authored", commit=None, text="double-entry accounting")

        page = "docs/djangoerp/docs/ledger.md"
        question = {**_question(), "scope": "corpus", "expected_paths": [page]}
        empty = {"documents": [], "terms": {}}
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "k.db"
            sections.build([section("a-rival"), section("djangoerp")], ChunkRules(), db)
            scored = score_retrieval([question], empty, 1, db)
            missed = score_retrieval([{**question, "expected_paths": ["docs/djangoerp/x.md"]}],
                                     empty, 1, db)
            agent = score_agent([question], empty, CiteContext(), 1, db)
        self.assertEqual((scored["rows"][0]["rank"], missed["recall"]), (1, 0.0))
        self.assertEqual(agent["rows"][0]["with"], "retrieval_hit")


class TestGate(unittest.TestCase):
    def test_committed_pyramid_meets_the_gate(self):
        report = run_eval(agent="cite-context")
        self.assertTrue(report["passed"], render(report))
        self.assertEqual(report["retrieval"]["recall"], 1.0)
        self.assertEqual(report["faithfulness"]["unsupported"], 0)
        self.assertEqual(report["agent"]["rate"], 1.0)
        if fts5_available():
            # Reported, never gated (ADR 0005 P2): the numbers are on stdout.
            found = report["sections"]
            self.assertFalse(found["gated"])
            corpus = [q["id"] for q in load_questions()["questions"] if q["scope"] == "corpus"]
            self.assertTrue(corpus)
            self.assertLessEqual(set(corpus), {row["id"] for row in report["retrieval"]["rows"]})
            self.assertEqual(found["questions"], len(report["retrieval"]["rows"]) - len(corpus))
            self.assertIn("Sections (report only", render(report))

    def test_corpus_questions_are_named_when_they_cannot_be_asked(self):
        report = run_eval(agent="cite-context", sections=False)
        self.assertTrue(report["passed"], render(report))
        self.assertIn("readme-mcp-registration", report["retrieval"]["not_scored"])
        self.assertIn("readme-mcp-registration: not scored", render(report))

    def test_a_question_file_rejects_an_unknown_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "questions.yml"
            row = "{id: a, project: p, question: q, expected_paths: [docs/p/README.md]"
            path.write_text(f"schema: evals/v1\nquestions:\n  - {row}, scope: pages}}\n",
                            encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "scope"):
                load_questions(path)
            path.write_text(f"schema: evals/v1\nquestions:\n  - {row}}}\n", encoding="utf-8")
            self.assertEqual(load_questions(path)["questions"][0]["scope"], "cards")

    def test_a_question_file_rejects_a_duplicate_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "questions.yml"
            path.write_text(
                "schema: evals/v1\n"
                "questions:\n"
                "  - {id: a, project: p, question: q, expected_paths: [docs/p/README.md]}\n"
                "  - {id: a, project: p, question: q, expected_paths: [docs/p/README.md]}\n",
                encoding="utf-8")
            with self.assertRaises(ValueError):
                load_questions(path)

    def test_render_names_the_gate_and_carries_no_clock(self):
        report = run_eval(agent="off")
        text = render(report)
        self.assertIn("Retrieval:", text)
        self.assertIn("Faithfulness:", text)
        self.assertNotIn("Agent", text)
        self.assertNotIn("generated_at", text)


if __name__ == "__main__":
    unittest.main()
