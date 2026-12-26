---
machines: vm
source_file: lpic-1/labs/102.6-cloned-machine/task.md
source_repo: bamr87/bashos
source_url: https://github.com/bamr87/bashos/blob/main/lpic-1/labs/102.6-cloned-machine/task.md
title: Make a cloned machine unique
---
# Make a cloned machine unique

Objective 102.6

This machine is a copy of a template. The copy still has the identity of the original.

1. Give it the hostname `clone1`.
2. Give it a new D-Bus machine ID.
3. Replace its SSH host keys: RSA, ECDSA and Ed25519.

Useful: `hostnamectl`, `/etc/machine-id`, `systemd-machine-id-setup`, `/etc/ssh/ssh_host_*`, `ssh-keygen -A`

A template that is prepared well has an empty `/etc/machine-id` and no host keys, and cloud-init creates both on the first boot.
