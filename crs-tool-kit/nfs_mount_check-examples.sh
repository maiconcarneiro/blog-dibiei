#!/usr/bin/env bash
#
# nfs_mount_check-examples.sh — usage recipes for nfs_mount_check.py
#
# Central fan-out tool: run from one control host; it SSHes to each target
# as the oracle user (passwordless keys / BatchMode), reads /proc/mounts,
# and prints a per-server comparison table. See the script's --help and the
# module docstring for the full reference.
#
# These are copy/paste examples — not meant to be executed top-to-bottom.

############################################################################
# 1. The patch workflow: baseline BEFORE, verify AFTER
############################################################################

# -- Before the patch: snapshot the expected NFS mounts of a 2-node cluster
./nfs_mount_check.py baseline -c db01,db02 -o /tmp/nfs_db01db02.txt

# ... patch + reboot db01 and db02 ...

# -- After the reboot: every baseline mount must be back AND writable by
#    oracle (the write-test runs by default in verify). Exit code 2 if not.
#    By default verify lists ONLY the filesystems in the snapshot.
./nfs_mount_check.py verify -c db01,db02 -s /tmp/nfs_db01db02.txt
echo "verify exit code: $?"   # 0 = all good, 2 = MISS/NO-WR/EXTRA/ERR?

# -- Same, but also surface anything mounted that is NOT in the snapshot
#    (shown as EXTRA):
./nfs_mount_check.py verify -c db01,db02 -s /tmp/nfs_db01db02.txt --all


############################################################################
# 2. Server list from a dcli-style group file (-g)
############################################################################

# dbservers.txt: one server per line; blank lines and #comments ignored
#   db01
#   db02
#   db03
#   db04
./nfs_mount_check.py baseline -g dbservers.txt -o /tmp/nfs_fleet.txt
./nfs_mount_check.py verify   -g dbservers.txt -s /tmp/nfs_fleet.txt

# If neither -g nor -c is given, it falls back to the dcli default
# group file ~/dbs_group:
./nfs_mount_check.py baseline -o /tmp/nfs_fleet.txt    # reads ~/dbs_group
./nfs_mount_check.py live                              # reads ~/dbs_group


############################################################################
# 3. Ignore mounts you don't care about (-e, repeatable regex)
############################################################################

# Exclude home auto-mounts and anything served by the autofs NFS server.
# The regex is matched against BOTH the mountpoint and the source export.
./nfs_mount_check.py baseline -g dbservers.txt \
    -e '^/home/' \
    -e 'autosrv:' \
    -e '/nfs_scratch($|/)'


############################################################################
# 4. Snapshot-free cross-node compare (live) — no baseline needed
############################################################################

# Builds the union of all NFS mounts seen across the nodes right now and
# flags any node missing a mount the others have. Add --write-test to also
# prove oracle can write.
./nfs_mount_check.py live -g dbservers.txt
./nfs_mount_check.py live -c db01,db02,db03,db04 --write-test


############################################################################
# 5. NFS-server maintenance: generate umount/mount commands (gen-commands)
############################################################################

# When the NFS SERVER needs maintenance, unmount its shares on every DB
# server first, then remount afterwards. gen-commands writes ONE script per
# node (nfs_maint_<node>.sh). Generate them BEFORE the maintenance, while
# everything is still mounted:
./nfs_mount_check.py gen-commands -c db01,db02 -d ./nfs_maint

# Each generated script takes umount|mount and self-elevates with sudo:
#   ./nfs_maint_db01.sh umount     # before the NFS server goes down
#   ./nfs_maint_db01.sh mount      # after it comes back

# Forced + lazy umount (NFS hangs when the server is already down):
./nfs_mount_check.py gen-commands -c db01,db02 -d ./nfs_maint --force --lazy

# Build the scripts from a baseline snapshot instead of a live scan
# (works even after the filesystems are already unmounted):
./nfs_mount_check.py gen-commands -g dbservers.txt -s /tmp/nfs_fleet.txt -d ./nfs_maint

# Notes:
#  - `mount` uses the /etc/fstab entry when present, else an explicit
#    `mount -t <type> <source> <mountpoint>` with a warning.
#  - the source export is printed as a trailing comment for cross-checking.


############################################################################
# 6. Connection tuning
############################################################################

# Connect as a different user (default is oracle)
./nfs_mount_check.py live -c db01,db02 -l grid

# Authenticate with a specific SSH private key (-i / --ssh-key)
./nfs_mount_check.py verify -c db01,db02 -s /tmp/nfs_db01db02.txt \
    -i ~/.ssh/patch_key

# Big fleet: raise parallelism, shorten the connect timeout
./nfs_mount_check.py baseline -g dbservers.txt --parallel 32 --timeout 8


############################################################################
# 7. Manual validation against the greppable snapshot
############################################################################

# The snapshot is tab-separated: mountpoint <TAB> source <TAB> present_on
#   /u01/backup   nfssrv:/export/backup   db01,db02
# so plain grep works for ad-hoc checks:
grep '/u01/backup' /tmp/nfs_db01db02.txt
grep -c $'\tnfssrv:' /tmp/nfs_db01db02.txt     # how many mounts from nfssrv
