#!/usr/bin/env python3
"""
rman_crs_helper.py — run the same RMAN command on every database of a cluster.

Maps every database registered in Oracle Clusterware (via the Grid `srvctl`),
picks the FIRST node where each database has a running instance, connects
there with a local RMAN connection (`connect target /`, OS authentication)
and runs the RMAN command(s) you pass on the command line, for example:

    crosscheck archivelog all;
    delete noprompt archivelog all completed before 'sysdate-1';
    report obsolete;
    delete noprompt obsolete;

Optionally it also connects to a recovery catalog (--catalog).

Main output is one row per database:

    DATABASE | NODE | INSTANCE | STATUS | RC | ELAPSED | NOTES

STATUS comes from the RMAN exit code (0 = SUCCESS, anything else = FAIL);
SKIP means RMAN was not run (no running instance, node unreachable, ...).
For a SUCCESS row, NOTES lists RMAN/ORA warning codes found in the output
(e.g. RMAN-08137 "archived log not deleted, needed for standby"), so they
are visible without being counted as failures.

The full RMAN output of each database is saved in its own log file, under
a folder created for every execution:

    <log-dir>/rman_<YYYYmmdd_HHMMSS>/
        <db_unique_name>.log     one per database (header + RMAN output)
        commands.rman            the RMAN commands that were run
        summary.txt              the result table (no colors)

Exit code: 0 = all OK (SKIP included), 2 = at least one FAIL, 1 = usage /
inventory error.

Connection model (central fan-out, like the other crs-tool-kit scripts):
  * Run from one control host; the script SSHes to the cluster nodes as the
    oracle user (passwordless keys / BatchMode).
  * Inventory comes from the Grid-home `srvctl` on a coordinator node
    (srvctl is cluster-aware, so one node sees every database).
  * RMAN runs on the first reachable node that runs an instance of the
    database, with ORACLE_HOME / ORACLE_SID of that instance. The RMAN
    script (including the catalog password) is sent over the SSH stdin
    (`rman cmdfile=/dev/stdin`), so it never appears in `ps` or in a file
    on the node, and RMAN stops at the first error (cmdfile semantics).
  * Databases are processed in parallel (--parallel = databases at the
    same time). Channels inside each RMAN session come from the database's
    CONFIGURE ... PARALLELISM, or from --channels N, which wraps the
    commands in `run { allocate channel ch1..chN ...; <commands> }`
    (not allowed with LIST: RMAN rejects LIST inside RUN).
  * NLS_DATE_FORMAT='DD-MON-YYYY HH24:MI:SS' is exported before RMAN
    starts, so dates in the logs include the time.

Safety: commands that only read (list / report / show / validate /
restore ... preview|validate) run directly. Anything else (crosscheck,
delete, backup, ...) shows the plan and asks for y/N confirmation; use
-y/--yes to skip the prompt (non-interactive runs), or --dry-run to only
print the plan.

Recovery catalog:
    --catalog 'rco@catdb'        password from $RMAN_CATALOG_PASSWORD, or
                                 prompted once (never echoed)
    --catalog 'rco/secret@catdb' password inline (visible in shell history
                                 and ps on the control host — not advised)
The password is masked as ******** in every log file.

Requirements: Python 3.6+ (stdlib only) on the control host; passwordless
SSH as the database owner to the cluster nodes; that user can run
`rman target /` locally (OS authentication, dba group).

Examples:
    # crosscheck archivelogs on every database (nodes from ~/dbs_group)
    ./rman_crs_helper.py -e 'crosscheck archivelog all'

    # two commands, explicit node list, 4 databases at a time, no prompt
    ./rman_crs_helper.py -c c03db01,c03db02,c03db03,c03db04,c03db05,c03db06 \\
        -p 4 -y -e 'crosscheck archivelog all' -e 'delete noprompt archivelog all'

    # read-only report, only some databases, with a recovery catalog
    ./rman_crs_helper.py -g dbs_group --db-filter 'earth|mars' \\
        --catalog rco@catdb -e 'report obsolete'

    # 3 databases at a time, 2 disk channels inside each one (RUN block)
    ./rman_crs_helper.py -p 3 --channels 2 -y \\
        -e 'crosscheck archivelog all' -e 'delete noprompt obsolete'

    # commands from a local RMAN script file, only standby databases
    ./rman_crs_helper.py --cmdfile purge_arch.rman --role standby -y

    # just show which node/instance would be used and the RMAN script
    ./rman_crs_helper.py -e 'delete noprompt obsolete' --dry-run
"""

# Targets Python 3.6+ (no dataclasses, no subprocess.run(capture_output=)).
# Oracle DB/grid hosts frequently ship an old vendor/system Python.

import argparse
import getpass
import os
import re
import shlex
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import List, Optional, Tuple

R_SUCCESS = "SUCCESS"
R_FAIL = "FAIL"
R_SKIP = "SKIP"

CATALOG_PW_ENV = "RMAN_CATALOG_PASSWORD"
DEFAULT_GROUP_FILE = os.path.join(os.path.expanduser("~"), "dbs_group")
MASK = "********"

# ssh emits a post-quantum KEX warning on stderr on some builds; drop it.
_SSH_NOISE = re.compile(
    r"post-quantum|store now, decrypt later|openssh\.com/pq|"
    r"may need to be upgraded|This session may be vulnerable", re.I)

# Error-stack banner lines that carry no information.
_RMAN_BANNER = {"RMAN-00571", "RMAN-00569"}
_ERR_CODE = re.compile(r"\b((?:RMAN|ORA)-\d{5})\b")

# First word of RMAN statements that never change anything.
_READ_ONLY_START = ("list", "report", "show", "validate", "print", "describe")

_COLORS = {R_SUCCESS: "\033[32m", R_FAIL: "\033[31m", R_SKIP: "\033[33m"}
_RESET = "\033[0m"


# --------------------------------------------------------------------------
# SSH
# --------------------------------------------------------------------------

def _ssh_base(host: str, user: str, ssh_key: Optional[str],
              timeout: int) -> List[str]:
    cmd = ["ssh", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=no",
           "-o", "ConnectTimeout={0}".format(timeout)]
    if ssh_key:
        cmd += ["-i", ssh_key]
    return cmd + ["{0}@{1}".format(user, host)]


def _clean_stderr(text: str) -> str:
    return "\n".join(l for l in text.splitlines()
                     if l.strip() and not _SSH_NOISE.search(l))


def ssh_run(host: str, user: str, remote_cmd: str, ssh_key: Optional[str],
            timeout: int) -> Tuple[int, str, str]:
    """Run remote_cmd on host. Returns (rc, stdout, stderr-without-noise)."""
    cmd = _ssh_base(host, user, ssh_key, timeout) + [remote_cmd]
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE,
                                stdin=subprocess.DEVNULL,
                                universal_newlines=True)
        out, err = proc.communicate()
    except FileNotFoundError:
        return 127, "", "`ssh` was not found on PATH."
    return proc.returncode, out, _clean_stderr(err)


def short(node: str) -> str:
    return node.split(".")[0]


# --------------------------------------------------------------------------
# Inventory
# --------------------------------------------------------------------------

class Database:
    def __init__(self, unique_name: str) -> None:
        self.unique_name = unique_name
        self.oracle_home = ""
        self.role = ""
        self.db_type = ""
        self.running = []          # type: List[Tuple[str, str]]  (inst, node)
        self.error = None          # type: Optional[str]
        # chosen target
        self.node = None           # type: Optional[str]
        self.instance = None       # type: Optional[str]
        self.skip_reason = ""


def _srvctl(grid_home: str) -> str:
    return shlex.quote(os.path.join(grid_home, "bin", "srvctl"))


def discover_grid_home(coord: str, user: str, ssh_key: Optional[str],
                       timeout: int) -> str:
    """Grid home from /etc/oracle/olr.loc, fallback to the ohasd.bin path."""
    cmd = ("sed -n 's/^crs_home=//p' /etc/oracle/olr.loc 2>/dev/null; "
           "echo '==PS=='; ps -eo args 2>/dev/null | grep '[o]hasd.bin' | head -1")
    rc, out, _ = ssh_run(coord, user, cmd, ssh_key, timeout)
    olr, _, ps = out.partition("==PS==")
    if olr.strip():
        return olr.strip().splitlines()[0].strip()
    m = re.search(r"(\S+)/bin/ohasd\.bin", ps)
    if m:
        return m.group(1)
    raise SystemExit("error: could not determine the Grid home on {0} "
                     "(use --grid-home)".format(coord))


def list_databases(coord: str, grid_home: str, user: str,
                   ssh_key: Optional[str], timeout: int) -> List[str]:
    rc, out, err = ssh_run(coord, user,
                           "{0} config database".format(_srvctl(grid_home)),
                           ssh_key, timeout)
    if rc != 0:
        raise SystemExit("error: `srvctl config database` failed on {0}:\n{1}"
                         .format(coord, err or out))
    return [l.strip() for l in out.splitlines() if l.strip()]


def load_database(coord: str, grid_home: str, db: Database, user: str,
                  ssh_key: Optional[str], timeout: int) -> None:
    """Fill home/role/type and running instances (one SSH round trip)."""
    srv = _srvctl(grid_home)
    cmd = ("{0} config database -d {1}; echo '==STATUS=='; "
           "{0} status database -d {1}").format(srv, shlex.quote(db.unique_name))
    rc, out, err = ssh_run(coord, user, cmd, ssh_key, timeout)
    if rc != 0 and not out.strip():
        db.error = (err or "srvctl failed (rc={0})".format(rc)).strip()
        return
    config_part, _, status_part = out.partition("==STATUS==")

    m = re.search(r"^Oracle home:\s*(\S+)", config_part, re.M)
    if m:
        db.oracle_home = m.group(1)
    m = re.search(r"^Database role:\s*(\S+)", config_part, re.M)
    db.role = m.group(1).upper() if m else "PRIMARY"
    m = re.search(r"^Type:\s*(\S+)", config_part, re.M)
    if m:
        db.db_type = m.group(1)

    # "Instance X is running on node Y" (RAC, RAC One Node and SINGLE in a
    # cluster). Order is kept: the first one is the "first node".
    for m in re.finditer(r"^Instance (\S+) is running on node ([A-Za-z0-9_-]+)",
                         status_part, re.M):
        db.running.append((m.group(1), m.group(2)))

    if not db.oracle_home:
        db.error = "could not read 'Oracle home' from srvctl config"


def choose_target(db: Database, reachable: List[str]) -> None:
    """First running instance on a reachable node."""
    if db.error:
        db.skip_reason = "inventory error: {0}".format(db.error)
        return
    if not db.running:
        db.skip_reason = "no running instance"
        return
    for inst, node in db.running:
        if short(node) in reachable:
            db.node, db.instance = short(node), inst
            return
    db.skip_reason = "running on unreachable node(s): {0}".format(
        ",".join(short(n) for _, n in db.running))


# --------------------------------------------------------------------------
# RMAN
# --------------------------------------------------------------------------

def normalize_commands(cmds: List[str]) -> str:
    """Join the user's commands, adding a trailing ';' where missing."""
    lines = []
    for c in cmds:
        c = c.strip()
        if not c:
            continue
        if not c.rstrip().endswith(";") and not c.lower().startswith("run"):
            c += ";"
        lines.append(c)
    return "\n".join(lines)


def is_read_only(rman_text: str) -> bool:
    """True when every statement is list/report/show/validate/... or a
    `restore ... preview|validate`. Anything unknown counts as a change."""
    body = re.sub(r"#.*", "", rman_text)
    stmts = [s.strip().lower() for s in body.split(";") if s.strip()]
    if not stmts:
        return True
    for s in stmts:
        first = s.split()[0]
        if first in _READ_ONLY_START:
            continue
        if first == "restore" and re.search(r"\b(preview|validate)\b", s):
            continue
        return False
    return True


def check_channels_compatible(commands: str) -> Optional[str]:
    """Error message when the commands cannot be wrapped in a RUN block by
    --channels, else None. LIST is rejected by RMAN inside RUN
    (RMAN-00558, verified on 19c); a user RUN/ALLOCATE would nest."""
    body = re.sub(r"#.*", "", commands)
    stmts = [s.strip().lower() for s in body.split(";") if s.strip()]
    for s in stmts:
        first = re.split(r"[\s{]", s, maxsplit=1)[0]
        if first == "run" or first == "allocate" or s.startswith("run{"):
            return ("--channels cannot be used with commands that already have "
                    "their own RUN block / ALLOCATE CHANNEL")
        if first == "list":
            return ("--channels cannot be used with LIST (RMAN does not allow "
                    "LIST inside a RUN block); run LIST without --channels")
    return None


def wrap_channels(commands: str, channels: int, device: str) -> str:
    """Wrap the commands in a RUN block allocating N channels (ch1..chN)."""
    lines = ["run {"]
    for i in range(1, channels + 1):
        lines.append("allocate channel ch{0} device type {1};".format(i, device))
    lines.append(commands)
    lines.append("}")
    return "\n".join(lines)


def build_rman_script(commands: str, catalog: Optional[Tuple[str, str, str]]
                      ) -> str:
    lines = ["connect target /"]
    if catalog:
        cuser, cpw, cconn = catalog
        lines.append('connect catalog {0}/"{1}"@{2}'.format(cuser, cpw, cconn))
    lines.append(commands)
    lines.append("exit")
    return "\n".join(lines) + "\n"


def parse_catalog(value: str) -> Tuple[str, Optional[str], str]:
    """'user[/pwd]@connstr' -> (user, pwd or None, connstr)."""
    if "@" not in value:
        raise SystemExit("error: --catalog must look like user@connstr "
                         "(e.g. rco@catdb or rco@//host:1521/catsvc)")
    cred, connstr = value.split("@", 1)
    user, _, pw = cred.partition("/")
    if not user or not connstr:
        raise SystemExit("error: invalid --catalog value")
    return user, (pw or None), connstr


def _notes_from_output(text: str, failed: bool) -> str:
    codes = [c for c in _ERR_CODE.findall(text) if c not in _RMAN_BANNER]
    if not codes:
        return ""
    if failed:
        # first meaningful error line
        for line in text.splitlines():
            m = _ERR_CODE.search(line)
            if m and m.group(1) not in _RMAN_BANNER:
                return line.strip()[:160]
    counts = {}
    order = []
    for c in codes:
        if c not in counts:
            order.append(c)
        counts[c] = counts.get(c, 0) + 1
    parts = ["{0} x{1}".format(c, counts[c]) if counts[c] > 1 else c
             for c in order[:4]]
    return "warnings: " + ", ".join(parts) + " (see log)"


def run_rman(db: Database, script: str, secrets: List[str], log_path: str,
             commands: str, user: str, ssh_key: Optional[str],
             ssh_timeout: int, run_timeout: int) -> Tuple[str, str, str]:
    """Run RMAN for one database, write its log. Returns (status, rc, note)."""
    oh = shlex.quote(db.oracle_home)
    remote = (
        "export ORACLE_HOME={oh}; export ORACLE_SID={sid}; "
        "export PATH=\"$ORACLE_HOME/bin:$PATH\"; "
        "export NLS_DATE_FORMAT='DD-MON-YYYY HH24:MI:SS'; "
        "{tmo}$ORACLE_HOME/bin/rman cmdfile=/dev/stdin 2>&1"
    ).format(oh=oh, sid=shlex.quote(db.instance),
             tmo="timeout {0} ".format(run_timeout) if run_timeout else "")
    cmd = _ssh_base(db.node, user, ssh_key, ssh_timeout) + [remote]

    start = datetime.now()
    rc = None
    out = err = ""
    try:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE,
                                universal_newlines=True)
        try:
            out, err = proc.communicate(
                input=script,
                timeout=(run_timeout + ssh_timeout + 30) if run_timeout else None)
            rc = proc.returncode
        except subprocess.TimeoutExpired:
            proc.kill()
            out, err = proc.communicate()
            rc = 124
    except FileNotFoundError:
        rc, err = 127, "`ssh` was not found on PATH."
    end = datetime.now()

    err = _clean_stderr(err)
    text = out + (("\n" + err) if err else "")
    for s in secrets:
        if s:
            text = text.replace(s, MASK)

    header = [
        "# database   : {0} ({1}, {2})".format(db.unique_name, db.db_type, db.role),
        "# node       : {0}".format(db.node),
        "# instance   : {0}".format(db.instance),
        "# oracle_home: {0}".format(db.oracle_home),
        "# started    : {0}".format(start.strftime("%Y-%m-%d %H:%M:%S")),
        "# commands   :",
    ] + ["#   " + l for l in commands.splitlines()] + ["#" + "-" * 70, ""]
    footer = ["", "#" + "-" * 70,
              "# finished   : {0}".format(end.strftime("%Y-%m-%d %H:%M:%S")),
              "# elapsed    : {0}".format(_fmt_elapsed((end - start).total_seconds())),
              "# exit code  : {0}".format(rc)]
    with open(log_path, "w") as fh:
        fh.write("\n".join(header) + text.rstrip("\n") + "\n" + "\n".join(footer) + "\n")

    if rc == 255 and "Recovery Manager" not in out:
        return R_SKIP, str(rc), "ssh to {0} failed: {1}".format(
            db.node, (err.splitlines() or ["?"])[-1][:120])
    if rc == 124:
        return R_FAIL, str(rc), "timeout after {0}s".format(run_timeout)
    if rc == 0:
        return R_SUCCESS, "0", _notes_from_output(text, failed=False)
    note = _notes_from_output(text, failed=True)
    if not note:
        last = [l for l in text.splitlines() if l.strip()]
        note = last[-1].strip()[:160] if last else "rman exited with rc={0}".format(rc)
    return R_FAIL, str(rc), note


def _fmt_elapsed(secs: float) -> str:
    secs = int(round(secs))
    h, rem = divmod(secs, 3600)
    m, s = divmod(rem, 60)
    return "{0:d}:{1:02d}:{2:02d}".format(h, m, s) if h else "{0:d}:{1:02d}".format(m, s)


# --------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------

def render_table(rows: List[List[str]], headers: List[str],
                 color: bool) -> str:
    widths = [len(h) for h in headers]
    for r in rows:
        for i, c in enumerate(r):
            widths[i] = max(widths[i], len(c))
    st = headers.index("STATUS")

    def fmt(cells, paint=False):
        parts = []
        for i, c in enumerate(cells):
            t = c.ljust(widths[i])
            if paint and color and i == st and c in _COLORS:
                t = _COLORS[c] + t + _RESET
            parts.append(t)
        return "  ".join(parts).rstrip()

    lines = [fmt(headers), "  ".join("-" * w for w in widths)]
    lines += [fmt(r, paint=True) for r in rows]
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Server list (-g / -c), dcli style — same behavior as the other tools
# --------------------------------------------------------------------------

def _read_group_file(path: str, is_default: bool) -> List[str]:
    if not os.path.exists(path):
        if is_default:
            raise SystemExit(
                "error: no -g/--group or -c/--cells given and the default "
                "group file '{0}' does not exist.".format(path))
        raise SystemExit("error: group file '{0}' does not exist".format(path))
    servers = []
    with open(path) as fh:
        for raw in fh:
            line = raw.strip()
            if line and not line.startswith("#"):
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
    return _read_group_file(DEFAULT_GROUP_FILE, is_default=True)


def reachable_nodes(hosts: List[str], user: str, ssh_key: Optional[str],
                    timeout: int, workers: int) -> List[str]:
    def probe(h):
        rc, _, _ = ssh_run(h, user, "echo ok", ssh_key, timeout)
        return h, rc == 0

    with ThreadPoolExecutor(max_workers=max(1, min(workers, len(hosts)))) as pool:
        ok = {h for h, good in pool.map(probe, hosts) if good}
    return [h for h in hosts if h in ok]


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="rman_crs_helper.py",
        description="Run the same RMAN command(s) on every database registered "
                    "in Oracle Clusterware, on the first node running each one.",
        epilog="Examples:" + __doc__.split("Examples:", 1)[1],
        formatter_class=argparse.RawDescriptionHelpFormatter)
    cm = p.add_argument_group("RMAN command (one of -e or --cmdfile is required)")
    cm.add_argument("-e", "--command", action="append", default=[], metavar="RMAN",
                    help="RMAN command to run, e.g. 'crosscheck archivelog all'. "
                         "Repeat -e for more commands (they run in order). "
                         "A missing ';' is added.")
    cm.add_argument("--cmdfile", metavar="FILE",
                    help="local file with RMAN commands (sent to each node; "
                         "do not put 'connect' lines in it)")
    cm.add_argument("--catalog", metavar="USER[/PWD]@CONNSTR",
                    help="also connect to this recovery catalog. Without /PWD "
                         "the password comes from $" + CATALOG_PW_ENV +
                         " or is prompted once (default: nocatalog)")
    cm.add_argument("--channels", type=int, default=0, metavar="N",
                    help="wrap the commands in a RUN block that allocates N "
                         "channels per database (default: 0 = no RUN block, RMAN "
                         "uses the database's CONFIGURE ... PARALLELISM). Not "
                         "allowed with LIST or with your own RUN/ALLOCATE")
    cm.add_argument("--channel-type", default="disk", metavar="TYPE",
                    help="device type for --channels (default: disk). For SBT "
                         "the media manager defaults must be configured in the "
                         "database (no PARMS are passed)")

    sel = p.add_mutually_exclusive_group(required=False)
    sel.add_argument("-g", "--group", metavar="FILE",
                     help="file with one server per line (dcli-style). "
                          "Defaults to ~/dbs_group if neither -g nor -c given.")
    sel.add_argument("-c", "--cells", metavar="LIST",
                     help="comma-separated list of servers (dcli-style)")
    p.add_argument("-l", "--user", default="oracle",
                   help="SSH user (database owner) (default: oracle)")
    p.add_argument("-i", "--ssh-key", metavar="KEYFILE",
                   help="SSH private key file (passed to ssh -i)")
    p.add_argument("-p", "--parallel", type=int, default=4, metavar="N",
                   help="databases processed at the same time (default: 4)")
    p.add_argument("--db-filter", metavar="REGEX",
                   help="only databases whose unique name matches REGEX "
                        "(case-insensitive)")
    p.add_argument("--role", choices=["primary", "standby"],
                   help="only primary or only standby databases (from srvctl)")
    p.add_argument("--log-dir", default="rman_logs", metavar="DIR",
                   help="base folder for the logs; a rman_<timestamp> "
                        "subfolder is created per execution (default: ./rman_logs)")
    p.add_argument("--timeout", type=int, default=0, metavar="SECS",
                   help="max RMAN run time per database, 0 = no limit (default: 0)")
    p.add_argument("--grid-home", metavar="PATH",
                   help="Grid Infrastructure home (default: auto from "
                        "/etc/oracle/olr.loc)")
    p.add_argument("--ssh-timeout", type=int, default=15, metavar="SECS",
                   help="SSH connect timeout (default: 15)")
    p.add_argument("-y", "--yes", action="store_true",
                   help="do not ask for confirmation before commands that change "
                        "something (crosscheck, delete, backup, ...)")
    p.add_argument("--dry-run", action="store_true",
                   help="show the target node/instance per database and the RMAN "
                        "script, then exit without running RMAN")
    p.add_argument("--no-color", action="store_true",
                   help="no ANSI colors in the STATUS column")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)

    # ---- RMAN commands ----
    cmds = list(args.command)
    if args.cmdfile:
        try:
            with open(args.cmdfile) as fh:
                cmds.append(fh.read())
        except OSError as exc:
            print("error: cannot read --cmdfile: {0}".format(exc), file=sys.stderr)
            return 1
    commands = normalize_commands(cmds)
    if not commands:
        print("error: give at least one RMAN command with -e or --cmdfile",
              file=sys.stderr)
        return 1
    if re.search(r"^\s*connect\b", commands, re.I | re.M):
        print("error: do not include 'connect' in the commands; the script "
              "connects to target (and --catalog) itself", file=sys.stderr)
        return 1
    if args.parallel < 1:
        print("error: --parallel must be >= 1", file=sys.stderr)
        return 1
    # Decide read-only on the user's own commands (before any RUN wrapper).
    read_only = is_read_only(commands)
    if args.channels < 0:
        print("error: --channels must be >= 0", file=sys.stderr)
        return 1
    if args.channels:
        problem = check_channels_compatible(commands)
        if problem:
            print("error: " + problem, file=sys.stderr)
            return 1
        if not re.match(r"^[A-Za-z0-9_]+$", args.channel_type):
            print("error: invalid --channel-type", file=sys.stderr)
            return 1
        commands = wrap_channels(commands, args.channels, args.channel_type)
    if args.ssh_key:
        args.ssh_key = os.path.expanduser(args.ssh_key)
        if not os.path.exists(args.ssh_key):
            print("error: SSH key not found: {0}".format(args.ssh_key),
                  file=sys.stderr)
            return 1

    # ---- catalog credentials (resolved once, before any work) ----
    catalog = None
    if args.catalog:
        cuser, cpw, cconn = parse_catalog(args.catalog)
        if cpw is None:
            cpw = os.environ.get(CATALOG_PW_ENV)
        if cpw is None and not args.dry_run:
            if not sys.stdin.isatty():
                print("error: catalog password not given; set ${0} or use "
                      "--catalog user/pwd@connstr".format(CATALOG_PW_ENV),
                      file=sys.stderr)
                return 1
            cpw = getpass.getpass("Recovery catalog password for {0}@{1}: "
                                  .format(cuser, cconn))
        catalog = (cuser, cpw or "", cconn)
    secrets = [catalog[1]] if catalog else []

    # ---- inventory ----
    hosts = resolve_servers(args)
    reach = reachable_nodes(hosts, args.user, args.ssh_key, args.ssh_timeout,
                            max(args.parallel, 8))
    if not reach:
        print("error: none of the servers were reachable over SSH as {0}: {1}"
              .format(args.user, ", ".join(hosts)), file=sys.stderr)
        return 1
    reach_short = [short(h) for h in reach]
    unreachable = [h for h in hosts if h not in reach]
    coord = reach[0]
    grid_home = args.grid_home or discover_grid_home(
        coord, args.user, args.ssh_key, args.ssh_timeout)

    names = list_databases(coord, grid_home, args.user, args.ssh_key,
                           args.ssh_timeout)
    if args.db_filter:
        rx = re.compile(args.db_filter, re.I)
        names = [n for n in names if rx.search(n)]
    dbs = [Database(n) for n in names]

    with ThreadPoolExecutor(max_workers=max(args.parallel, 8)) as pool:
        list(pool.map(lambda d: load_database(coord, grid_home, d, args.user,
                                              args.ssh_key, args.ssh_timeout), dbs))
    if args.role == "primary":
        dbs = [d for d in dbs if d.error or d.role == "PRIMARY"]
    elif args.role == "standby":
        dbs = [d for d in dbs if d.error or d.role.endswith("STANDBY")]
    if not dbs:
        print("No databases found (after filters).", file=sys.stderr)
        return 0
    for d in dbs:
        choose_target(d, reach_short)

    targets = [d for d in dbs if d.node]
    script_shown = build_rman_script(
        commands, (catalog[0], MASK, catalog[2]) if catalog else None)

    # ---- plan / confirmation ----
    print("cluster  : coordinator {0}, grid home {1}".format(coord, grid_home))
    print("rman     : {0}".format(" | ".join(commands.splitlines())))
    print("catalog  : {0}".format(
        "{0}@{1}".format(catalog[0], catalog[2]) if catalog else "nocatalog"))
    if args.dry_run or not (read_only or args.yes):
        print()
        plan = [[d.unique_name, d.node or "-", d.instance or "-", d.role,
                 "run" if d.node else "skip: " + d.skip_reason] for d in dbs]
        print(render_table(plan, ["DATABASE", "NODE", "INSTANCE", "ROLE", "STATUS"],
                           color=False))
        print("\nRMAN script sent to each database:\n")
        print("    " + script_shown.rstrip("\n").replace("\n", "\n    "))
        print()
    if args.dry_run:
        print("dry-run: nothing executed.")
        return 0
    if not targets:
        print("No database has a running instance on a reachable node.",
              file=sys.stderr)
    elif not read_only and not args.yes:
        if not sys.stdin.isatty():
            print("error: the commands change something; re-run with -y/--yes "
                  "to confirm in non-interactive mode", file=sys.stderr)
            return 1
        ans = input("Run the RMAN script above on {0} database(s)? [y/N] "
                    .format(len(targets)))
        if ans.strip().lower() not in ("y", "yes"):
            print("aborted.")
            return 1

    # ---- execution folder ----
    run_dir = os.path.join(args.log_dir,
                           "rman_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
    os.makedirs(run_dir, exist_ok=True)
    with open(os.path.join(run_dir, "commands.rman"), "w") as fh:
        fh.write(script_shown)

    script = build_rman_script(commands, catalog)
    results = {}
    lock = threading.Lock()
    done = [0]

    def _work(d):
        t0 = time.time()
        log_path = os.path.join(run_dir, "{0}.log".format(d.unique_name))
        res = run_rman(d, script, secrets, log_path, commands, args.user,
                       args.ssh_key, args.ssh_timeout, args.timeout)
        el = _fmt_elapsed(time.time() - t0)
        with lock:
            done[0] += 1
            print("  [{0}/{1}] {2} on {3}: {4} ({5})".format(
                done[0], len(targets), d.unique_name, d.node, res[0], el),
                file=sys.stderr)
        return d.unique_name, res + (el,)

    if targets:
        print("running on {0} database(s), {1} in parallel ...".format(
            len(targets), args.parallel), file=sys.stderr)
        with ThreadPoolExecutor(max_workers=args.parallel) as pool:
            futs = [pool.submit(_work, d) for d in targets]
            for f in as_completed(futs):
                name, res = f.result()
                results[name] = res

    # ---- report ----
    rows = []
    n = {R_SUCCESS: 0, R_FAIL: 0, R_SKIP: 0}
    for d in sorted(dbs, key=lambda x: x.unique_name.lower()):
        if d.unique_name in results:
            status, rc, note, el = results[d.unique_name]
        else:
            status, rc, note, el = R_SKIP, "-", d.skip_reason, "-"
        n[status] += 1
        rows.append([d.unique_name, d.node or "-", d.instance or "-",
                     status, rc, el, note])

    headers = ["DATABASE", "NODE", "INSTANCE", "STATUS", "RC", "ELAPSED", "NOTES"]
    color = (not args.no_color and sys.stdout.isatty()
             and os.environ.get("NO_COLOR") is None)
    summary = "summary  : {0} SUCCESS, {1} FAIL, {2} SKIP".format(
        n[R_SUCCESS], n[R_FAIL], n[R_SKIP])
    extra = []
    if unreachable:
        extra.append("note     : unreachable nodes skipped: {0}".format(
            ", ".join(unreachable)))
    extra.append("logs     : {0}".format(os.path.abspath(run_dir)))

    print()
    print(render_table(rows, headers, color))
    print()
    print(summary)
    for e in extra:
        print(e)
    with open(os.path.join(run_dir, "summary.txt"), "w") as fh:
        fh.write("rman     : {0}\n".format(" | ".join(commands.splitlines())))
        fh.write(render_table(rows, headers, False) + "\n\n" + summary + "\n")
        fh.write("\n".join(extra) + "\n")
    return 2 if n[R_FAIL] else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\ninterrupted", file=sys.stderr)
        sys.exit(130)
