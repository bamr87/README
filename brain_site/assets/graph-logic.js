/* The graph views' logic with no DOM in it: which note the pointer means, what is
   within reach of a selection, how repositories group and pack, which labels fit.
   brain.js draws with it; tests/js/graph.test.cjs runs it under node. */
(function () {
  "use strict";

  // The note a pointer means. Inside one or more dots: the one whose centre is
  // closest. Outside all of them: the one whose edge is closest, if that is within
  // `reach`, because most dots are smaller than a pointer is precise.
  // `spots` holds parallel arrays (keys, xs, ys, sizes); `unit` turns a size into the
  // coordinates' own units, and `reach` is already in them.
  function nearest(spots, x, y, unit, reach) {
    let inside = -1, insideAt = Infinity, outside = -1, outsideAt = reach;
    for (let i = 0; i < spots.keys.length; i += 1) {
      const dx = spots.xs[i] - x, dy = spots.ys[i] - y;
      const centre = Math.sqrt(dx * dx + dy * dy);
      const edge = centre - spots.sizes[i] * unit;
      if (edge <= 0) {
        if (centre < insideAt) { inside = i; insideAt = centre; }
      } else if (edge <= outsideAt) { outside = i; outsideAt = edge; }
    }
    const found = inside >= 0 ? inside : outside;
    return found < 0 ? null : spots.keys[found];
  }

  // Everything at most `depth` links from `starts`, walking only through what `allow` accepts.
  function within(neighbours, starts, depth, allow = () => true) {
    const seen = new Set(starts);
    let edge = [...seen];
    for (let d = 0; d < depth && edge.length; d += 1) {
      const next = [];
      edge.forEach((i) => neighbours[i].forEach((j) => { if (!seen.has(j) && allow(j)) { seen.add(j); next.push(j); } }));
      edge = next;
    }
    return seen;
  }

  // Labels in order of importance; one that would cover an earlier one is left out.
  function fitLabels(boxes) {
    const kept = [];
    boxes.forEach((b, i) => {
      if (!kept.some((k) => { const o = boxes[k]; return b.x < o.x + o.w && o.x < b.x + b.w && b.y < o.y + o.h && o.y < b.y + b.h; })) kept.push(i);
    });
    return kept;
  }

  // What a box over several boxes shows: ticked, clear or in between.
  function tally(flags) {
    const on = flags.filter(Boolean).length;
    return on === 0 ? "none" : on === flags.length ? "all" : "some";
  }

  const KINDS = { site: "Sites", theme: "Themes", tooling: "Tooling", app: "Apps", game: "Games", hub: "Hub", docs: "Docs" };
  const OWN = "This repository";
  // Repositories by what the registry says about them. `clusters` are graph.json's rows:
  // `p` the folder, `n` its notes, and, for a registered project, `kind` and maybe `tab`.
  // The vault's own folders come first, then the groups with the most notes.
  function groupRepos(clusters, by) {
    const groups = new Map();
    clusters.forEach((c) => {
      let title = "";
      if (by === "kind") title = c.kind ? KINDS[c.kind] || c.kind[0].toUpperCase() + c.kind.slice(1) : OWN;
      if (by === "tab") title = c.kind ? c.tab || "On its own tab" : OWN;
      if (!groups.has(title)) groups.set(title, { title, n: 0, members: [] });
      const group = groups.get(title);
      group.n += c.n;
      group.members.push(c);
    });
    groups.forEach((g) => g.members.sort((a, b) => b.n - a.n || (a.t < b.t ? -1 : 1)));
    return [...groups.values()].sort((a, b) => (b.title === OWN) - (a.title === OWN) || b.n - a.n || (a.title < b.title ? -1 : 1));
  }

  // Circles set down one by one, each as close to the middle as it fits. Returns their centres.
  const TURNS = 72;
  function pack(radii, gap) {
    const placed = [];
    radii.forEach((r) => {
      if (!placed.length) { placed.push({ x: 0, y: 0, r }); return; }
      let best = null, bestAt = Infinity;
      placed.forEach((o) => {
        const reach = o.r + r + gap;
        for (let k = 0; k < TURNS; k += 1) {
          const angle = (2 * Math.PI * k) / TURNS;
          const x = o.x + Math.cos(angle) * reach, y = o.y + Math.sin(angle) * reach;
          const at = Math.hypot(x, y);
          if (at < bestAt - 1e-6 && placed.every((q) => q === o || Math.hypot(q.x - x, q.y - y) >= q.r + r + gap - 1e-6)) { best = { x, y, r }; bestAt = at; }
        }
      });
      placed.push(best);
    });
    return placed;
  }
  // Where each repository's circle goes when the map is grouped: packed inside its
  // group's circle, and the groups packed around the first. `gap` is in graph units.
  function arrange(groups, gap) {
    const inner = groups.map((g) => {
      const at = pack(g.members.map((c) => c.r), gap);
      return { at, r: Math.max(...at.map((c) => Math.hypot(c.x, c.y) + c.r)) };
    });
    const outer = pack(inner.map((g) => g.r), gap * 4);
    const centres = new Map();
    groups.forEach((g, i) => g.members.forEach((c, k) => centres.set(c.p, [outer[i].x + inner[i].at[k].x, outer[i].y + inner[i].at[k].y])));
    return { centres, circles: groups.map((g, i) => ({ t: g.title, n: g.n, x: outer[i].x, y: outer[i].y, r: outer[i].r })) };
  }

  const logic = { nearest, within, fitLabels, tally, groupRepos, pack, arrange };
  if (typeof module !== "undefined" && module.exports) module.exports = logic;
  else window.BrainGraphLogic = logic;
})();
