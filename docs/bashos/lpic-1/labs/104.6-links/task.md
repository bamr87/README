---
machines: debian
source_file: lpic-1/labs/104.6-links/task.md
source_repo: bamr87/bashos
source_url: https://github.com/bamr87/bashos/blob/main/lpic-1/labs/104.6-links/task.md
title: Work with hard and symbolic links
---
# Work with hard and symbolic links

Objective 104.6

In `~/app`:

1. `current` is a symbolic link to `releases/v1`. Make it point to `releases/v2`, with a relative path.
2. Create `backup/notes.txt` as a hard link to `notes.txt`.
3. Somewhere in `~/app` there is another name for the same file as `config.ini`. In `~/answers`, fill in `other_name`: its full path.
4. Delete the symbolic links in `~/app/links` that lead nowhere. Keep the ones that work.

Useful: `ln`, `ls -li`, `readlink`, `find -samefile`, `find -xtype l`
