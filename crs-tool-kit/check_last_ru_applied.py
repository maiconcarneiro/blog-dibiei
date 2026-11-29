#!/usr/bin/env python3
"""
check_last_ru_applied.py

Maps every Oracle database visible from this host, finds which node each
one's instance is actually running on right now, and queries the data
dictionary on that node for the status of the last Release Update (RU)
applied via `datapatch`.

Two topologies are handled automatically:

  * Oracle Clusterware (RAC): `srvctl config database` lists every
    database registered cluster-wide (from the OCR), and instances for
    the same database can be running on different nodes than the one
    this script is invoked from. For those, the SQL check is run on the
    node where the instance actually lives.

  * Oracle Restart (HAS only, single node): `srvctl config database`
    only ever lists databases local to this host, and everything is
    checked locally -- no remote node is ever involved.

Why the check can't just be run "from anywhere": DBA_REGISTRY_SQLPATCH is
read with a local SYSDBA connection authenticated by the OS (the
connecting OS user must be a member of the database's local dba/sysdba
group on that node -- there is no password involved), against an
instance that is actually OPEN. A database's instance only exists on the
node(s) where it's running, so for a RAC instance currently up on a
different node, this script reaches that node over SSH (expected to
already have passwordless OS-authenticated access set up for the Oracle
software owner) and runs the same local-sysdba check there.

Requirements on every node this script may touch:
  - `srvctl` on PATH for the OS user running this script. In a
    role-separated install (Grid Infrastructure owned by a `grid` user,
    databases owned by `oracle`), `oracle`'s PATH commonly already has
    this via the database Oracle home, which ships its own `srvctl`.
  - `crsctl`, used only to tell Clusterware apart from Oracle Restart,
    which exists only in the Grid home and is often simply not on the
    database owner's PATH at all. This script does not depend on PATH
    for it: it locates the Grid home itself (see locate_grid_home())
    the same way Oracle's own support scripts do, so `crsctl` is found
    regardless of which OS user runs this script or what their PATH
    contains.
  - For Clusterware only: passwordless SSH from the node this script
    runs on to every other cluster node, logged in as the OS user that
    owns the databases (default: oracle), with that user able to run
    `sqlplus / as sysdba` locally with no password prompt.

Usage (every long option below also has a short alias -- -h/--help lists
them all):
    ./check_last_ru_applied.py
    ./check_last_ru_applied.py --databases mars_c3 earth_c3   # or: -d mars_c3 earth_c3
    ./check_last_ru_applied.py --ssh-user oracle --timeout 45 # or: -u oracle -t 45
    ./check_last_ru_applied.py --format csv                  # or: -f csv
    ./check_last_ru_applied.py --name-filter qa dev           # or: -n qa dev  (name contains "qa"/"dev")
    ./check_last_ru_applied.py --primary-only                 # or: -p          (skip standby databases)
    ./check_last_ru_applied.py --warn-older-than               # or: -w          (note if last RU > 24h old)
    ./check_last_ru_applied.py --warn-older-than 72             # or: -w 72       (custom threshold)
    ./check_last_ru_applied.py --no-color                     # or: -c          (plain STATUS column)
    ./check_last_ru_applied.py -p -n qa -w 48 -f csv            # short flags combine like any CLI tool

Caveat: this reads DBA_REGISTRY_SQLPATCH in whatever container the
SYSDBA connection lands in by default, which is
CDB$ROOT for a multitenant database. A multitenant database's PDBs can
each be behind or ahead of the root (datapatch applies per-PDB too), so
for multitenant estates treat this as the CDB$ROOT status and check
PDBs individually (e.g. `datapatch -verbose` lists per-PDB status) if
that distinction matters for your patching process.
"""

import argparse
import os
import re
import shlex
import shutil
import socket
import subprocess
import sys
from collections import namedtuple
from datetime import datetime

DEFAULT_SSH_USER = "oracle"
DEFAULT_SSH_OPTS = [
    "-o", "BatchMode=yes",
    "-o", "ConnectTimeout=8",
    "-o", "StrictHostKeyChecking=accept-new",
]

OLR_LOC_FILE = "/etc/oracle/olr.loc"

InstanceStatus = namedtuple("InstanceStatus", "instance node state")
Row = namedtuple("Row", "database instance node description apply_date status note")

_INST_NODE_RE = re.compile(r"^Instance (\S+) is (running|not running) on node (\S+)", re.MULTILINE)
_DB_RUNNING_RE = re.compile(r"^Database is (running|not running)\.?", re.MULTILINE)
_CRS_HOME_RE = re.compile(r"^crs_home\s*=\s*(.+?)\s*$")
_INST_NAME_RE = re.compile(r"^Instance name:\s*(\S+)", re.MULTILINE)
_HOME_RE = re.compile(r"^Oracle home:\s*(\S+)", re.MULTILINE)
_ROLE_RE = re.compile(r"^Database role:\s*(\S+)", re.MULTILINE)

# ANSI colors for --format table (never used for --format csv, which stays
# plain so it's safe for downstream parsing). Only applied when stdout is a
# real terminal and --no-color wasn't passed; see _use_color().
_COLOR_RESET = "\033[0m"
STATUS_COLORS = {
    "SUCCESS": "\033[32m",       # green
    "WITH ERRORS": "\033[31m",   # red
    "ERROR": "\033[31m",         # red
    "DOWN": "\033[33m",          # yellow
    "NONE": "\033[36m",          # cyan
}

# Single-line, pipe-delimited so it's trivial to parse back out of
# sqlplus's output regardless of terminal width.
#
# DBA_REGISTRY_SQLPATCH.PATCH_TYPE is what actually distinguishes a
# Release-Update-family install from a one-off ("INTERIM") patch --
# there is no separate "bundle" view/table; PATCH_TYPE lives directly on
# this view. Values seen in the wild: 'INTERIM' (one-off patch), 'RU'
# (Release Update), 'RUI' (Release Update Increment, a within-quarter
# refresh of an RU), 'RUR' (Release Update Revision, a within-quarter
# revision), and 'CU' (Cumulative Update -- the term Oracle has been
# moving to for the RU-equivalent on newer releases, e.g. 23ai+). This
# matches on all of the RU-family types so "last RU applied" reflects
# the most recent one regardless of which generation of that naming the
# target version uses, and restricts to ACTION='APPLY' so a later
# ROLLBACK of the same patch doesn't get reported as if it were applied.
RU_SQL = """\
set heading off feedback off verify off echo off pagesize 0 linesize 500 trimspool on
whenever sqlerror exit failure
SELECT description || '|' || TO_CHAR(action_time, 'YYYY-MM-DD HH24:MI:SS') || '|' || status
FROM (
    SELECT description, action_time, status,
           ROW_NUMBER() OVER (ORDER BY action_time DESC) AS rn
    FROM dba_registry_sqlpatch
    WHERE patch_type IN ('RU', 'RUI', 'RUR', 'CU')
      AND action = 'APPLY'
)
WHERE rn = 1;
exit;
"""


class CheckError(RuntimeError):
    pass


def _run(cmd, input_text=None, timeout=30, env=None):
    """Runs cmd, returns (returncode, combined stdout+stderr as text).
    Never raises for a missing binary or a timeout -- both come back as
    a non-zero rc with an explanatory message, so callers can treat every
    outcome uniformly."""
    try:
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE if input_text is not None else None,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            env=env,
        )
    except OSError as exc:
        return 127, str(exc)
    try:
        data = input_text.encode("utf-8") if input_text is not None else None
        out, _ = proc.communicate(input=data, timeout=timeout)
        return proc.returncode, out.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.communicate()
        return 124, "TIMEOUT after {}s running: {}".format(timeout, " ".join(cmd))


def locate_grid_home():
    """Finds the Grid/CRS home regardless of which OS user runs this
    script or what that user's PATH contains.

    Oracle writes the Grid home's path into /etc/oracle/olr.loc (the
    Oracle Local Registry location file) at install time, on every node
    that has Oracle Restart or Oracle Clusterware installed; that file
    is world-readable, so this works the same whether this script runs
    as `grid`, `oracle`, or anyone else. This matters because Grid
    Infrastructure is very commonly installed under its own `grid` OS
    user, separate from the `oracle` user that owns the databases --
    `crsctl` then simply isn't on `oracle`'s PATH at all, even in setups
    where `srvctl` still is (the database Oracle home ships its own
    `srvctl`, sourced onto PATH via oraenv, but has no equivalent for
    `crsctl`, which exists only in the Grid home).

    Falls back to the GRID_HOME / ORA_CRS_HOME environment variables,
    then to wherever `crsctl` happens to already be on PATH, in that
    order. Returns None if none of these find anything.
    """
    try:
        with open(OLR_LOC_FILE) as f:
            for line in f:
                m = _CRS_HOME_RE.match(line.strip())
                if m and m.group(1):
                    return m.group(1)
    except OSError:
        pass

    for var in ("GRID_HOME", "ORA_CRS_HOME"):
        home = os.environ.get(var)
        if home:
            return home

    found = shutil.which("crsctl")
    if found:
        # <grid_home>/bin/crsctl -> <grid_home>
        return os.path.dirname(os.path.dirname(os.path.realpath(found)))

    return None


def crsctl_path():
    """Absolute path to crsctl if the Grid home can be located and the
    binary actually exists there; otherwise just 'crsctl' (so it still
    works if it happens to already be on PATH, and fails with a clear
    rc=127 either way if it truly isn't available anywhere)."""
    home = locate_grid_home()
    if home:
        candidate = os.path.join(home, "bin", "crsctl")
        if os.path.exists(candidate):
            return candidate
    return "crsctl"


def detect_cluster_mode():
    """Returns 'RAC' for full Oracle Clusterware, 'RESTART' for Oracle
    Restart (HAS only). Falls back to 'RESTART' (the safer, local-only
    assumption) with a warning if crsctl can't be found or understood."""
    crsctl = crsctl_path()
    crs_rc, crs_out = _run([crsctl, "check", "crs"])
    if crs_rc == 0 and "Cluster Ready Services is online" in crs_out:
        return "RAC"
    has_rc, has_out = _run([crsctl, "check", "has"])
    if has_rc == 0 and "High Availability Services is online" in has_out:
        return "RESTART"
    print(
        "WARNING: could not determine via crsctl ('{}') whether this host runs "
        "Oracle Clusterware or Oracle Restart; assuming Oracle Restart "
        "(local databases only). Checked {}, $GRID_HOME, $ORA_CRS_HOME, and PATH "
        "-- none led to a usable crsctl. crsctl check crs: rc={} has: rc={}".format(
            crsctl, OLR_LOC_FILE, crs_rc, has_rc
        ),
        file=sys.stderr,
    )
    return "RESTART"


def current_node_name():
    rc, out = _run(["hostname", "-s"])
    if rc == 0 and out.strip():
        return out.strip().splitlines()[0].strip()
    return socket.gethostname().split(".")[0]


def _same_node(a, b):
    if not a or not b:
        return False
    return a.split(".")[0].strip().lower() == b.split(".")[0].strip().lower()


def list_databases():
    """`srvctl config database` lists every db unique name this srvctl
    knows about: cluster-wide for Clusterware (read from the OCR), local
    only for Oracle Restart (read from the OLR) -- same command, correct
    scope either way."""
    rc, out = _run(["srvctl", "config", "database"])
    if rc != 0:
        raise CheckError("`srvctl config database` failed (rc={}): {}".format(rc, out.strip()))
    return [line.strip() for line in out.splitlines() if line.strip()]


def get_oracle_home(db):
    rc, out = _run(["srvctl", "config", "database", "-d", db])
    if rc != 0:
        raise CheckError("`srvctl config database -d {}` failed (rc={}): {}".format(db, rc, out.strip()))
    m = _HOME_RE.search(out)
    if not m:
        raise CheckError("could not find 'Oracle home:' for database {} in:\n{}".format(db, out))
    return m.group(1)


def get_database_role(db):
    """Returns the database's configured role: PRIMARY, PHYSICAL_STANDBY,
    LOGICAL_STANDBY, SNAPSHOT_STANDBY, etc., from `srvctl config database
    -d <db>`'s "Database role:" line. A database that isn't part of a
    Data Guard configuration still gets this line (srvctl always prints
    it); if it's altogether missing (a very old srvctl), PRIMARY is
    assumed, since that's what every non-Data-Guard database effectively
    is."""
    rc, out = _run(["srvctl", "config", "database", "-d", db])
    if rc != 0:
        raise CheckError("`srvctl config database -d {}` failed (rc={}): {}".format(db, rc, out.strip()))
    m = _ROLE_RE.search(out)
    if m:
        return m.group(1).upper()
    return "PRIMARY"


def get_single_instance_name(db):
    rc, out = _run(["srvctl", "config", "database", "-d", db])
    if rc == 0:
        m = _INST_NAME_RE.search(out)
        if m:
            return m.group(1)
    return db  # best-effort fallback: single-instance SID usually == db unique name


def get_instance_statuses(db, mode):
    """Returns a list of InstanceStatus for this database. Handles both
    the admin-managed/RAC form ("Instance X is running on node Y", one
    line per instance) and the single-instance form ("Database is
    running.", typical of Oracle Restart, with no node/instance named)."""
    rc, out = _run(["srvctl", "status", "database", "-d", db])
    if rc != 0 and not out.strip():
        raise CheckError("`srvctl status database -d {}` failed (rc={}) with no output".format(db, rc))

    matches = _INST_NODE_RE.findall(out)
    if matches:
        return [
            InstanceStatus(inst, node, "RUNNING" if word == "running" else "DOWN")
            for inst, word, node in matches
        ]

    m = _DB_RUNNING_RE.search(out)
    if m:
        running = (m.group(1) == "running")
        inst = get_single_instance_name(db)
        node = current_node_name() if mode == "RESTART" else None
        return [InstanceStatus(inst, node, "RUNNING" if running else "DOWN")]

    raise CheckError("could not parse `srvctl status database -d {}` output:\n{}".format(db, out))


def pick_instance_to_query(statuses):
    """Prefers a running instance on the local node (avoids an SSH hop
    entirely when possible); otherwise picks the first running instance
    found, wherever it is. Returns None if nothing is running."""
    running = [s for s in statuses if s.state == "RUNNING"]
    if not running:
        return None
    local = current_node_name()
    for s in running:
        if _same_node(s.node, local):
            return s
    return running[0]


def build_sqlplus_script(sql_body):
    return "connect / as sysdba\n" + sql_body


def run_sql_local(oracle_home, sid, sql_body, timeout=30):
    env = os.environ.copy()
    env["ORACLE_HOME"] = oracle_home
    env["ORACLE_SID"] = sid
    env["PATH"] = os.path.join(oracle_home, "bin") + os.pathsep + env.get("PATH", "")
    sqlplus = os.path.join(oracle_home, "bin", "sqlplus")
    return _run([sqlplus, "-s", "/nolog"], input_text=build_sqlplus_script(sql_body), timeout=timeout, env=env)


def run_sql_remote(node, ssh_user, ssh_opts, oracle_home, sid, sql_body, timeout=45):
    remote_cmd = "ORACLE_HOME={oh} ORACLE_SID={sid} {oh}/bin/sqlplus -s /nolog".format(
        oh=shlex.quote(oracle_home), sid=shlex.quote(sid)
    )
    ssh_cmd = ["ssh"] + list(ssh_opts) + ["{}@{}".format(ssh_user, node), remote_cmd]
    return _run(ssh_cmd, input_text=build_sqlplus_script(sql_body), timeout=timeout)


def parse_ru_output(raw_output):
    """Parses RU_SQL's single-line pipe-delimited output. Returns
    (description, apply_date, status) for the most recent RU bundle, or
    None if the query connected fine but found no RU ever applied via
    datapatch on this database. Raises CheckError on an evident
    SQL*Plus/ORA error in the output."""
    lines = [l for l in raw_output.splitlines() if l.strip()]
    for line in lines:
        if "|" in line and not line.startswith(("ORA-", "SP2-")):
            parts = line.split("|")
            if len(parts) == 3:
                return (parts[0].strip(), parts[1].strip(), parts[2].strip())
    for line in lines:
        if line.startswith("ORA-") or line.startswith("SP2-"):
            raise CheckError(line.strip())
    return None


def _age_warning(apply_date_str, warn_older_than_hours):
    """Returns a warning string if apply_date_str is older than
    warn_older_than_hours, else None. warn_older_than_hours=None disables
    this check entirely (the default -- it's opt-in). apply_date_str is
    compared against this script's own local clock, which assumes the
    node that ran the SQL (local or remote) has its clock/timezone in
    sync with the one running this script -- true of any sanely-run RAC
    cluster (NTP, shared timezone), but worth knowing if you see this
    warning fire unexpectedly on a multi-timezone setup."""
    if warn_older_than_hours is None:
        return None
    try:
        applied = datetime.strptime(apply_date_str, "%Y-%m-%d %H:%M:%S")
    except (ValueError, TypeError):
        return None
    age_hours = (datetime.now() - applied).total_seconds() / 3600.0
    if age_hours > warn_older_than_hours:
        return "WARNING: last RU applied {:.1f}h ago (> {:g}h threshold)".format(
            age_hours, warn_older_than_hours
        )
    return None


def _append_note(note, extra):
    if not extra:
        return note
    return "{}; {}".format(note, extra) if note else extra


def check_database(db, mode, ssh_user, ssh_opts, timeout, warn_older_than_hours=None):
    try:
        statuses = get_instance_statuses(db, mode)
    except CheckError as exc:
        return Row(db, "-", "-", "-", "-", "ERROR", str(exc))

    inst = pick_instance_to_query(statuses)
    if inst is None:
        return Row(db, "-", "-", "-", "-", "DOWN", "no instance currently running")

    try:
        oracle_home = get_oracle_home(db)
    except CheckError as exc:
        return Row(db, inst.instance, inst.node or "-", "-", "-", "ERROR", str(exc))

    node = inst.node or current_node_name()
    local = _same_node(inst.node, current_node_name()) if inst.node else True

    if local:
        rc, out = run_sql_local(oracle_home, inst.instance, RU_SQL, timeout)
    else:
        rc, out = run_sql_remote(node, ssh_user, ssh_opts, oracle_home, inst.instance, RU_SQL, timeout)

    if rc != 0:
        last_line = out.strip().splitlines()[-1] if out.strip() else "sqlplus exited with rc={}".format(rc)
        return Row(db, inst.instance, node, "-", "-", "ERROR", last_line)

    try:
        parsed = parse_ru_output(out)
    except CheckError as exc:
        return Row(db, inst.instance, node, "-", "-", "ERROR", str(exc))

    if parsed is None:
        return Row(
            db, inst.instance, node, "-", "-", "NONE",
            "no RU recorded in dba_registry_sqlpatch (base release only, or check per-PDB)",
        )

    description, apply_date, status = parsed
    note = _append_note("", _age_warning(apply_date, warn_older_than_hours))
    return Row(db, inst.instance, node, description, apply_date, status, note)


def render_table(rows, use_color=False):
    headers = ["DATABASE", "INSTANCE", "NODE", "LAST RU APPLIED", "APPLY DATE", "STATUS", "NOTE"]
    status_idx = headers.index("STATUS")
    data = [list(r) for r in rows]
    widths = [len(h) for h in headers]
    for row in data:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(str(cell)))

    def fmt_row(cells, colorize=False):
        parts = []
        for i, c in enumerate(cells):
            # Pad the plain text to width FIRST, then wrap it in color
            # codes -- padding after coloring would count the invisible
            # escape sequence's characters and misalign every column
            # that follows the status one.
            text = str(c).ljust(widths[i])
            if colorize and i == status_idx:
                color = STATUS_COLORS.get(str(c)) if use_color else None
                if color:
                    text = color + text + _COLOR_RESET
            parts.append(text)
        return "  ".join(parts)

    lines = [fmt_row(headers), fmt_row(["-" * w for w in widths])]
    for row in data:
        lines.append(fmt_row(row, colorize=True))
    return "\n".join(lines)


def render_csv(rows):
    import csv
    import io

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["database", "instance", "node", "last_ru_applied", "apply_date", "status", "note"])
    for r in rows:
        writer.writerow(list(r))
    return buf.getvalue().rstrip("\n")


def build_parser():
    p = argparse.ArgumentParser(
        description="Check the status of the last RU applied via datapatch, across all databases "
                    "visible from this host (local only for Oracle Restart, cluster-wide for Clusterware)."
    )
    p.add_argument("-d", "--databases", nargs="+", metavar="DB",
                    help="Only check these database unique names (default: every database srvctl knows about).")
    p.add_argument("-n", "--name-filter", nargs="+", metavar="PATTERN", dest="name_filter",
                    help="Only check databases whose name contains any of these substrings "
                         "(case-insensitive), e.g. -n css qa dev. Applied on top of "
                         "--databases/the full discovered list.")
    p.add_argument("-p", "--primary-only", action="store_true",
                    help="Only check databases whose role (from `srvctl config database`) is PRIMARY "
                         "-- skips physical/logical/snapshot standby databases.")
    p.add_argument("-u", "--ssh-user", default=DEFAULT_SSH_USER,
                    help="OS user to SSH as when an instance is running on a different node (default: %(default)s).")
    p.add_argument("-o", "--ssh-opt", action="append", default=[], dest="ssh_opts_extra", metavar="OPT",
                    help="Extra single ssh option (e.g. -o '-i /path/to/key'); may be repeated.")
    p.add_argument("-t", "--timeout", type=int, default=30,
                    help="Per-database timeout in seconds for the sqlplus check (default: %(default)s).")
    p.add_argument("-f", "--format", choices=["table", "csv"], default="table",
                    help="Output format (default: %(default)s).")
    p.add_argument("-w", "--warn-older-than", type=float, nargs="?", const=24.0, default=None,
                    metavar="HOURS", dest="warn_older_than",
                    help="Add a warning note when the last RU's apply date is older than this many "
                         "hours. Disabled by default; pass with no value for a 24h default, or "
                         "e.g. -w 72 for a custom threshold.")
    p.add_argument("-c", "--no-color", action="store_true",
                    help="Never colorize the STATUS column, even on a terminal (table format only; "
                         "csv is always plain).")
    return p


def _matches_name_filter(db, patterns):
    if not patterns:
        return True
    lowered = db.lower()
    return any(p.lower() in lowered for p in patterns)


def _is_primary(db):
    try:
        return get_database_role(db) == "PRIMARY"
    except CheckError:
        # Can't tell -- don't silently hide the database from the report;
        # let check_database() surface the real error as an ERROR row
        # instead of pretending it was filtered out on purpose.
        return True


def _use_color(args):
    if args.format != "table" or args.no_color:
        return False
    if os.environ.get("NO_COLOR") is not None:
        return False
    try:
        return sys.stdout.isatty()
    except (AttributeError, ValueError):
        return False


def main(argv=None):
    args = build_parser().parse_args(argv)

    mode = detect_cluster_mode()
    scope = "cluster-wide (Oracle Clusterware)" if mode == "RAC" else "local node only (Oracle Restart)"
    print("# Topology: {} -- {}".format(mode, scope), file=sys.stderr)

    try:
        databases = args.databases if args.databases else list_databases()
    except CheckError as exc:
        print("ERROR: {}".format(exc), file=sys.stderr)
        return 2

    databases = [db for db in databases if _matches_name_filter(db, args.name_filter)]
    if args.primary_only:
        databases = [db for db in databases if _is_primary(db)]

    if not databases:
        print("No databases found (after filtering).", file=sys.stderr)
        return 0

    ssh_opts = list(DEFAULT_SSH_OPTS) + list(args.ssh_opts_extra)
    rows = [
        check_database(db, mode, args.ssh_user, ssh_opts, args.timeout, args.warn_older_than)
        for db in sorted(databases)
    ]

    out = render_csv(rows) if args.format == "csv" else render_table(rows, use_color=_use_color(args))
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())