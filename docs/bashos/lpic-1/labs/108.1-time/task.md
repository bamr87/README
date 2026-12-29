---
machines: vm
source_file: lpic-1/labs/108.1-time/task.md
source_repo: bamr87/bashos
source_url: https://github.com/bamr87/bashos/blob/main/lpic-1/labs/108.1-time/task.md
title: Keep the clock right with chrony
---
# Keep the clock right with chrony

Objective 108.1

1. Make chrony use these servers, and no others: the pool `pool.ntp.org`, with `iburst`.
2. Allow clients in the network `10.0.3.0/24` to ask this machine for the time.
3. Make sure that chrony runs now and after a reboot.
4. The hardware clock is set to local time. Make the system keep it in UTC.
5. Set the hardware clock from the system clock.
6. In `~/answers`, fill in:
   - `ntp_port`: the UDP port of NTP
   - `ntpd_config`: the configuration file of the classic `ntpd`, which is not installed here

Useful: `/etc/chrony/chrony.conf` (on Red Hat `/etc/chrony.conf`), `chronyc sources`, `timedatectl`, `hwclock`
