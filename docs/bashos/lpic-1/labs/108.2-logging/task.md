---
machines: debian
source_file: lpic-1/labs/108.2-logging/task.md
source_repo: bamr87/bashos
source_url: https://github.com/bamr87/bashos/blob/main/lpic-1/labs/108.2-logging/task.md
title: Configure rsyslog, logrotate and the journal
---
# Configure rsyslog, logrotate and the journal

Objective 108.2

1. Make rsyslog write every message of the facility `local3`, whatever its priority, to `/var/log/lab.log`.
2. Rotate `/var/log/lab.log` every week, keep four old files, and compress them. Do not complain if the log does not exist.
3. Make systemd-journald keep its journal on disk, and let it use 200 MB at most.
4. From the command line, log the message `The exam is near` with the tag `exam`, the facility `user` and the priority `warning`.
5. Save in `~/cron.txt` all journal entries of the unit `cron.service`.

Useful: `/etc/rsyslog.d/`, `/etc/logrotate.d/`, `logrotate -d`, `/etc/systemd/journald.conf`, `logger`, `journalctl`
