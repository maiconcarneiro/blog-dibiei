#!/usr/bin/env python3
"""
check_lms_priority.py — OS scheduling priority of the LMS processes of every
database registered in Oracle Clusterware, across all cluster nodes.

Why threads: since 18c the main `ora_lmsN_<SID>` process is always reported
as TS (time-sharing) at OS level (its main thread is renamed `ora_scmn_*`).
The scheduling class that matters is the one of the child THREAD named
`ora_lmsN_*`, so this tool inspects every thread (`ps -eL`) of each LMS
process and classifies the `ora_lmsN_*` thread:

  RR / FF       real-time class (SCHED_RR / SCHED_FIFO)          -> elevated (green)
  TS-20 (nice)  time-sharing with a negative nice (e.g. 23ai     -> elevated (green)
                runs LMS as TS at nice -20)
  TS            time-sharing, nice 0 (default)                   -> NOT elevated (yellow)

For pre-18c releases the main process is the LMS itself, so the same rule
applies (its own thread is named ora_lmsN_*).

Output: one line per database, one column per cluster node. Each cell shows
the LMS processes of that instance on that node, e.g. `2xRR` (green),
`2xTS` (yellow), `1xRR 1xTS` (mixed). `-` means no instance of that database
on that node.

Connection model (same as the other crs-tool-kit scripts): run from one
host; it SSHes to the cluster nodes as oracle (passwordless keys, BatchMode).
Database -> running instance -> node mapping comes from `srvctl` of the Grid
home on a coordinator node; the OS data comes from one `ps` per node.

Examples:
    ./check_lms_priority.py                          # nodes from ~/dbs_group
    ./check_lms_priority.py -c c03db01,c03db02,c03db03,c03db04
    ./check_lms_priority.py --db-filter 'earth|mars' # databases only
    ./check_lms_priority.py --asm                    # also the ASM instances
    ./check_lms_priority.py -v                       # per-LMS detail (cls/pri/nice/rtprio)

Exit code: 0 all LMS elevated, 2 at least one non-elevated LMS found,
1 usage/connection error.

Companion SQL (instance view of "Number of realtime LMS's", same figure AWR
reports): lms_realtime_check.sql.
"""

# Targets Python 3.6+ (no dataclasses, no subprocess.run(capture_output=)).
# Oracle DB/grid hosts frequently ship an old vendor/system Python.

import argparse
import os
import re
import shlex
import subprocess
import sys
from collections import namedtuple
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, List, Optional, Tuple

DEFAULT_GROUP_FILE = os.path.expanduser("~/dbs_group")

# ssh emits a post-quantum KEX warning on stderr on some builds; drop it.
_SSH_NOISE = re.compile(
    r"post-quantum|store now, decrypt later|openssh\.com/pq|"
    r"may need to be upgraded|This session may be vulnerable", re.I)

# Remote command: every thread of every process, then the LMS ones (the
# filter is applied again in Python, so ps/grep/ssh self-matches are harmless).
REMOTE_PS = ("ps -eLo pid=,lwp=,cls=,pri=,ni=,rtprio=,comm=,args= "
             "2>/dev/null | grep -E '(ora|asm)_lms[0-9]+_'")

# One OS thread of an LMS process.
Thread = namedtuple("Thread", ["pid", "lwp", "cls", "pri", "ni", "rtprio",
                               "comm", "args"])

ST_RT, ST_NICE, ST_TS = "RT", "NICE", "TS"   # classification of one LMS


# --------------------------------------------------------------------------
# colors / helpers
# --------------------------------------------------------------------------

class Palette:
    def __init__(self, enabled: bool) -> None:
        self.green = "\033[1;32m" if enabled else ""
        self.yellow = "\033[1;33m" if enabled else ""
        self.red = "\033[1;31m" if enabled else ""
        self.dim = "\033[2m" if enabled else ""
        self.bold = "\033[1m" if enabled else ""
        self.nc = "\033[0m" if enabled else ""


def short(node: str) -> str:
    return node.split(".")[0]


def ssh_run(host: str, user: str, remote_cmd: str, ssh_key: Optional[str],
            timeout: int) -> Tuple[int, str, str]:
    cmd = ["ssh", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=no",
           "-o", "ConnectTimeout={0}".format(timeout)]
    if ssh_key:
        cmd += ["-i", ssh_key]
    cmd += ["{0}@{1}".format(user, host), remote_cmd]
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, universal_newlines=True)
    except FileNotFoundError:
        return 127, "", "`ssh` was not found on PATH."
    err = "\n".join(l for l in proc.stderr.splitlines()
                    if l.strip() and not _SSH_NOISE.search(l))
    return proc.returncode, proc.stdout, err


# --------------------------------------------------------------------------
# Server list
# --------------------------------------------------------------------------

def _read_group_file(path: str) -> List[str]:
    servers = []
    with open(path) as fh:
        for raw in fh:
            line = raw.strip()
            if line and not line.startswith("#"):
                servers.append(line.split()[0])
    return servers


def resolve_servers(args: argparse.Namespace) -> List[str]:
    if args.cells:
        servers = [s.strip() for s in args.cells.split(",") if s.strip()]
    elif args.group:
        if not os.path.isfile(args.group):
            raise SystemExit("error: group file '{0}' does not exist"
                             .format(args.group))
        servers = _read_group_file(args.group)
    elif os.path.isfile(DEFAULT_GROUP_FILE):
        servers = _read_group_file(DEFAULT_GROUP_FILE)
    else:
        servers = []
    if not servers:
        raise SystemExit("error: no servers; use -c node1,node2 or -g FILE "
                         "(default {0})".format(DEFAULT_GROUP_FILE))
    return servers


def reachable_nodes(hosts: List[str], user: str, ssh_key: Optional[str],
                    timeout: int, parallel: int) -> List[str]:
    def _probe(h):
        rc, _, _ = ssh_run(h, user, "true", ssh_key, timeout)
        return h, rc == 0
    with ThreadPoolExecutor(max_workers=max(1, parallel)) as pool:
        return [h for h, ok in pool.map(_probe, hosts) if ok]


# --------------------------------------------------------------------------
# srvctl inventory
# --------------------------------------------------------------------------

def discover_grid_home(coord: str, user: str, ssh_key: Optional[str],
                       timeout: int) -> str:
    rc, out, _ = ssh_run(coord, user, "cat /etc/oracle/olr.loc 2>/dev/null",
                         ssh_key, timeout)
    if rc == 0:
        m = re.search(r"^crs_home=(.+)$", out, re.M)
        if m:
            return m.group(1).strip()
    raise SystemExit("error: could not determine Grid home from "
                     "/etc/oracle/olr.loc on {0} (use --grid-home)"
                     .format(coord))


def load_inventory(coord: str, grid_home: str, user: str,
                   ssh_key: Optional[str], timeout: int, with_asm: bool
                   ) -> Dict[str, Dict[str, str]]:
    """Return {database_unique_name: {node_short: instance_name}} for every
    database registered in the cluster (running instances only)."""
    srv = shlex.quote(os.path.join(grid_home, "bin", "srvctl"))
    rc, out, err = ssh_run(coord, user, "{0} config database".format(srv),
                           ssh_key, timeout)
    if rc != 0:
        raise SystemExit("error: `srvctl config database` failed on {0}:\n{1}"
                         .format(coord, err or out))
    dbs = [l.strip() for l in out.splitlines() if l.strip()]

    # One SSH round trip for all `srvctl status database` calls.
    cmd = "; ".join(
        "echo '==DB== {0}'; {1} status database -d {0}".format(
            shlex.quote(d), srv) for d in dbs)
    if with_asm:
        cmd += "; echo '==DB== +ASM'; {0} status asm".format(srv)
    rc, out, err = ssh_run(coord, user, cmd, ssh_key, timeout * 4)

    inv = {}  # type: Dict[str, Dict[str, str]]
    current = None
    for line in out.splitlines():
        m = re.match(r"^==DB== (\S+)", line)
        if m:
            current = m.group(1)
            inv.setdefault(current, {})
            continue
        if current is None:
            continue
        m = re.match(r"^Instance (\S+) is running on node (\S+)", line)
        if m:
            inv[current][short(m.group(2))] = m.group(1)
            continue
        # srvctl status asm: "ASM is running on node1,node2" (instance
        # names are +ASM<n>; derive from the node position is unreliable, so
        # ASM rows are matched by process name instead).
        m = re.match(r"^ASM is running on (\S+)", line)
        if current == "+ASM" and m:
            for n in m.group(1).split(","):
                inv[current][short(n)] = "+ASM*"
    return inv


# --------------------------------------------------------------------------
# OS side
# --------------------------------------------------------------------------

_MAIN_ARGS = re.compile(r"^(?:ora|asm)_lms(\d+)_(\S+)$")
_LMS_COMM = re.compile(r"^(?:ora|asm)_lms\d+_")


def parse_ps(output: str) -> Dict[str, List[Thread]]:
    """Group the threads of LMS processes by instance name. Only processes
    whose command line is exactly ora_lmsN_<SID> / asm_lmsN_<SID> count."""
    by_inst = {}  # type: Dict[str, List[Thread]]
    for line in output.splitlines():
        f = line.split(None, 7)
        if len(f) < 8:
            continue
        pid, lwp, cls, pri, ni, rtprio, comm, args = f
        m = _MAIN_ARGS.match(args.strip())
        if not m:
            continue
        inst = m.group(2)
        by_inst.setdefault(inst, []).append(
            Thread(pid, lwp, cls, pri, ni, rtprio, comm, args.strip()))
    return by_inst


Lms = namedtuple("Lms", ["num", "state", "label", "detail"])


def classify(threads: List[Thread]) -> List[Lms]:
    """One Lms per LMS process (pid). The scheduling that counts is the one
    of the thread whose name is ora_lmsN_* (18c+: a child thread; older: the
    main thread). Fall back to the main thread if none carries that name."""
    out = []
    pids = []
    for t in threads:
        if t.pid not in pids:
            pids.append(t.pid)
    for pid in pids:
        mine = [t for t in threads if t.pid == pid]
        lms_thr = [t for t in mine if _LMS_COMM.match(t.comm)]
        t = lms_thr[0] if lms_thr else next(
            (x for x in mine if x.lwp == x.pid), mine[0])
        num = int(_MAIN_ARGS.match(t.args).group(1))
        cls = t.cls.upper()
        try:
            nice = int(t.ni)
        except ValueError:
            nice = 0
        if cls in ("RR", "FF"):
            state, label = ST_RT, cls
        elif cls == "TS" and nice < 0:
            state, label = ST_NICE, "TS{0}".format(nice)
        else:
            state, label = ST_TS, cls
        detail = "lms{0}:{1} cls={2} pri={3} ni={4} rtprio={5} [{6}]".format(
            num, pid, t.cls, t.pri, t.ni, t.rtprio, t.comm)
        out.append(Lms(num, state, label, detail))
    return sorted(out, key=lambda l: l.num)


def collect_node(node: str, user: str, ssh_key: Optional[str], timeout: int
                 ) -> Tuple[str, Optional[Dict[str, List[Lms]]], str]:
    rc, out, err = ssh_run(node, user, REMOTE_PS, ssh_key, timeout)
    if rc == 255 or (rc not in (0, 1)):
        return node, None, err or "ssh failed (rc={0})".format(rc)
    by_inst = parse_ps(out)
    return node, {i: classify(t) for i, t in by_inst.items()}, ""


# --------------------------------------------------------------------------
# rendering
# --------------------------------------------------------------------------

def cell_text(lms: List[Lms]) -> List[Tuple[str, str]]:
    """Compress to [(text, state)] like 2xRR or 1xRR 1xTS."""
    groups = []  # type: List[List]
    for l in lms:
        if groups and groups[-1][0] == l.label:
            groups[-1][1] += 1
        else:
            groups.append([l.label, 1, l.state])
    return [("{0}x{1}".format(n, label), state) for label, n, state in groups]


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    pal = Palette(not args.no_color and sys.stdout.isatty())
    if args.ssh_key:
        args.ssh_key = os.path.expanduser(args.ssh_key)
        if not os.path.exists(args.ssh_key):
            print("error: SSH key not found: {0}".format(args.ssh_key),
                  file=sys.stderr)
            return 1

    hosts = resolve_servers(args)
    reach = reachable_nodes(hosts, args.user, args.ssh_key, args.ssh_timeout,
                            args.parallel)
    unreachable = [h for h in hosts if h not in reach]
    if not reach:
        print("error: none of the servers were reachable over SSH as {0}: {1}"
              .format(args.user, ", ".join(hosts)), file=sys.stderr)
        return 1

    coord = reach[0]
    grid_home = args.grid_home or discover_grid_home(
        coord, args.user, args.ssh_key, args.ssh_timeout)
    inv = load_inventory(coord, grid_home, args.user, args.ssh_key,
                         args.ssh_timeout, args.asm)

    dbf = re.compile(args.db_filter) if args.db_filter else None
    db_names = sorted(d for d in inv if not dbf or dbf.search(d))

    # one ps per node, in parallel
    with ThreadPoolExecutor(max_workers=max(1, args.parallel)) as pool:
        res = list(pool.map(lambda n: collect_node(
            n, args.user, args.ssh_key, args.ssh_timeout), reach))
    per_node = {short(n): (data, err) for n, data, err in res}
    nodes = [short(h) for h in hosts]

    # ---- build the grid ----
    # cell value: list of plain/colored segments + plain length
    header = ["DATABASE"] + nodes
    rows = []         # type: List[List[Tuple[str, int]]]
    details = []      # type: List[str]
    n_bad = n_total = 0
    for db in db_names:
        row = [(db, len(db))]
        for node in nodes:
            inst = inv[db].get(node)
            if inst is None:
                row.append((pal.dim + "-" + pal.nc, 1))
                continue
            data, err = per_node.get(node, (None, "unreachable"))
            if data is None:
                row.append((pal.red + "SSH?" + pal.nc, 4))
                continue
            if db == "+ASM":
                lms = next((v for k, v in data.items()
                            if k.upper().startswith("+ASM")), [])
            else:
                lms = data.get(inst, [])
            if not lms:
                row.append((pal.dim + "no LMS" + pal.nc, 6))
                continue
            segs = cell_text(lms)
            plain = " ".join(t for t, _ in segs)
            color = {ST_RT: pal.green, ST_NICE: pal.green, ST_TS: pal.yellow}
            colored = " ".join(color[s] + t + pal.nc for t, s in segs)
            row.append((colored, len(plain)))
            for l in lms:
                n_total += 1
                if l.state == ST_TS:
                    n_bad += 1
                details.append("{0:<14} {1:<9} {2}".format(db, node, l.detail))
        rows.append(row)

    widths = [len(h) for h in header]
    for r in rows:
        for i, (_, n) in enumerate(r):
            widths[i] = max(widths[i], n)

    print()
    print(pal.bold + "  ".join(h.ljust(widths[i])
                               for i, h in enumerate(header)) + pal.nc)
    print("  ".join("-" * w for w in widths))
    for r in rows:
        print("  ".join(txt + " " * (widths[i] - n)
                        for i, (txt, n) in enumerate(r)))
    print()
    print("legend : {0}RR/FF = real-time{1}, {0}TS-20 = time-sharing, nice<0 "
          "(elevated){1}, {2}TS = not elevated{1}, - = no instance on node"
          .format(pal.green, pal.nc, pal.yellow))
    print("basis  : scheduling of the ora_lmsN_* THREAD (the main LMS "
          "process shows TS from 18c on)")
    if args.verbose and details:
        print()
        print(pal.bold + "per-LMS detail" + pal.nc)
        for d in details:
            print("  " + d)
    print("summary: {0} LMS checked, {1} elevated, {2} not elevated"
          .format(n_total, n_total - n_bad, n_bad))
    for node in nodes:
        data, err = per_node.get(node, (None, "unreachable"))
        if data is None and node in {short(h) for h in unreachable} | \
                {short(h) for h in reach}:
            print("note   : {0}: could not read processes ({1})"
                  .format(node, err or "unreachable"))
    return 2 if n_bad else 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Check OS scheduling (RR/TS) of the LMS processes of all "
                    "Clusterware databases on every cluster node.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__.split("Examples:")[1].split("Exit code")[0]
        if "Examples:" in (__doc__ or "") else None)
    sel = p.add_mutually_exclusive_group()
    sel.add_argument("-g", "--group", metavar="FILE",
                     help="Group file, one server per line "
                          "(default: ~/dbs_group).")
    sel.add_argument("-c", "--cells", metavar="LIST",
                     help="Comma-separated server list.")
    p.add_argument("-l", "--user", default="oracle",
                   help="SSH user (default: oracle).")
    p.add_argument("-i", "--ssh-key", metavar="KEYFILE",
                   help="SSH private key file.")
    p.add_argument("--db-filter", metavar="REGEX",
                   help="Only databases whose unique name matches.")
    p.add_argument("--asm", action="store_true",
                   help="Also report the ASM instances (+ASM row).")
    p.add_argument("-v", "--verbose", action="store_true",
                   help="Per-LMS detail (cls/pri/nice/rtprio).")
    p.add_argument("--grid-home", metavar="PATH",
                   help="Grid home (default: /etc/oracle/olr.loc on a node).")
    p.add_argument("-p", "--parallel", type=int, default=8, metavar="N",
                   help="Parallel SSH sessions (default: 8).")
    p.add_argument("--ssh-timeout", type=int, default=15, metavar="SECS",
                   help="SSH connect timeout (default: 15).")
    p.add_argument("--no-color", action="store_true",
                   help="Disable ANSI colors (also off when not a TTY).")
    return p


if __name__ == "__main__":
    sys.exit(main())
