---
machines: debian
source_file: lpic-1/labs/102.3-shared-libraries/task.md
source_repo: bamr87/bashos
source_url: https://github.com/bamr87/bashos/blob/main/lpic-1/labs/102.3-shared-libraries/task.md
title: Repair a program that cannot find its library
---
# Repair a program that cannot find its library

Objective 102.3

The program `greet` stops with an error about a shared library. The library is on this machine, somewhere under `/opt`.

1. In `~/answers`, fill in `missing_library`: the name that `greet` looks for.
2. Make `greet` work for every user, now and after a reboot. Leave the library where it is, and do not use `LD_LIBRARY_PATH`.

Useful: `ldd`, `ldconfig`, `/etc/ld.so.conf`, `find`
