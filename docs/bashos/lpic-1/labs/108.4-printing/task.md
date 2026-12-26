---
machines: debian
source_file: lpic-1/labs/108.4-printing/task.md
source_repo: bamr87/bashos
source_url: https://github.com/bamr87/bashos/blob/main/lpic-1/labs/108.4-printing/task.md
title: Manage printers and print jobs
---
# Manage printers and print jobs

Objective 108.4

CUPS runs on this machine. The printers themselves do not exist, so jobs stay in their queues.

1. Create the print queue `office` for the network printer at `socket://printer.lpic1.test:9100`. It must accept jobs and be enabled.
2. Make `office` the default printer of the system.
3. The queue `reception` holds several jobs. Cancel only the job for the file `draft.txt`.
4. `reception` was stopped, and it rejects new jobs. Make it work again.
5. In `~/answers`, fill in `cups_port`: the port on which the web interface of CUPS listens.

Useful: `lpadmin`, `lpstat -t`, `lpq`, `lprm`, `cancel`, `cupsenable`, `cupsaccept`, `lpoptions`
