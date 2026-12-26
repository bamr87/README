---
source_file: docs/consolidation.d/2026-10-20-wtd-and-chui.md
source_repo: bamr87/bamr87
source_url: https://github.com/bamr87/bamr87/blob/main/docs/consolidation.d/2026-10-20-wtd-and-chui.md
title: wtd and chui retired
---
# wtd and chui retired

**Retire (2026-10-20):** the `wtd` and `chui` submodules left `.gitmodules` and the registry (33→31). The hub's terminal bootstrap (`tools/setup-terminal.sh`, `setup.sh`'s status line, `devtools.conf`) now clones bamr87/bashos to `~/github/bashos` and installs from its `chui/` — a machine still linked into `~/github/chui` moves with `bashos chui install --skip-brew` (bashOS `chui/README.md`). The `fleet/v1` spec pointers (`SCHEMA.md`, `fleet.manifest.yml`, `HARNESS-OPS.md`, `harness_registry.py`) and the wtd launch config now name `gitorio/packages/wtd`. Neither checkout held unpushed work. Both originals were archived on 2026-10-20 (see [the ai-seed and csv-vscoode record](2026-10-20-ai-seed-and-csv-vscoode.md) for the wtd verification).
