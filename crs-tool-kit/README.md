# crs-tool-kit

Helper tooling for operating Oracle Clusterware / RAC / Exadata database
servers around patching — draining services, validating the environment
before and after a reboot, and similar day-of-patch chores.

All tools target **Python 3.6+** (no external dependencies), because Oracle
DB/grid hosts frequently ship an old vendor/system Python.

## Tools

| Tool | Purpose |
| --- | --- |
| [`nfs_mount_check.py`](nfs_mount_check.py) | Validate NFS mounts across database servers before and after a patch. |
| [`test_svc_connectivity.py`](test_svc_connectivity.py) | Test every Clusterware database/service for reachability using an invalid login (ORA-01017 == reachable). |
| [`db_svc_extract.py`](db_svc_extract.py) | Read registered databases/services via `srvctl config` and generate the `srvctl add ...` commands to recreate them. |
| [`check_lms_priority.py`](check_lms_priority.py) | Per database / per node table of the OS scheduling (RR / TS) of the LMS threads. |
| [`lms_realtime_check.sql`](lms_realtime_check.sql) | Instance-level "Number of realtime LMS's" (as in the AWR RAC statistics) from `X$KJMSDP`. |
| [`rman_crs_helper.py`](rman_crs_helper.py) | Run the same RMAN command(s) on every Clusterware database, in parallel, with one log file per database. |

---

## `check_lms_priority.py` / `lms_realtime_check.sql`

`lms_realtime_check.sql` (run in `sqlplus / as sysdba` on an instance) shows the
instance's own view of LMS priority from `X$KJMSDP` — the same figure AWR prints
as *Number of realtime LMS's*.

`check_lms_priority.py` verifies the **OS** side for every database registered in
Clusterware: one row per database, one column per node. From 18c the main
`ora_lmsN` process is always `TS`; the tool inspects the child thread named
`ora_lmsN_*`:

| Cell | Meaning | Color |
| --- | --- | --- |
| `2xRR` / `2xFF` | real-time class | green |
| `2xTS-20` | time-sharing with negative nice (23ai LMS / ASM) | green |
| `2xTS` | time-sharing, nice 0 (not elevated) | yellow |
| `-` | no instance of the database on that node | |

```bash
./check_lms_priority.py -c c03db01,c03db02,c03db03,c03db04
./check_lms_priority.py --db-filter 'earth|mars' --asm -v
```

Exit code `2` if any LMS is not elevated. `lms_priority_check.sh` is the
single-node (local) equivalent.

---

## `db_svc_extract.py`

Reads every database (`srvctl config database -db X`) and service
(`srvctl config service -db X`) registered in Clusterware / Oracle Restart
and prints a reviewable shell script of the `srvctl add ...` commands that
recreate them with the same settings. Only read-only `srvctl config` calls
are made; nothing is changed. Run it on a cluster node as the Oracle owner.

Per database: `add database` (home, spfile, pwfile, role, policy, disk
groups, …), `add instance` (admin-managed RAC), `disable database` if
disabled. Per service: `add service` with every non-default attribute
(preferred/available or server pool + cardinality, PDB, load-balancing
goals, failover/TAC settings, drain timeout, …), `disable service` if
disabled. `--start` appends `start` commands for enabled objects.

```bash
./db_svc_extract.py                                  # all databases to stdout
./db_svc_extract.py --db '^earth_c3$' -o recreate.sh # one database to a file
./db_svc_extract.py --service-filter '_dw$' --start
./db_svc_extract.py --no-services --grid-home /u01/app/19.0.0/grid
```

| Option | Description |
| --- | --- |
| `--db REGEX` | Only databases whose unique name matches. |
| `--service-filter REGEX` | Only services whose name matches. |
| `--no-services` | Database commands only. |
| `--start` | Also emit `srvctl start` commands. |
| `-o, --output FILE` | Write an executable script instead of stdout. |
| `--srvctl PATH` / `--grid-home PATH` | srvctl to use (default: Grid home from `/etc/oracle/olr.loc`, else `PATH`). |

Review before running on the target: paths, node names and disk groups must
exist there. Attribute names track 19c `srvctl add`; older releases may reject
newer flags (e.g. `-failover_restore`, `-drain_timeout`).

---

## `rman_crs_helper.py`

Maps every database registered in Clusterware (Grid `srvctl`), picks the
**first node where each database has a running instance**, and runs RMAN
there with a local connection (`connect target /`, OS authentication), plus
an optional recovery catalog. The RMAN command(s) are given on the command
line, so the same tool does crosscheck, report/delete obsolete, archivelog
purge, and so on, on all databases at once (`-p` in parallel).

```bash
# crosscheck + purge archivelogs on every database, 6 at a time, no prompt
./rman_crs_helper.py -c c03db01,c03db02,c03db03,c03db04,c03db05,c03db06 -p 6 -y \
    -e 'crosscheck archivelog all' -e 'delete noprompt archivelog all'

# read-only report with a recovery catalog (password from
# $RMAN_CATALOG_PASSWORD, or prompted once)
./rman_crs_helper.py -g dbs_group --catalog rco@catdb -e 'report obsolete'

# commands from a local file, only standby databases; show the plan only
./rman_crs_helper.py --cmdfile purge.rman --role standby --dry-run
```

Main output (exit code `2` if any FAIL):

```
DATABASE     NODE     INSTANCE   STATUS   RC  ELAPSED  NOTES
-----------  -------  ---------  -------  --  -------  ----------------------------------
c3g1db1p_c3  c03db01  c3g1db1p1  SUCCESS  0   0:07
DB26AI       -        -          SKIP     -   -        no running instance
venus_c3     c03db02  venus2     SUCCESS  0   0:19     warnings: RMAN-08120 x145 (see log)
```

- `STATUS` comes from the RMAN exit code (0 = `SUCCESS`, else `FAIL`);
  `SKIP` = RMAN not run (no running instance, node unreachable). For
  `SUCCESS` rows, `NOTES` lists RMAN/ORA warning codes found in the output
  (e.g. RMAN-08120/08137, archived log kept for the standby).
- Each execution creates `<log-dir>/rman_<YYYYmmdd_HHMMSS>/` with one
  `<db_unique_name>.log` per database (header, full RMAN output, exit code),
  `commands.rman` and `summary.txt`.
- The RMAN script goes over the SSH stdin (`rman cmdfile=/dev/stdin`): the
  catalog password never shows in `ps` or in a file on the node, it is masked
  in the logs, and RMAN stops at the first error.
- `NLS_DATE_FORMAT='DD-MON-YYYY HH24:MI:SS'` is exported before RMAN starts.
- Safe by default: only `list` / `report` / `show` / `validate` /
  `restore ... preview|validate` run without asking. Any other command shows
  the plan and asks `y/N` (`-y` to skip, required when not on a TTY).

| Option | Description |
| --- | --- |
| `-e, --command RMAN` | RMAN command; repeat for more (run in order). Missing `;` is added. |
| `--cmdfile FILE` | Local file with RMAN commands (no `connect` lines). |
| `--catalog USER[/PWD]@CONNSTR` | Also connect to a recovery catalog (default: nocatalog). |
| `-g FILE` / `-c LIST` | Servers (dcli style, default `~/dbs_group`). |
| `-l USER` / `-i KEY` | SSH user (default `oracle`) / private key. |
| `-p N` | Databases at the same time (default 4). Not RMAN channels. |
| `--channels N` / `--channel-type TYPE` | Wrap the commands in `run { allocate channel ch1..chN device type TYPE; ... }` (default type `disk`). Not allowed with `list` or your own `run`/`allocate`. Default 0 = database's configured parallelism. |
| `--db-filter REGEX` / `--role primary\|standby` | Select databases. |
| `--log-dir DIR` | Base log folder (default `./rman_logs`). |
| `--timeout SECS` | Max RMAN time per database (default 0 = no limit). |
| `-y`, `--dry-run`, `--no-color`, `--grid-home`, `--ssh-timeout` | As usual. |

---

## `test_svc_connectivity.py`

Maps every database and service registered in Oracle Clusterware (via the
Grid `srvctl`), resolves the listener endpoint each database answers on
(**`remote_listener`** for RAC / RAC One Node, **`local_listener`** for
single-instance), then opens a sqlplus connection to each service with a
deliberately **invalid** test user/password.

The logic: a login that is rejected with **`ORA-01017`** proves end-to-end
connectivity — the SCAN/listener accepted the request, routed it to the
service, and the instance answered the auth. So **ORA-01017 is reported as
`SUCCESS`**. Any other outcome (ORA-12514 service not registered, ORA-12541
no listener, TNS timeouts, …) is a real problem and is reported as `FAIL`
with the error code/description. The exit code is `2` if anything failed
(in `--vip` mode, only *unexpected* failures count — see below).

Output table: `DATABASE | SERVICE | RUNNING INSTANCES | RESULT | NOTES`.

### Connection model

- **Central fan-out** — run from a control host; it SSHes to the cluster
  nodes as oracle (passwordless keys / `BatchMode`).
- **Inventory** comes from the Grid-home `srvctl` on a coordinator node
  (`srvctl` is cluster-aware, so one node enumerates every database —
  read access works even across DB versions, e.g. a 23c Grid home reading
  19c databases).
- **Listener parameter** is read with `sqlplus / as sysdba` on a node
  actually running an instance of the database.
- **Multi-node layouts** are handled: each database's driver node is chosen
  from the nodes running *that* database (e.g. db1 on nodes 1/2, db2 on
  3/4). If a database's only running instance sits on an unreachable node,
  the test still runs via the SCAN from the coordinator.

### Usage

```bash
# All databases/services across the cluster, 8 tests in parallel
./test_svc_connectivity.py -c c03db01,c03db03,c03db04,c03db05,c03db06 -p 8

# Default server list is ~/dbs_group (dcli convention); or use -g FILE
./test_svc_connectivity.py -g dbservers.txt

# Filter by database or service name
./test_svc_connectivity.py --filter 'earth|mars'       # db OR service
./test_svc_connectivity.py --db-filter '_c3$'          # databases only
./test_svc_connectivity.py --service-filter 'online$'  # services only

# Test RAC databases through a specific node's VIP instead of the SCAN
# (the port is kept from remote_listener). Useful to verify that one node's
# local listener has the services registered: a service whose instance runs
# on that node returns SUCCESS, one that does not returns ORA-12514.
./test_svc_connectivity.py --vip c03db03
```

In `--vip` mode, an ORA-12514 for a service whose instance does **not** run
on the targeted node is *expected* — it is flagged in NOTES
(`[expected: <node> runs no instance of <db>]`), counted separately in the
summary (`… + N expected FAIL`), and does **not** set the exit code. Only
an *unexpected* failure (a service that does run on the node yet still
fails) counts as a real failure and exits `2`.

Example output:

```
DATABASE  SERVICE      RUNNING INSTANCES  RESULT   NOTES
--------  -----------  -----------------  -------  ------------------------------------------------
earth_c3  earth_dw     earth3,earth4      SUCCESS
earth_c3  earth_sales  earth3,earth4      SUCCESS
mars_c3   mars_oltp    mars3,mars4        FAIL     ORA-12514: TNS:listener does not currently know ...

summary : 2 SUCCESS, 1 FAIL, 0 SKIP   (test user 'svc_conn_test')
```

The `RUNNING INSTANCES` column shows instance names only; `NOTES` is left
blank for `SUCCESS` rows (only `FAIL`/`SKIP` carry a note).

### Options

| Option | Default | Description |
| --- | --- | --- |
| `-g, --group FILE` | `~/dbs_group` | Group file, one server per line. |
| `-c, --cells LIST` | — | Comma-separated server list. |
| `-l, --user USER` | `oracle` | SSH user to connect as. |
| `-i, --ssh-key KEYFILE` | — | SSH private key file (`ssh -i`). |
| `-p, --parallel N` | `8` | Max connection tests to run in parallel. |
| `-f, --filter REGEX` | — | Match database **or** service name. |
| `--db-filter REGEX` | — | Match database unique name only. |
| `--service-filter REGEX` | — | Match service name only. |
| `--vip NODE` | SCAN | Test RAC databases through this node's VIP instead of the SCAN, keeping the `remote_listener` port. Accepts a node name (VIP resolved via `srvctl`) or a VIP host/IP used verbatim. |
| `--test-user` / `--test-password` | `svc_conn_test` | Invalid credentials used for the login. |
| `--grid-home PATH` | auto (`/etc/oracle/olr.loc`) | Grid Infrastructure home. |
| `--ssh-timeout SECS` | `15` | SSH connect timeout. |
| `--login-timeout SECS` | `15` | Per-connection sqlplus timeout. |

### Result codes

| Code | Meaning |
| --- | --- |
| `SUCCESS` | Connection reached the DB and was rejected with ORA-01017 — connectivity proven. |
| `FAIL` | Any other error (ORA-12514 / 12541 / TNS timeout …); the code/description is in NOTES. |
| `SKIP` | Could not be tested (no running instance, no listener endpoint, or inventory error). |

### Requirements

- Passwordless SSH from the control host to `oracle@<each node>`.
- `oracle` must be able to run the Grid-home `srvctl` (read-only) and
  `sqlplus / as sysdba` on the nodes. `sqlplus` is used from each
  database's own Oracle home.

---

## `nfs_mount_check.py`

Database servers usually have a set of NFS mounts (backups, dumps, shared
staging, …) that **must** come back after a patch + reboot. This tool fans
out over SSH to a list of servers (dcli style), inspects each node's NFS
mounts, and prints a side-by-side table — **one column per server** — so a
filesystem mounted on one node but missing on another is obvious at a
glance. It also **write-tests** each mount as the connecting user (oracle),
proving oracle can actually write to the share after the patch, not just
that it is mounted.

### Connection model

- **Central fan-out.** Run it from one control host; it SSHes to each
  target **as the oracle user** (passwordless keys / `BatchMode`).
- Mount discovery reads `/proc/mounts` on each node — **no root required**.
- The write-test runs natively as the connecting (oracle) user.

### Server list (dcli conventions)

- `-g FILE` — a group file with one server per line (blank lines and
  `#`-comments ignored).
- `-c LIST` — a comma-separated list, e.g. `-c db01,db02`.
- If **neither** is given, it falls back to the default group file
  **`~/dbs_group`**.

### Mount identity

A table row is the **`(mountpoint, source-export)` pair**, e.g.
`(/u01/backup, nfssrv:/export/backup)`. This catches both *"mounted here
but not there"* and *"same path pointing at a different export"* after a
patch.

### Subcommands

| Subcommand | When | What it does |
| --- | --- | --- |
| `baseline` | **before** the patch | Captures the expected NFS mounts from every node into a greppable text snapshot. Prints the table. |
| `verify` | **after** the reboot | Re-inspects every node, runs the oracle write-test, and compares against the snapshot: every mount that existed before must be back and writable. Flags `MISS` / `NO-WR` / `EXTRA` per node. |
| `live` | anytime | Snapshot-free cross-node compare: builds the union of all NFS mounts seen right now and flags any node missing one another node has. Optional write-test. |
| `gen-commands` | NFS maintenance | Writes one self-contained `nfs_maint_<node>.sh` per node (takes `umount`/`mount`, sudo- and fstab-aware) for unmounting before an NFS-server maintenance and remounting after. Sourced from a live scan or a snapshot. |

### Typical patch workflow

```bash
# BEFORE the patch — snapshot the expected mounts of a 2-node cluster
./nfs_mount_check.py baseline -c db01,db02 -o /tmp/nfs_db01db02.txt

# ... patch + reboot db01 and db02 ...

# AFTER the reboot — re-check + oracle write-test, compare to snapshot
./nfs_mount_check.py verify -c db01,db02 -s /tmp/nfs_db01db02.txt
echo "exit code: $?"    # 0 = all good, 2 = problems found
```

By default `verify` lists **only the filesystems recorded in the snapshot**
— the ones you actually care about bringing back after the patch. Add
`--all` to also surface anything currently mounted that is *not* in the
snapshot (shown as `EXTRA`).

Every scan (`baseline` / `verify` / `live`) also reads `/etc/fstab` on each
node and prints a **warning for any mount that is mounted but has no fstab
entry** — those will not remount automatically after a reboot.

Using the default `~/dbs_group` and ignoring noisy auto-mounts:

```bash
./nfs_mount_check.py baseline -o /tmp/nfs_fleet.txt -e '^/home/' -e 'autosrv:'
./nfs_mount_check.py verify   -s /tmp/nfs_fleet.txt -e '^/home/' -e 'autosrv:'
```

### Example `verify` output

```
baseline captured: 2026-10-21T20:42:21   (user=oracle)
baseline servers : db01,db02

MOUNTPOINT   SOURCE                 db01  db02
-----------  ---------------------  ----  -----
/u01/backup  nfssrv:/export/WRONG   -     EXTRA
/u01/backup  nfssrv:/export/backup  OK    MISS
/u02/arch    nfssrv:/export/arch    OK    MISS

legend: OK=mounted & writable  |  NO-WR=mounted, oracle write FAILED  |  ...

RESULT: PROBLEMS FOUND — review MISS / NO-WR / EXTRA / ERR? above.
```

### Status codes

| Code | Meaning |
| --- | --- |
| `OK` | Mounted (and, with the write-test, writable by oracle). |
| `MNT` | Mounted; write-test was not run. |
| `RO` | Mounted **read-only** (`ro`) — a failing write is expected, **not** a problem. |
| `NO-WR` | Mounted **read-write** but oracle could **not** write (e.g. `root_squash`, perms). |
| `MISS` | Expected on this node but **not** mounted. |
| `EXTRA` | Mounted but **not** in the baseline. |
| `-` | Not expected and not present on this node. |
| `ERR?` | The node could not be inspected (SSH / collection failed). |

**Exit code is `2` whenever any problem is found** (`MISS` / `NO-WR` /
`EXTRA` / `ERR?`, or an inconsistency in `live` mode), so it drops into
patch automation easily. `RO` is informational and does **not** set the
exit code.

### NFS-server maintenance (`gen-commands`)

When the **NFS server** itself needs maintenance, you must unmount its
shares on every database server first, then remount them afterwards.
`gen-commands` writes **one self-contained script per node** —
`nfs_maint_<node>.sh` — that you copy to each host (or push with `dcli`):

```bash
# Generate BEFORE the maintenance (while everything is still mounted)
./nfs_mount_check.py gen-commands -c db01,db02 -d ./nfs_maint

# Forced + lazy umount (handy when the NFS server is already down/hung)
./nfs_mount_check.py gen-commands -c db01,db02 -d ./nfs_maint --force --lazy

# Build the scripts from a baseline snapshot instead of a live scan
./nfs_mount_check.py gen-commands -c db01,db02 -s /tmp/nfs_db01db02.txt
```

Each script takes `umount` or `mount` as its argument:

```bash
./nfs_maint_db01.sh umount     # before the NFS server goes down
./nfs_maint_db01.sh mount      # after it comes back
```

Generated script (excerpt):

```bash
#!/usr/bin/env bash
# NFS maintenance helper for db01 — generated by nfs_mount_check.py
set -u
SUDO=""
if [ "$(id -u)" -ne 0 ]; then SUDO="sudo"; fi     # elevate when not root
action="${1:-}"
case "$action" in
  umount)
    $SUDO umount /u01/backup   # nfssrv:/export/backup
    ;;
  mount)
    $SUDO mount /u01/backup   # nfssrv:/export/backup  (from /etc/fstab)
    ;;
  *) echo "usage: $0 {umount|mount}" >&2; exit 2 ;;
esac
```

- **sudo-aware** — the script elevates with `sudo` automatically when not
  run as root (mount/umount need root).
- **fstab-aware** — `mount` uses the fstab entry (`mount <mountpoint>`) when
  the filesystem is in `/etc/fstab`; otherwise it falls back to an explicit
  `mount -t <type> <source> <mountpoint>` with a warning comment.
- Paths with spaces are shell-quoted automatically. Nodes that can't be
  inspected (or have no NFS mounts) are reported as skipped.

### Options

| Option | Default | Description |
| --- | --- | --- |
| `-g, --group FILE` | `~/dbs_group` | Group file, one server per line. |
| `-c, --cells LIST` | — | Comma-separated server list. |
| `-l, --user USER` | `oracle` | SSH user to connect as. |
| `-e, --exclude REGEX` | — | Ignore mounts whose mountpoint **or** source matches; repeatable. |
| `-i, --ssh-key KEYFILE` | — | SSH private key file to authenticate with (passed to `ssh -i`). |
| `--timeout SECS` | `15` | SSH connect timeout. |
| `--parallel N` | `16` | Max parallel SSH connections. |
| `-o, --output FILE` | `nfs_baseline_<ts>.txt` | (`baseline`) snapshot file to write. |
| `-s, --snapshot FILE` | — | (`verify`, required) snapshot to compare against. |
| `--write-test` | off | (`baseline`, `live`) also run the oracle write-test. |
| `--no-write-test` | — | (`verify`) skip the write-test (on by default). |
| `--all` | off | (`verify`) also show mounted filesystems not in the snapshot (as `EXTRA`). |
| `-s, --snapshot FILE` | — | (`gen-commands`) build scripts from a snapshot instead of a live scan. |
| `-d, --output-dir DIR` | `.` | (`gen-commands`) directory to write the per-node scripts into. |
| `--force` / `--lazy` | off | (`gen-commands`) add `-f` / `-l` to the `umount` commands. |

### Snapshot format (greppable)

Tab-separated `mountpoint⇥source⇥present-on-servers`, with `#` header
lines — so plain `grep` works for ad-hoc manual validation:

```
# nfs_mount_check baseline
# captured: 2026-10-21T20:42:21
# user: oracle
# servers: db01,db02
/u01/backup	nfssrv:/export/backup	db01,db02
/u02/arch	nfssrv:/export/arch	db01,db02
```

```bash
grep '/u01/backup' /tmp/nfs_db01db02.txt
```

### Requirements

- Passwordless SSH from the control host to `oracle@<each target>`
  (`BatchMode` — a host needing a password fails fast rather than hanging).
- Python 3.6+ on the control host; `ssh` on `PATH`. Targets only need a
  readable `/proc/mounts` and a shell.

See [`nfs_mount_check-examples.sh`](nfs_mount_check-examples.sh) for more
copy/paste recipes, or run `./nfs_mount_check.py <subcommand> --help`.
