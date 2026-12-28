#!/usr/bin/env bash
#
# Build Gephi Lite, the app behind /brain/explorer/, from a pinned upstream commit
# into brain_site/gephi-lite/ (git-ignored). `mkdocs build` publishes the explorer
# when that directory is there and leaves it out when it is not.
#
# Usage: bash scripts/build_gephi_lite.sh
# Needs: git, and Node.js 24 or later with npm. Takes about a minute.
#
# To update: change VERSION, COMMIT and RELEASED together, rebuild, and open the
# explorer in a browser (verify/scenarios/graph-explorer.yml).

set -euo pipefail

VERSION="1.1.2"
COMMIT="1d62b508a35f1841ef628897f703706fe860e53b"   # the commit tag @gephi/gephi-lite@1.1.2 names
RELEASED="2026-11-19"                               # npm resolves nothing published after this day
UPSTREAM="https://github.com/gephi/gephi-lite"

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
target="$root/brain_site/gephi-lite"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

git init --quiet "$work"
cd "$work"
git fetch --quiet --depth 1 "$UPSTREAM.git" "$COMMIT"
git checkout --quiet FETCH_HEAD

# `npm install`, as upstream releases it: its lockfile lacks one peer dependency, so
# `npm ci` refuses it. Every other package comes from the lockfile.
npm install --before="$RELEASED" --no-audit --no-fund
# A relative base, so the app runs at whatever path the site publishes it.
CI=1 BASE_URL="./" npm run build

build="packages/gephi-lite/build"
find "$build" -name '*.map' -delete   # 24 MB of source maps
cp LICENSE.md "$build/LICENSE.txt"    # .txt: MkDocs would render a .md as a page
printf '{"version": "%s", "commit": "%s", "url": "%s/tree/%s"}\n' \
  "$VERSION" "$COMMIT" "$UPSTREAM" "$COMMIT" > "$build/source.json"

rm -rf "$target"
mv "$build" "$target"
echo "Gephi Lite $VERSION is in ${target#"$root"/} ($(du -sh "$target" | cut -f1))"
