---
machines: vm
source_file: lpic-1/labs/103.6-priorities/task.md
source_repo: bamr87/bashos
source_url: https://github.com/bamr87/bashos/blob/main/lpic-1/labs/103.6-priorities/task.md
title: Give processes less or more of the processor
---
# Give processes less or more of the processor

Objective 103.6

The processes `crunch` and `important` are running.

1. Give `crunch` the nice value 10 while it runs.
2. Give `important` the nice value -5.
3. Start `/usr/local/bin/indexer` in the background with the nice value 15.
4. In `~/answers`, fill in `default_nice`: the nice value of a process that you start without any option.

Useful: `ps -eo pid,ni,comm`, `nice`, `renice`, `top` (its key `r`)
