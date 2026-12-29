// The graph views' logic, run under node with no browser: the note a pointer means,
// neighbourhoods, label fitting, and how repositories group and pack. Run it with
// `node --test tests/js/graph.test.cjs`; the Python suite runs it too
// (tests/unit/test_cases/test_brain_site.py).
const test = require("node:test");
const assert = require("node:assert/strict");
const path = require("node:path");

const logic = require(path.join(__dirname, "..", "..", "brain_site", "assets", "graph-logic.js"));

const spots = (...rows) => ({ keys: rows.map((r) => r[0]), xs: rows.map((r) => r[1]), ys: rows.map((r) => r[2]), sizes: rows.map((r) => r[3]) });

test("a pointer on a dot means that dot, whatever comes later or is bigger", () => {
  const s = spots(["small", 0, 0, 1], ["big", 12, 0, 10]);
  assert.equal(logic.nearest(s, 0, 0, 1, 8), "small");
  assert.equal(logic.nearest(s, 12, 3, 1, 8), "big");
});
test("where dots overlap, the closest centre wins", () => {
  const s = spots(["big", 0, 0, 10], ["on top", 6, 0, 2]);
  assert.equal(logic.nearest(s, 5.5, 0, 1, 8), "on top");
  assert.equal(logic.nearest(s, 1, 0, 1, 8), "big");
});
test("a near miss means the closest edge, and a far one nothing", () => {
  const s = spots(["a", 0, 0, 1], ["b", 20, 0, 1]);
  assert.equal(logic.nearest(s, 6, 0, 1, 8), "a");
  assert.equal(logic.nearest(s, 14, 0, 1, 8), "b");
  assert.equal(logic.nearest(s, 0, 30, 1, 8), null);
  assert.equal(logic.nearest(spots(), 0, 0, 1, 8), null);
});
test("a size is scaled into the coordinates' units", () => {
  const s = spots(["a", 0, 0, 10], ["b", 8, 0, 1]);
  assert.equal(logic.nearest(s, 6, 0, 1, 1), "a");
  assert.equal(logic.nearest(s, 6, 0, 0.1, 2), "b");
});

test("a neighbourhood grows one link at a time and stops at what is hidden", () => {
  const n = [[1], [0, 2], [1, 3], [2]].map((x) => new Set(x));
  assert.deepEqual([...logic.within(n, [0], 0)], [0]);
  assert.deepEqual([...logic.within(n, [0], 2)], [0, 1, 2]);
  assert.deepEqual([...logic.within(n, [0, 3], 1)].sort(), [0, 1, 2, 3]);
  assert.deepEqual([...logic.within(n, [0], 3, (i) => i !== 2)], [0, 1]);
});

test("a label that would cover a more important one is left out", () => {
  const box = (x, y) => ({ x, y, w: 10, h: 4 });
  assert.deepEqual(logic.fitLabels([box(0, 0), box(5, 2), box(20, 0), box(0, 4)]), [0, 2, 3]);
});

test("a group's box says all, none or some", () => {
  assert.equal(logic.tally([true, true]), "all");
  assert.equal(logic.tally([false, false]), "none");
  assert.equal(logic.tally([true, false]), "some");
});

const CLUSTERS = [
  { p: "brain", t: "Concepts", n: 5, r: 50 }, { p: "adr", t: "Adr", n: 3, r: 20 },
  { p: "erp", t: "ERP", n: 40, r: 90, kind: "app", tab: "Fleet" }, { p: "crawl", t: "Crawl", n: 60, r: 110, kind: "game" },
  { p: "law", t: "Law", n: 90, r: 140, kind: "app", tab: "Fleet" }, { p: "odd", t: "Odd", n: 1, r: 10, kind: "robot", tab: "Fleet" },
];
test("repositories group by kind: the vault's own first, then by notes", () => {
  const groups = logic.groupRepos(CLUSTERS, "kind");
  assert.deepEqual(groups.map((g) => [g.title, g.n, g.members.map((c) => c.p)]), [
    ["This repository", 8, ["brain", "adr"]], ["Apps", 130, ["law", "erp"]], ["Games", 60, ["crawl"]], ["Robot", 1, ["odd"]]]);
});
test("repositories group by the site's tabs, or not at all", () => {
  assert.deepEqual(logic.groupRepos(CLUSTERS, "tab").map((g) => g.title), ["This repository", "Fleet", "On its own tab"]);
  const one = logic.groupRepos(CLUSTERS, "none");
  assert.equal(one.length, 1);
  assert.deepEqual(one[0].members.map((c) => c.p), ["law", "crawl", "erp", "brain", "adr", "odd"]);
});

test("a grouped map keeps every circle apart and inside its group", () => {
  const groups = logic.groupRepos(CLUSTERS, "kind");
  const { centres, circles } = logic.arrange(groups, 10);
  assert.equal(centres.size, CLUSTERS.length);
  const apart = (a, ar, b, br) => Math.hypot(a[0] - b[0], a[1] - b[1]) >= ar + br;
  CLUSTERS.forEach((a, i) => CLUSTERS.slice(i + 1).forEach((b) => assert.ok(apart(centres.get(a.p), a.r, centres.get(b.p), b.r), `${a.p} covers ${b.p}`)));
  circles.forEach((a, i) => circles.slice(i + 1).forEach((b) => assert.ok(apart([a.x, a.y], a.r, [b.x, b.y], b.r), `${a.t} covers ${b.t}`)));
  groups.forEach((g, i) => g.members.forEach((c) => {
    const [x, y] = centres.get(c.p);
    assert.ok(Math.hypot(x - circles[i].x, y - circles[i].y) + c.r <= circles[i].r + 1e-6, `${c.p} leaves ${g.title}`);
  }));
});
