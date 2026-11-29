#!/usr/bin/env python3
"""
nfs_mount_check.py — NFS mount validation helper for database-server patching.

Database servers (typically RAC/Exadata nodes) often have a set of NFS
mounts (backups, dumps, shared staging, etc.) that MUST come back after a
patch + reboot. This tool fans out over SSH to a list of servers (dcli
style: `-g groupfile` or `-c node1,node2,...`), inspects each node's NFS
mounts, and prints a side-by-side table — one column per server — so a
filesystem mounted on one node but missing on another is obvious at a
glance.

It also write-tests each mount as the connecting user (oracle), so you can
prove the oracle account can actually write to the share after the patch,
not just that it is mounted.

Three subcommands:

  baseline   Capture the expected NFS mounts from every node BEFORE the
             patch and save them to a greppable text snapshot. Prints the
             table too.

  verify     Re-inspect every node AFTER the reboot, run the oracle
             write-test, and compare against a baseline snapshot: every
             mount that existed before must be back and writable. Flags
             MISSING / NO-WRITE / EXTRA per node.

  live       Snapshot-free cross-node compare: build the union of all NFS
             mounts seen across the nodes right now and flag any node that
             is missing one another node has. Optional write-test.

  gen-commands
             Write one self-contained `nfs_maint_<node>.sh` per node for
             NFS-server maintenance. Each script takes `umount` or `mount`
             as its argument, elevates with sudo when not run as root, and
             for `mount` uses the fstab entry when present (falling back to
             an explicit `mount -t` when the filesystem is not in fstab).
             Sourced from a live scan or from a snapshot.

Notes:
  * Read-only mounts (fstype option `ro`) are reported as RO rather than a
    write failure — a failing write there is expected, not a problem.
  * Every scan also reads /etc/fstab; mounts that are mounted but not in
    fstab are flagged (they will not remount automatically after a reboot).
  * `verify` shows only the filesystems recorded in the snapshot by default;
    pass `--all` to also list currently-mounted extras.

Connection model (confirmed for this toolkit):
  * Central fan-out. Run from one control host; the script SSHes to each
    target as the oracle user (passwordless keys / BatchMode).
  * Mount discovery reads /proc/mounts on each node (no root needed).
  * The write-test runs natively as the connecting (oracle) user.

Mount identity:
  * A table row is the (mountpoint, source-export) pair, e.g.
    (/u01/backup, nfssrv:/export/backup). This catches both "mounted here
    but not there" and "same path pointing at a different export".

Examples:
    # Before the patch: snapshot the two nodes of a cluster
    ./nfs_mount_check.py baseline -c db01,db02 -o /tmp/nfs_db01db02.txt

    # ... patch + reboot the nodes ...

    # After the reboot: verify everything is back and oracle can write
    ./nfs_mount_check.py verify -c db01,db02 -s /tmp/nfs_db01db02.txt

    # Using a dcli-style group file and ignoring noisy auto-mounts
    ./nfs_mount_check.py baseline -g dbservers.txt -e '^/home/' -e 'autofs'

    # No snapshot — just compare the nodes against each other right now
    ./nfs_mount_check.py live -g dbservers.txt --write-test

The group file (`-g`) is one server per line; blank lines and lines
starting with `#` are ignored (dcli convention). `-c` is a comma-separated
list. If neither `-g` nor `-c` is given, the script falls back to the
dcli-style default group file `~/dbs_group`.
"""

# Targets Python 3.6+ (no dataclasses, no subprocess.run(capture_output=),
# no f-string '=' debugging). Oracle DB/grid hosts frequently ship an old
# vendor/system Python, so this deliberately stays within 3.6.

import argparse
import os
import re
import shlex
import subprocess
import sys
from collections import namedtuple
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Dict, List, Optional, Set, Tuple

# NFS filesystem types we care about in /proc/mounts.
NFS_FSTYPES = ("nfs", "nfs4")

# A mount key is the (mountpoint, source) pair.
MountKey = Tuple[str, str]

# Per-mount detail captured from /proc/mounts.
MountInfo = namedtuple("MountInfo", ["fstype", "options"])

# Sentinel separating /proc/mounts from /etc/fstab in the single SSH call.
FSTAB_MARKER = "===NFSCHK_FSTAB==="

# Per-server, per-mount status codes used in the table.
ST_OK = "OK"          # mounted (and, for verify/write-test, writable)
ST_MOUNTED = "MNT"    # mounted, write-test not run
ST_READONLY = "RO"    # mounted read-only (write not expected — not a problem)
ST_NOWRITE = "NO-WR"  # mounted read-write but oracle could not write
ST_MISSING = "MISS"   # expected here but not mounted
ST_EXTRA = "EXTRA"    # mounted but not in the baseline
ST_ABSENT = "-"       # not expected and not present on this node
ST_ERROR = "ERR?"     # could not inspect this node (SSH/collection failed)


def is_readonly(options: str) -> bool:
    """True if a /proc/mounts options string marks the mount read-only."""
    return "ro" in options.split(",")


# --------------------------------------------------------------------------
# SSH / remote execution
# --------------------------------------------------------------------------

class Node:
    """A target server and the result of inspecting it."""

    def __init__(self, host: str) -> None:
        self.host = host
        # mounts: MountKey -> MountInfo (fstype, options) from /proc/mounts
        self.mounts = {}            # type: Dict[MountKey, MountInfo]
        # write results: MountKey -> True (ok) / False (failed)
        self.writes = {}            # type: Dict[MountKey, bool]
        # mountpoints that have an /etc/fstab entry on this node
        self.fstab = set()          # type: Set[str]
        self.error = None           # type: Optional[str]

    def in_fstab(self, key: MountKey) -> bool:
        return key[0] in self.fstab

    @property
    def short(self) -> str:
        """Short hostname for column headers."""
        return self.host.split(".")[0]


def ssh_run(host: str, user: str, remote_cmd: str,
            ssh_key: Optional[str], timeout: int) -> Tuple[int, str, str]:
    """Run `remote_cmd` on host over SSH as `user`. Returns (rc, out, err).

    Uses BatchMode so a host needing a password/keyboard-interactive auth
    fails fast instead of hanging the whole run. `ssh_key`, if given, is
    passed as the identity file (`ssh -i`).
    """
    cmd = [
        "ssh",
        "-o", "BatchMode=yes",
        "-o", "StrictHostKeyChecking=no",
        "-o", "ConnectTimeout={0}".format(timeout),
    ]
    if ssh_key:
        cmd += ["-i", ssh_key]
    cmd += ["{0}@{1}".format(user, host), remote_cmd]
    try:
        # stdout/stderr=PIPE + universal_newlines for 3.6 compatibility
        # (not capture_output=/text=, which need 3.7+).
        proc = subprocess.run(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            universal_newlines=True,
        )
    except FileNotFoundError:
        return 127, "", "`ssh` was not found on PATH."
    return proc.returncode, proc.stdout, proc.stderr


def unescape_mount_field(field: str) -> str:
    """/proc/mounts octal-escapes space (\\040), tab (\\011), newline
    (\\012) and backslash (\\134). Decode them back."""
    return (field.replace("\\040", " ")
                 .replace("\\011", "\t")
                 .replace("\\012", "\n")
                 .replace("\\134", "\\"))


def parse_proc_mounts(text: str) -> Dict[MountKey, MountInfo]:
    """Parse /proc/mounts content and return {(mountpoint, source):
    MountInfo(fstype, options)} for NFS mounts only."""
    mounts = {}  # type: Dict[MountKey, MountInfo]
    for line in text.splitlines():
        fields = line.split()
        if len(fields) < 4:
            continue
        source, mountpoint, fstype, options = fields[0], fields[1], fields[2], fields[3]
        if fstype not in NFS_FSTYPES:
            continue
        key = (unescape_mount_field(mountpoint), unescape_mount_field(source))
        mounts[key] = MountInfo(fstype=fstype, options=options)
    return mounts


def parse_fstab(text: str) -> Set[str]:
    """Return the set of mountpoints (field 2) declared in /etc/fstab,
    ignoring comments and blank lines."""
    mountpoints = set()  # type: Set[str]
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        fields = line.split()
        if len(fields) < 2:
            continue
        mountpoints.add(unescape_mount_field(fields[1]))
    return mountpoints


def inspect_node(node: Node, user: str, ssh_key: Optional[str],
                 timeout: int) -> None:
    """Collect NFS mounts and /etc/fstab mountpoints from a node in one SSH
    call (fills node.mounts / node.fstab / node.error)."""
    remote = ("cat /proc/mounts; echo {0}; cat /etc/fstab 2>/dev/null"
              .format(FSTAB_MARKER))
    rc, out, err = ssh_run(node.host, user, remote, ssh_key, timeout)
    if rc != 0:
        node.error = (err.strip() or out.strip()
                      or "ssh exited {0}".format(rc))
        return
    if FSTAB_MARKER in out:
        proc_part, fstab_part = out.split(FSTAB_MARKER, 1)
    else:
        proc_part, fstab_part = out, ""
    node.mounts = parse_proc_mounts(proc_part)
    node.fstab = parse_fstab(fstab_part)


def write_test_node(node: Node, mountpoints: List[str], user: str,
                    ssh_key: Optional[str], timeout: int) -> None:
    """Run the oracle write-test for each mountpoint on a node in a single
    SSH call. Fills node.writes keyed by every MountKey whose mountpoint is
    in `mountpoints`.

    For each mountpoint we create a unique dotfile, write to it, fsync-ish
    (echo), then remove it. A line `<mountpoint>\\t<OK|FAIL>` is emitted per
    mount so the result can be matched back reliably even if a path has odd
    characters.
    """
    if not mountpoints:
        return
    tag = "nfschk_{0}_{1}".format(node.short, os.getpid())
    # Build a small remote shell loop. Mountpoints are passed as a
    # newline-delimited heredoc to avoid quoting headaches with spaces.
    script_lines = [
        "stamp=$(date +%s)",
        'while IFS= read -r mp; do',
        '  [ -z "$mp" ] && continue',
        '  f="$mp/.{tag}_${{stamp}}"'.format(tag=tag),
        '  if ( touch "$f" && echo ok > "$f" && rm -f "$f" ) 2>/dev/null; then',
        '    printf "%s\\tOK\\n" "$mp"',
        '  else',
        '    rm -f "$f" 2>/dev/null',
        '    printf "%s\\tFAIL\\n" "$mp"',
        '  fi',
        "done <<'__NFS_MP_EOF__'",
    ]
    script_lines += mountpoints
    script_lines.append("__NFS_MP_EOF__")
    remote_cmd = "\n".join(script_lines)

    rc, out, err = ssh_run(node.host, user, remote_cmd, ssh_key, timeout)
    if rc != 0 and not out.strip():
        # Whole write-test call failed; leave writes empty (table shows MNT).
        return
    result = {}  # type: Dict[str, bool]
    for line in out.splitlines():
        if "\t" not in line:
            continue
        mp, status = line.rsplit("\t", 1)
        result[mp] = (status.strip() == "OK")
    # Map mountpoint results back onto full (mountpoint, source) keys.
    for key in node.mounts:
        mp = key[0]
        if mp in result:
            node.writes[key] = result[mp]


# --------------------------------------------------------------------------
# Collection across all nodes (parallel)
# --------------------------------------------------------------------------

def collect(nodes: List[Node], user: str, ssh_key: Optional[str], timeout: int,
            do_write_test: bool, exclude: List[str],
            workers: int) -> None:
    """Inspect every node in parallel, apply exclusions, and optionally run
    the write-test."""
    patterns = [re.compile(p) for p in exclude]

    def excluded(key: MountKey) -> bool:
        mountpoint, source = key
        for pat in patterns:
            if pat.search(mountpoint) or pat.search(source):
                return True
        return False

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(inspect_node, n, user, ssh_key, timeout): n
                   for n in nodes}
        for fut in as_completed(futures):
            fut.result()  # inspect_node stores errors on the node itself

    # Drop excluded mounts before anything else looks at them.
    for node in nodes:
        for key in list(node.mounts):
            if excluded(key):
                del node.mounts[key]

    if not do_write_test:
        return

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = []
        for node in nodes:
            if node.error:
                continue
            mps = sorted({key[0] for key in node.mounts})
            futures.append(pool.submit(write_test_node, node, mps, user,
                                       ssh_key, timeout))
        for fut in as_completed(futures):
            fut.result()


# --------------------------------------------------------------------------
# Snapshot (greppable text) I/O
# --------------------------------------------------------------------------

SNAP_SEP = "\t"


def write_snapshot(path: str, nodes: List[Node], user: str) -> None:
    """Write a greppable text snapshot. One mount per line:

        <mountpoint><TAB><source><TAB><comma-separated servers present>

    Header comment lines start with '#'. grep-friendly: e.g.
        grep '/u01/backup' snapshot.txt
    """
    # Build union of all (mountpoint, source) keys and the servers each is on.
    present = {}  # type: Dict[MountKey, List[str]]
    for node in nodes:
        for key in node.mounts:
            present.setdefault(key, []).append(node.short)

    servers = ",".join(n.short for n in nodes)
    lines = [
        "# nfs_mount_check baseline",
        "# captured: {0}".format(datetime.now().isoformat(timespec="seconds")),
        "# user: {0}".format(user),
        "# servers: {0}".format(servers),
        "# columns: mountpoint{sep}source{sep}present_on".format(sep="<TAB>"),
    ]
    for key in sorted(present):
        mountpoint, source = key
        hosts = ",".join(sorted(present[key]))
        lines.append(SNAP_SEP.join([mountpoint, source, hosts]))

    with open(path, "w") as fh:
        fh.write("\n".join(lines) + "\n")


def read_snapshot(path: str) -> Tuple[Dict[MountKey, List[str]], Dict[str, str]]:
    """Read a snapshot file. Returns (expected, meta) where expected maps
    (mountpoint, source) -> [servers it was present on] and meta holds the
    header fields (user, servers, captured)."""
    expected = {}  # type: Dict[MountKey, List[str]]
    meta = {}      # type: Dict[str, str]
    with open(path) as fh:
        for raw in fh:
            line = raw.rstrip("\n")
            if not line.strip():
                continue
            if line.startswith("#"):
                m = re.match(r"#\s*(captured|user|servers):\s*(.*)$", line)
                if m:
                    meta[m.group(1)] = m.group(2).strip()
                continue
            parts = line.split(SNAP_SEP)
            if len(parts) < 2:
                continue
            mountpoint, source = parts[0], parts[1]
            hosts = parts[2].split(",") if len(parts) > 2 and parts[2] else []
            expected[(mountpoint, source)] = hosts
    return expected, meta


# --------------------------------------------------------------------------
# Table rendering
# --------------------------------------------------------------------------

def render_table(rows: List[List[str]], headers: List[str]) -> str:
    """Render a simple fixed-width text table with a header rule."""
    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))

    def fmt(cells: List[str]) -> str:
        return "  ".join(cell.ljust(widths[i]) for i, cell in enumerate(cells))

    out = [fmt(headers), "  ".join("-" * w for w in widths)]
    out += [fmt(row) for row in rows]
    return "\n".join(out)


def status_for(node: Node, key: MountKey, expected_here: Optional[bool],
               write_tested: bool) -> str:
    """Compute the per-cell status code for a node/mount.

    expected_here:
        True  -> this mount was expected on this node (baseline present_on)
        False -> this mount was NOT expected on this node
        None  -> no baseline notion of per-node expectation (baseline/live)
    """
    if node.error:
        return ST_ERROR
    if key not in node.mounts:
        return ST_MISSING if expected_here else ST_ABSENT
    # Mounted here.
    if expected_here is False:
        # present now but baseline didn't have it here — flag it
        return ST_EXTRA
    if is_readonly(node.mounts[key].options):
        # read-only mount: a failing write is expected, not a problem
        return ST_READONLY
    if write_tested:
        if key in node.writes:
            return ST_OK if node.writes[key] else ST_NOWRITE
        # write-test requested but no result came back for this mount
        return ST_MOUNTED
    return ST_MOUNTED


def build_table(nodes: List[Node], keys: List[MountKey],
                expected: Optional[Dict[MountKey, List[str]]],
                write_tested: bool) -> Tuple[str, bool]:
    """Build the comparison table. Returns (text, problems_found)."""
    headers = ["MOUNTPOINT", "SOURCE"] + [n.short for n in nodes]
    rows = []  # type: List[List[str]]
    problems = False

    for key in keys:
        mountpoint, source = key
        row = [mountpoint, source]
        exp_hosts = None  # type: Optional[List[str]]
        if expected is not None:
            exp_hosts = expected.get(key, [])
        for node in nodes:
            if exp_hosts is None:
                expected_here = None  # type: Optional[bool]
            else:
                expected_here = node.short in exp_hosts
            st = status_for(node, key, expected_here, write_tested)
            if st in (ST_MISSING, ST_NOWRITE, ST_EXTRA, ST_ERROR):
                problems = True
            row.append(st)
        rows.append(row)

    return render_table(rows, headers), problems


def legend(write_tested: bool, mode: str) -> str:
    items = []
    if write_tested:
        items.append("{0}=mounted & writable".format(ST_OK))
        items.append("{0}=mounted but oracle write FAILED".format(ST_NOWRITE))
    else:
        items.append("{0}=mounted (no write-test)".format(ST_MOUNTED))
    items.append("{0}=mounted read-only (write not expected)".format(ST_READONLY))
    if mode == "verify":
        items.append("{0}=expected but NOT mounted".format(ST_MISSING))
        items.append("{0}=mounted but not in baseline".format(ST_EXTRA))
    elif mode == "live":
        items.append("{0}=not mounted on every node".format(ST_MISSING))
    items.append("{0}=not present on node".format(ST_ABSENT))
    items.append("{0}=node could not be inspected".format(ST_ERROR))
    return "legend: " + "  |  ".join(items)


# --------------------------------------------------------------------------
# Server-list resolution (-g / -c)
# --------------------------------------------------------------------------

# dcli-style default group file used when neither -g nor -c is given.
DEFAULT_GROUP_FILE = os.path.join(os.path.expanduser("~"), "dbs_group")


def _read_group_file(path: str, is_default: bool) -> List[str]:
    if not os.path.exists(path):
        if is_default:
            raise SystemExit(
                "error: no -g/--group or -c/--cells given and the default "
                "group file '{0}' does not exist.\n"
                "       Create it (one server per line) or pass -g FILE / "
                "-c server1,server2.".format(path))
        raise SystemExit("error: group file '{0}' does not exist".format(path))
    servers = []
    with open(path) as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            servers.append(line.split()[0])
    if not servers:
        raise SystemExit("error: group file '{0}' has no servers".format(path))
    return servers


def resolve_servers(args: argparse.Namespace) -> List[str]:
    if args.cells:
        servers = [s.strip() for s in args.cells.split(",") if s.strip()]
        if not servers:
            raise SystemExit("error: -c/--cells list is empty")
        return servers
    if args.group:
        return _read_group_file(args.group, is_default=False)
    # Neither -g nor -c: fall back to the dcli-style default group file.
    return _read_group_file(DEFAULT_GROUP_FILE, is_default=True)


# --------------------------------------------------------------------------
# Subcommands
# --------------------------------------------------------------------------

def cmd_baseline(args: argparse.Namespace) -> int:
    nodes = [Node(h) for h in resolve_servers(args)]
    collect(nodes, args.user, args.ssh_key, args.timeout,
            do_write_test=args.write_test, exclude=args.exclude or [],
            workers=args.parallel)

    keys = sorted({k for n in nodes for k in n.mounts})
    table, _ = build_table(nodes, keys, expected=None,
                           write_tested=args.write_test)
    print(table)
    print()
    print(legend(args.write_test, "baseline"))

    _print_fstab_warnings(nodes)

    out_path = args.output or ("nfs_baseline_{0}.txt"
                               .format(datetime.now().strftime("%Y%m%d_%H%M%S")))
    write_snapshot(out_path, nodes, args.user)
    print()
    print("baseline saved to: {0}".format(out_path))
    print("  ({0} NFS mounts across {1} servers)".format(len(keys), len(nodes)))

    errs = [n.short for n in nodes if n.error]
    if errs:
        _print_errors(nodes)
        return 2
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    expected, meta = read_snapshot(args.snapshot)
    if not expected:
        raise SystemExit("error: snapshot '{0}' has no mounts"
                         .format(args.snapshot))

    nodes = [Node(h) for h in resolve_servers(args)]
    collect(nodes, args.user, args.ssh_key, args.timeout,
            do_write_test=args.write_test, exclude=args.exclude or [],
            workers=args.parallel)

    # By default show only the mounts listed in the snapshot. With --all,
    # also include anything currently mounted that is not in the snapshot
    # (those extra mounts then show up as EXTRA).
    if args.show_all:
        keys = sorted(set(expected) | {k for n in nodes for k in n.mounts})
    else:
        keys = sorted(expected)
    table, problems = build_table(nodes, keys, expected=expected,
                                  write_tested=args.write_test)
    print("baseline captured: {0}   (user={1})"
          .format(meta.get("captured", "?"), meta.get("user", "?")))
    print("baseline servers : {0}".format(meta.get("servers", "?")))
    if not args.show_all:
        print("showing snapshot filesystems only (use --all to include extras)")
    print()
    print(table)
    print()
    print(legend(args.write_test, "verify"))

    _print_fstab_warnings(nodes, keys)

    errs = [n.short for n in nodes if n.error]
    if errs:
        _print_errors(nodes)

    if problems or errs:
        print()
        print("RESULT: PROBLEMS FOUND — review MISS / NO-WR / EXTRA / ERR? above.")
        return 2
    print()
    print("RESULT: OK — all expected NFS mounts are present"
          + (" and writable by {0}.".format(args.user) if args.write_test else "."))
    return 0


def cmd_live(args: argparse.Namespace) -> int:
    nodes = [Node(h) for h in resolve_servers(args)]
    collect(nodes, args.user, args.ssh_key, args.timeout,
            do_write_test=args.write_test, exclude=args.exclude or [],
            workers=args.parallel)

    keys = sorted({k for n in nodes for k in n.mounts})

    # Build per-node expectation as the union (every mount should be on every
    # node that is reachable) so "mounted here but not there" shows as MISS.
    reachable = [n.short for n in nodes if not n.error]
    expected = {k: list(reachable) for k in keys}

    table, problems = build_table(nodes, keys, expected=expected,
                                  write_tested=args.write_test)
    print(table)
    print()
    print(legend(args.write_test, "live"))

    _print_fstab_warnings(nodes)

    errs = [n.short for n in nodes if n.error]
    if errs:
        _print_errors(nodes)

    if problems or errs:
        print()
        print("RESULT: INCONSISTENT — review MISS / NO-WR / ERR? above "
              "(mount not on every node, oracle write failed, or node "
              "unreachable).")
        return 2
    print()
    print("RESULT: CONSISTENT — every NFS mount is present on every node.")
    return 0


# A mount as needed for script generation. fstype/in_fstab are None when the
# source is a snapshot (which does not record them).
GenMount = namedtuple("GenMount", ["mountpoint", "source", "fstype", "in_fstab"])


def _gen_mounts_per_node(args: argparse.Namespace, nodes: List[Node]
                         ) -> Dict[str, List[GenMount]]:
    """Return {server_short: [sorted GenMount ...]} for gen-commands, sourced
    either from a snapshot (-s) or a live SSH scan."""
    patterns = [re.compile(p) for p in (args.exclude or [])]

    def excluded(mountpoint: str, source: str) -> bool:
        return any(p.search(mountpoint) or p.search(source) for p in patterns)

    result = {n.short: [] for n in nodes}  # type: Dict[str, List[GenMount]]
    if args.snapshot:
        expected, _ = read_snapshot(args.snapshot)
        if not expected:
            raise SystemExit("error: snapshot '{0}' has no mounts"
                             .format(args.snapshot))
        for (mountpoint, source), hosts in expected.items():
            if excluded(mountpoint, source):
                continue
            for node in nodes:
                if node.short in hosts:
                    result[node.short].append(
                        GenMount(mountpoint, source, None, None))
    else:
        collect(nodes, args.user, args.ssh_key, args.timeout,
                do_write_test=False, exclude=args.exclude or [],
                workers=args.parallel)
        for node in nodes:
            if node.error:
                continue
            for key in node.mounts:
                info = node.mounts[key]
                result[node.short].append(
                    GenMount(key[0], key[1], info.fstype,
                             node.in_fstab(key)))
    for short in result:
        result[short] = sorted(result[short])
    return result


def _build_maint_script(short: str, mounts: List[GenMount],
                        umount_flags: str, from_snapshot: bool) -> str:
    """Build a self-contained maintenance shell script for one node.

    The script takes `umount` or `mount` as its argument, elevates with sudo
    when not run as root, and (for mount) uses `mount <mountpoint>` when the
    filesystem is in /etc/fstab, falling back to an explicit `mount -t <type>
    <source> <mountpoint>` when it is not.
    """
    lines = [
        "#!/usr/bin/env bash",
        "# NFS maintenance helper for {0} — generated by nfs_mount_check.py"
        .format(short),
        "# generated: {0}".format(datetime.now().isoformat(timespec="seconds")),
        "#",
        "# Usage: {0} {{umount|mount}}".format("nfs_maint_{0}.sh".format(short)),
        "#   umount  unmount the NFS filesystems (BEFORE NFS server maintenance)",
        "#   mount   mount the NFS filesystems   (AFTER NFS server maintenance)",
        "set -u",
        "",
        "# Elevate with sudo when not already root.",
        "SUDO=\"\"",
        "if [ \"$(id -u)\" -ne 0 ]; then",
        "  SUDO=\"sudo\"",
        "fi",
        "",
        "action=\"${1:-}\"",
        "case \"$action\" in",
        "  umount)",
    ]
    for gm in mounts:
        lines.append("    $SUDO umount {0}{1}   # {2}".format(
            umount_flags, shlex.quote(gm.mountpoint), gm.source))
    lines += [
        "    ;;",
        "  mount)",
    ]
    for gm in mounts:
        mp_q = shlex.quote(gm.mountpoint)
        if gm.in_fstab is False:
            # Known not in fstab: cannot use `mount <mp>`; reconstruct it.
            fstype = gm.fstype or "nfs"
            lines.append(
                "    # WARNING: {0} is NOT in /etc/fstab — mounting explicitly"
                .format(gm.mountpoint))
            lines.append("    $SUDO mount -t {0} {1} {2}".format(
                fstype, shlex.quote(gm.source), mp_q))
        else:
            # In fstab, or unknown (snapshot source): rely on fstab.
            note = "from /etc/fstab" if not from_snapshot else \
                "assumes /etc/fstab entry (snapshot source)"
            lines.append("    $SUDO mount {0}   # {1}  ({2})".format(
                mp_q, gm.source, note))
    lines += [
        "    ;;",
        "  *)",
        "    echo \"usage: $0 {umount|mount}\" >&2",
        "    exit 2",
        "    ;;",
        "esac",
        "",
    ]
    return "\n".join(lines)


def cmd_gen_commands(args: argparse.Namespace) -> int:
    """Write one self-contained umount/mount shell script per node, for use
    during NFS-server maintenance."""
    nodes = [Node(h) for h in resolve_servers(args)]
    gen_mounts = _gen_mounts_per_node(args, nodes)
    from_snapshot = bool(args.snapshot)

    umount_flags = ""
    if args.force:
        umount_flags += "-f "
    if args.lazy:
        umount_flags += "-l "

    out_dir = args.output_dir or "."
    try:
        os.makedirs(out_dir, exist_ok=True)
    except OSError as exc:
        raise SystemExit("error: cannot create output dir '{0}': {1}"
                         .format(out_dir, exc))

    written = []   # type: List[Tuple[str, str, int]]
    skipped = []   # type: List[Tuple[str, str]]
    for node in nodes:
        if node.error:
            skipped.append((node.short, node.error))
            continue
        mounts = gen_mounts.get(node.short, [])
        if not mounts:
            skipped.append((node.short, "no NFS mounts"))
            continue
        content = _build_maint_script(node.short, mounts, umount_flags,
                                      from_snapshot)
        path = os.path.join(out_dir, "nfs_maint_{0}.sh".format(node.short))
        with open(path, "w") as fh:
            fh.write(content)
        os.chmod(path, 0o755)
        written.append((node.short, path, len(mounts)))

    print("generated {0} maintenance script(s) in: {1}"
          .format(len(written), os.path.abspath(out_dir)))
    for short, path, count in written:
        print("  {0}  ({1} mount(s))   run: {2} umount | {2} mount"
              .format(path, count, os.path.basename(path)))
    if skipped:
        print()
        print("skipped:")
        for short, why in skipped:
            print("  {0}: {1}".format(short, why))

    errs = [n for n in nodes if n.error]
    return 2 if errs else 0


def _print_errors(nodes: List[Node]) -> None:
    errs = [(n.short, n.error) for n in nodes if n.error]
    if not errs:
        return
    print()
    print("node inspection errors:")
    for short, err in errs:
        print("  {0}: {1}".format(short, err))


def _print_fstab_warnings(nodes: List[Node],
                          keys: Optional[List[MountKey]] = None) -> None:
    """List mounts that are mounted but have no /etc/fstab entry — these will
    NOT remount automatically after a reboot. Informational only."""
    warns = []
    for node in nodes:
        if node.error:
            continue
        for key in sorted(node.mounts):
            if keys is not None and key not in keys:
                continue
            if not node.in_fstab(key):
                warns.append((node.short, key[0], key[1]))
    if not warns:
        return
    print()
    print("WARNING: mounted but NOT in /etc/fstab "
          "(will NOT remount automatically after a reboot):")
    for short, mountpoint, source in warns:
        print("  {0}: {1}  <- {2}".format(short, mountpoint, source))


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def add_common_args(p: argparse.ArgumentParser) -> None:
    sel = p.add_mutually_exclusive_group(required=False)
    sel.add_argument("-g", "--group", metavar="FILE",
                     help="file with one server per line (dcli-style; "
                          "blank lines and #comments ignored). "
                          "Defaults to ~/dbs_group if neither -g nor -c "
                          "is given.")
    sel.add_argument("-c", "--cells", metavar="LIST",
                     help="comma-separated list of servers (dcli-style)")
    p.add_argument("-l", "--user", default="oracle",
                   help="SSH user to connect as (default: oracle)")
    p.add_argument("-e", "--exclude", action="append", metavar="REGEX",
                   help="ignore mounts whose mountpoint OR source matches "
                        "this regex; may be given multiple times")
    p.add_argument("-i", "--ssh-key", metavar="KEYFILE",
                   help="SSH private key file to authenticate with "
                        "(passed to ssh -i)")
    p.add_argument("--timeout", type=int, default=15, metavar="SECS",
                   help="SSH connect timeout in seconds (default: 15)")
    p.add_argument("--parallel", type=int, default=16, metavar="N",
                   help="max parallel SSH connections (default: 16)")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="nfs_mount_check.py",
        description="Validate NFS mounts across database servers before and "
                    "after a patch.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = p.add_subparsers(dest="command")
    sub.required = True

    pb = sub.add_parser("baseline",
                        help="capture expected NFS mounts to a text snapshot "
                             "(run BEFORE the patch)")
    add_common_args(pb)
    pb.add_argument("-o", "--output", metavar="FILE",
                    help="snapshot file to write "
                         "(default: nfs_baseline_<timestamp>.txt)")
    pb.add_argument("--write-test", action="store_true",
                    help="also run the oracle write-test during baseline "
                         "(off by default)")
    pb.set_defaults(func=cmd_baseline)

    pv = sub.add_parser("verify",
                        help="re-check nodes against a snapshot + write-test "
                             "(run AFTER the reboot)")
    add_common_args(pv)
    pv.add_argument("-s", "--snapshot", required=True, metavar="FILE",
                    help="baseline snapshot file to compare against")
    pv.add_argument("--no-write-test", dest="write_test", action="store_false",
                    help="skip the oracle write-test (on by default)")
    pv.add_argument("--all", dest="show_all", action="store_true",
                    help="also show currently-mounted filesystems that are "
                         "not in the snapshot (shown as EXTRA); by default "
                         "only snapshot filesystems are listed")
    pv.set_defaults(func=cmd_verify, write_test=True, show_all=False)

    pl = sub.add_parser("live",
                        help="snapshot-free cross-node compare of current "
                             "mounts")
    add_common_args(pl)
    pl.add_argument("--write-test", action="store_true",
                    help="also run the oracle write-test (off by default)")
    pl.set_defaults(func=cmd_live)

    pg = sub.add_parser("gen-commands",
                        help="write one umount/mount .sh script per node for "
                             "NFS-server maintenance")
    add_common_args(pg)
    pg.add_argument("-s", "--snapshot", metavar="FILE",
                    help="build scripts from a baseline snapshot instead of "
                         "a live SSH scan")
    pg.add_argument("-d", "--output-dir", metavar="DIR",
                    help="directory to write the per-node scripts into "
                         "(default: current directory)")
    pg.add_argument("--force", action="store_true",
                    help="add -f (force) to the umount commands")
    pg.add_argument("--lazy", action="store_true",
                    help="add -l (lazy) to the umount commands")
    pg.set_defaults(func=cmd_gen_commands)

    return p


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if getattr(args, "ssh_key", None):
        args.ssh_key = os.path.expanduser(args.ssh_key)
        if not os.path.exists(args.ssh_key):
            print("error: SSH key file not found: {0}".format(args.ssh_key),
                  file=sys.stderr)
            return 1
    try:
        return args.func(args)
    except KeyboardInterrupt:
        print("\ninterrupted", file=sys.stderr)
        return 130
    except (OSError, IOError) as exc:
        print("error: {0}".format(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
