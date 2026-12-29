import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FIXERS = ("fix_whitespace.py", "normalize_tags.py", "fix_h1.py")


def run(script: str, cwd: Path):
    p = subprocess.run([sys.executable, str(REPO / "scripts" / script)], cwd=cwd, capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


def test_fix_whitespace_and_normalize_tags_and_h1(tmp_path: Path):
    # Each fixer rewrites every Markdown file under ./docs in place, so they run
    # in a directory of this test's own. Run from the repository root, as it
    # was, the test put its sample into the real docs tree and the fixers then
    # rewrote all of it: 1,262 tracked files on 2026-11-17.
    docs_dir = tmp_path / "docs"
    docs_dir.mkdir()
    target = docs_dir / "sample.md"
    target.write_text("""---\ntitle: Sample\ntags: [Foo, foo]\ncategory: misc\n---\nSome text with trailing spaces.   \nno h1 here\n""")

    for script in FIXERS:
        code, out, err = run(script, tmp_path)
        assert code == 0, f"{script}: {err or out}"

    text = target.read_text()
    assert "trailing spaces.   \n" not in text
    assert 'tags:' in text
    assert '# Sample' in text


def test_a_page_a_fixer_cannot_read_is_named_not_swallowed(tmp_path: Path):
    """One undecodable page is skipped and reported; the sweep still finishes."""
    docs_dir = tmp_path / "docs"
    docs_dir.mkdir()
    (docs_dir / "bad.md").write_bytes(b"\xff\xfe not utf-8\n")
    good = docs_dir / "good.md"
    good.write_text("# Good\ntext   \n")
    for script in FIXERS:
        code, out, err = run(script, tmp_path)
        assert code == 0, f"{script}: {err or out}"
        assert "skipped docs/bad.md" in err, f"{script} did not name the page it skipped: {err!r}"
        assert "1 file(s) skipped on error" in err
    assert good.read_text() == "# Good\ntext\n"


def test_the_fixers_leave_the_repository_docs_alone(tmp_path: Path):
    """The test above must never reach the checked-in docs tree again."""
    probe = REPO / "docs" / "index.md"
    before = probe.read_bytes() if probe.exists() else None
    (tmp_path / "docs").mkdir()
    for script in FIXERS:
        assert run(script, tmp_path)[0] == 0
    assert (probe.read_bytes() if probe.exists() else None) == before
    assert not list((REPO / "docs").glob(f"{tmp_path.name}-sample.md"))


def test_check_frontmatter_reads_a_page_as_the_engine_does(tmp_path: Path):
    """A `'---'` value does not end the block, and a block it cannot read is never rewritten."""
    docs_dir = tmp_path / "docs"
    docs_dir.mkdir()
    dashed = docs_dir / "dashed.md"
    dashed.write_text("---\ntitle: Dashed\ndescription: '---'\ntags: [a]\n---\n# Dashed\n")
    broken = docs_dir / "broken.md"
    broken_text = "---\ntitle: [unclosed\n---\n# Broken\n"
    broken.write_text(broken_text)
    code, out, err = run("check_frontmatter.py", tmp_path)
    report = out.split("== docs/broken.md ==")[1] if "== docs/broken.md ==" in out else ""
    assert "Invalid frontmatter: invalid YAML" in report, out
    dashed_report = out.split("== docs/dashed.md ==")[1].split("==")[0] if "== docs/dashed.md ==" in out else ""
    assert "Invalid" not in dashed_report and "Missing field: title" not in dashed_report, out
    subprocess.run([sys.executable, str(REPO / "scripts" / "check_frontmatter.py"), "--fix"],
                   cwd=tmp_path, capture_output=True, text=True)
    assert broken.read_text() == broken_text
    fixed = dashed.read_text()
    assert "description: '---'" in fixed and "title: Dashed" in fixed and "category: misc" in fixed, fixed
