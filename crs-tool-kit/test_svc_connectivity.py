#!/usr/bin/env python3
"""
test_svc_connectivity.py — test Oracle service connectivity across a RAC cluster.

Maps every database and service registered in Oracle Clusterware (via the
Grid `srvctl`), works out the listener endpoint each database answers on
(`remote_listener` for RAC / RAC One Node databases, `local_listener` for
single-instance databases), then opens a sqlplus connection to each service
using a deliberately INVALID test user/password.

The trick: a connection that reaches the database and is rejected with

    ORA-01017: invalid credential or not authorized; logon denied

proves end-to-end connectivity works — the SCAN/listener accepted the
request, routed it to the service, and the database instance answered. So
ORA-01017 is reported as a connectivity SUCCESS. Any OTHER result
(ORA-12514 service not registered, ORA-12541 no listener, TNS timeouts,
etc.) is a real connectivity problem and is reported with its error
code/description.

Output is a table:

    DATABASE | SERVICE | RUNNING INSTANCES | RESULT | NOTES

and the process exit code is 2 if any service test FAILED.

Connection model (central fan-out, like the other crs-tool-kit scripts):
  * Run from one control host; the script SSHes to the cluster nodes as the
    oracle user (passwordless keys / BatchMode).
  * Cluster inventory comes from the Grid-home `srvctl` on a coordinator
    node (srvctl is cluster-aware, so one node sees every database).
  * The listener parameter is read with `sqlplus / as sysdba` on a node
    that is actually running an instance of the database.
  * The connectivity test itself runs sqlplus on a reachable node (the SCAN
    endpoint is reachable cluster-wide for RAC; the single-instance
    endpoint is reachable over TCP from any node).

Multi-node layouts are handled: databases may run on any subset of nodes
(e.g. db1 on nodes 1/2, db2 on nodes 3/4, ...). The per-database driver
node is chosen from the nodes actually running that database.

Examples:
    # All databases/services across the cluster, 8 tests in parallel
    ./test_svc_connectivity.py -c c03db01,c03db03,c03db04,c03db05,c03db06 -p 8

    # Using a dcli-style group file (defaults to ~/dbs_group)
    ./test_svc_connectivity.py -g dbservers.txt

    # Only databases/services whose name matches a pattern
    ./test_svc_connectivity.py --filter 'earth|mars'
    ./test_svc_connectivity.py --service-filter '_pdb1$'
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
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List, Optional, Tuple

# ORA code that means "reached the DB, bad credentials" => connectivity OK.
ORA_INVALID_LOGIN = "ORA-01017"

# Result codes used in the output table.
R_SUCCESS = "SUCCESS"   # ORA-01017 — listener routed to DB, auth rejected
R_FAIL = "FAIL"         # any other error — real connectivity problem
R_SKIP = "SKIP"         # could not run the test (db down, no endpoint, ...)

# ssh emits a post-quantum KEX warning on stderr on some builds; drop it.
_SSH_NOISE = re.compile(
    r"post-quantum|store now, decrypt later|openssh\.com/pq|"
    r"may need to be upgraded|This session may be vulnerable", re.I)


# --------------------------------------------------------------------------
# SSH
# --------------------------------------------------------------------------

def ssh_run(host: str, user: str, remote_cmd: str, ssh_key: Optional[str],
            timeout: int) -> Tuple[int, str, str]:
    """Run remote_cmd on host over SSH as user. Returns (rc, stdout, stderr)
    with ssh's own noise lines stripped from stderr."""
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
# Data model
# --------------------------------------------------------------------------

# One running instance: name + node it runs on.
Instance = namedtuple("Instance", ["name", "node"])


class Database:
    def __init__(self, unique_name: str) -> None:
        self.unique_name = unique_name
        self.oracle_home = ""               # type: str
        self.db_type = ""                   # RAC / RACONENODE / SINGLE
        self.services = []                  # type: List[str]
        self.running = []                   # type: List[Instance]
        # resolved connection endpoint
        self.host = None                    # type: Optional[str]
        self.port = None                    # type: Optional[str]
        self.listener_param = ""            # value read from the DB
        self.listener_kind = ""             # remote_listener / local_listener
        self.endpoint_note = ""             # how the endpoint was resolved
        self.error = None                   # type: Optional[str]

    @property
    def is_rac(self) -> bool:
        return self.db_type.upper().startswith("RAC")

    @property
    def running_str(self) -> str:
        return ",".join(i.name for i in self.running) or "-"


def short(node: str) -> str:
    return node.split(".")[0]


# --------------------------------------------------------------------------
# srvctl inventory
# --------------------------------------------------------------------------

def _srvctl(grid_home: str) -> str:
    return shlex.quote(os.path.join(grid_home, "bin", "srvctl"))


def discover_grid_home(coord: str, user: str, ssh_key: Optional[str],
                       timeout: int) -> str:
    """Read the Grid Infrastructure home from /etc/oracle/olr.loc."""
    rc, out, err = ssh_run(coord, user, "cat /etc/oracle/olr.loc 2>/dev/null",
                           ssh_key, timeout)
    if rc == 0:
        m = re.search(r"^crs_home=(.+)$", out, re.M)
        if m:
            return m.group(1).strip()
    raise SystemExit("error: could not determine Grid home from "
                     "/etc/oracle/olr.loc on {0} (use --grid-home)".format(coord))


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
    """Fill a Database with config, status and service info (3 srvctl calls,
    run in one SSH round trip)."""
    srv = _srvctl(grid_home)
    cmd = ("{0} config database -d {1}; echo '==STATUS=='; "
           "{0} status database -d {1}; echo '==SERVICE=='; "
           "{0} config service -d {1}"
           ).format(srv, shlex.quote(db.unique_name))
    rc, out, err = ssh_run(coord, user, cmd, ssh_key, timeout)
    if rc != 0 and not out.strip():
        db.error = (err or "srvctl failed").strip()
        return

    config_part, _, rest = out.partition("==STATUS==")
    status_part, _, service_part = rest.partition("==SERVICE==")

    m = re.search(r"^Oracle home:\s*(.+)$", config_part, re.M)
    if m:
        db.oracle_home = m.group(1).strip()
    m = re.search(r"^Type:\s*(\S+)", config_part, re.M)
    if m:
        db.db_type = m.group(1).strip()

    for m in re.finditer(r"^Instance (\S+) is running on node (\S+)",
                         status_part, re.M):
        db.running.append(Instance(m.group(1), m.group(2)))

    for m in re.finditer(r"^Service name:\s*(.+)$", service_part, re.M):
        db.services.append(m.group(1).strip())


# --------------------------------------------------------------------------
# Listener endpoint resolution
# --------------------------------------------------------------------------

def _parse_endpoint(value: str) -> Optional[Tuple[str, str]]:
    """Parse a listener value into (host, port). Handles `host:port` and TNS
    descriptors `(ADDRESS=...(HOST=h)(PORT=p))`. Returns None for aliases or
    empty values."""
    value = (value or "").strip()
    if not value:
        return None
    mh = re.search(r"HOST\s*=\s*([^)\s]+)", value, re.I)
    mp = re.search(r"PORT\s*=\s*(\d+)", value, re.I)
    if mh and mp:
        return mh.group(1), mp.group(1)
    m = re.match(r"^([A-Za-z0-9_.\-]+):(\d+)$", value)
    if m:
        return m.group(1), m.group(2)
    return None


def read_listener_param(node: str, oracle_home: str, sid: str, user: str,
                        ssh_key: Optional[str], timeout: int
                        ) -> Dict[str, str]:
    """Read remote_listener and local_listener from a running instance via
    `/ as sysdba`. Returns {'remote_listener': ..., 'local_listener': ...}."""
    oh = shlex.quote(oracle_home)
    script = (
        'export ORACLE_HOME={oh}; export ORACLE_SID={sid}; '
        'export PATH="$ORACLE_HOME/bin:$PATH"; '
        "sqlplus -s -L '/ as sysdba' 2>&1 <<'__SQL__'\n"
        "set heading off feedback off pages 0 lines 400 trimspool on\n"
        "select 'REMOTE_LISTENER='||value from v$parameter "
        "where name='remote_listener';\n"
        "select 'LOCAL_LISTENER='||value from v$parameter "
        "where name='local_listener';\n"
        "exit\n"
        "__SQL__\n"
    ).format(oh=oh, sid=shlex.quote(sid))
    rc, out, err = ssh_run(node, user, script, ssh_key, timeout)
    result = {"remote_listener": "", "local_listener": ""}
    for line in out.splitlines():
        if line.startswith("REMOTE_LISTENER="):
            result["remote_listener"] = line[len("REMOTE_LISTENER="):].strip()
        elif line.startswith("LOCAL_LISTENER="):
            result["local_listener"] = line[len("LOCAL_LISTENER="):].strip()
    return result


def resolve_endpoint(db: Database, scan_host: str, scan_port: str,
                     reachable: List[str], user: str, ssh_key: Optional[str],
                     timeout: int, vip_host: Optional[str] = None) -> None:
    """Work out (db.host, db.port) and record how it was resolved. When
    vip_host is given, RAC databases are tested through that node VIP instead
    of the SCAN, keeping the port registered in remote_listener."""
    driver = pick_node(db, reachable)
    params = {}
    if driver is not None:
        sid = next(i.name for i in db.running if i.node == driver)
        params = read_listener_param(driver, db.oracle_home, sid, user,
                                     ssh_key, timeout)

    if db.is_rac:
        db.listener_kind = "remote_listener"
        db.listener_param = params.get("remote_listener", "")
        ep = _parse_endpoint(db.listener_param)
        rl_port = ep[1] if ep else (scan_port or "1521")
        if vip_host:
            # Test through a specific node's VIP, but keep the port that the
            # instances register with in remote_listener.
            db.host, db.port = vip_host, rl_port
            db.endpoint_note = "node VIP {0}:{1} (port from remote_listener)".format(
                vip_host, rl_port)
        elif ep:
            db.host, db.port = ep
            db.endpoint_note = "remote_listener (SCAN)"
        elif scan_host:
            db.host, db.port = scan_host, scan_port
            db.endpoint_note = "SCAN (remote_listener unparsed)"
        else:
            db.endpoint_note = "no endpoint (remote_listener unavailable)"
    else:
        db.listener_kind = "local_listener"
        db.listener_param = params.get("local_listener", "")
        ep = _parse_endpoint(db.listener_param)
        if ep:
            db.host, db.port = ep
            db.endpoint_note = "local_listener"
        elif driver is not None:
            # local_listener empty/alias: default to the instance node:1521
            db.host, db.port = driver, scan_port or "1521"
            db.endpoint_note = "instance node:{0} (local_listener default)".format(
                db.port)
        else:
            db.endpoint_note = "no endpoint (instance not running/reachable)"


def pick_node(db: Database, reachable: List[str]) -> Optional[str]:
    """A reachable node running an instance of this database, or None."""
    for inst in db.running:
        if short(inst.node) in reachable or inst.node in reachable:
            return inst.node if inst.node in reachable else short(inst.node)
    return None


# --------------------------------------------------------------------------
# The connectivity test
# --------------------------------------------------------------------------

def _extract_result(output: str, rc: int) -> Tuple[str, str]:
    """Interpret sqlplus output. Returns (result, note)."""
    if rc == 124:
        return R_FAIL, "connection timed out"
    m = re.search(r"\b(ORA|TNS)-(\d{5})\b", output)
    if m:
        code = "{0}-{1}".format(m.group(1), m.group(2))
        if code == ORA_INVALID_LOGIN:
            return R_SUCCESS, "ORA-01017 (listener routed to DB; auth rejected)"
        # grab the message text that follows the code, first line only
        idx = output.find(code)
        tail = output[idx:].splitlines()[0].strip()
        return R_FAIL, tail
    if re.search(r"^Connected\.", output, re.M):
        return R_SUCCESS, "connected (unexpected with test credentials)"
    if "command not found" in output or "No such file" in output:
        return R_FAIL, "sqlplus not found in Oracle home"
    first = next((l.strip() for l in output.splitlines() if l.strip()), "")
    return R_FAIL, "unexpected output: {0}".format(first) if first \
        else "no output from sqlplus"


def test_svc_connectivity(db: Database, service: str, run_host: str,
                          test_user: str, test_pw: str, user: str,
                          ssh_key: Optional[str], ssh_timeout: int,
                          login_timeout: int) -> Tuple[str, str]:
    """Open a sqlplus connection to `service` with an invalid user/password
    and classify the outcome. Returns (result, note).

    ORA-01017 => SUCCESS (connectivity proven). Anything else => FAIL with
    the error code/description, or SKIP when no endpoint is known.
    """
    if not db.host or not db.port:
        return R_SKIP, db.endpoint_note or "no listener endpoint"

    connstr = "{0}/{1}@//{2}:{3}/{4}".format(
        test_user, test_pw, db.host, db.port, service)
    oh = shlex.quote(db.oracle_home or "")
    remote = (
        'export ORACLE_HOME={oh}; export PATH="$ORACLE_HOME/bin:$PATH"; '
        'echo exit | timeout {t} sqlplus -s -L {conn} 2>&1'
    ).format(oh=oh, t=login_timeout, conn=shlex.quote(connstr))

    rc, out, err = ssh_run(run_host, user, remote, ssh_key, ssh_timeout)
    if rc == 255 and not out.strip():
        return R_SKIP, "ssh to {0} failed: {1}".format(run_host, err or rc)
    return _extract_result(out, rc)


# --------------------------------------------------------------------------
# Table rendering
# --------------------------------------------------------------------------

def render_table(rows: List[List[str]], headers: List[str]) -> str:
    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))

    def fmt(cells):
        return "  ".join(c.ljust(widths[i]) for i, c in enumerate(cells))

    out = [fmt(headers), "  ".join("-" * w for w in widths)]
    out += [fmt(r) for r in rows]
    return "\n".join(out)


# --------------------------------------------------------------------------
# SCAN discovery
# --------------------------------------------------------------------------

def resolve_node_vip(coord: str, grid_home: str, node: str, user: str,
                     ssh_key: Optional[str], timeout: int) -> Optional[str]:
    """Return a node's VIP host (VIP Name, falling back to its IPv4 address)
    from `srvctl config vip -n <node>`, or None if it can't be resolved."""
    rc, out, _ = ssh_run(
        coord, user,
        "{0} config vip -n {1}".format(_srvctl(grid_home), shlex.quote(node)),
        ssh_key, timeout)
    if rc != 0:
        return None
    m = re.search(r"^VIP Name:\s*(\S+)", out, re.M)
    if m:
        return m.group(1).strip()
    m = re.search(r"^VIP IPv4 Address:\s*(\S+)", out, re.M)
    if m:
        return m.group(1).strip()
    return None


def discover_scan(coord: str, grid_home: str, user: str,
                  ssh_key: Optional[str], timeout: int) -> Tuple[str, str]:
    """Return (scan_name, scan_port) from srvctl, best-effort."""
    srv = _srvctl(grid_home)
    rc, out, _ = ssh_run(coord, user, "{0} config scan".format(srv),
                         ssh_key, timeout)
    name = ""
    m = re.search(r"SCAN name:\s*([^,]+)", out)
    if m:
        name = m.group(1).strip()
    port = "1521"
    rc, out, _ = ssh_run(coord, user, "{0} config scan_listener".format(srv),
                         ssh_key, timeout)
    m = re.search(r"TCP:(\d+)", out)
    if m:
        port = m.group(1)
    return name, port


# --------------------------------------------------------------------------
# Reachability
# --------------------------------------------------------------------------

def reachable_nodes(hosts: List[str], user: str, ssh_key: Optional[str],
                    timeout: int, workers: int) -> List[str]:
    ok = []

    def probe(h):
        rc, _, _ = ssh_run(h, user, "echo ok", ssh_key, timeout)
        return h, rc == 0

    with ThreadPoolExecutor(max_workers=max(1, min(workers, len(hosts)))) as pool:
        for h, good in pool.map(probe, hosts):
            if good:
                ok.append(h)
    # preserve input order
    return [h for h in hosts if h in ok]


# --------------------------------------------------------------------------
# Server-list resolution (-g / -c), dcli style
# --------------------------------------------------------------------------

DEFAULT_GROUP_FILE = os.path.join(os.path.expanduser("~"), "dbs_group")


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


# --------------------------------------------------------------------------
# Main driver
# --------------------------------------------------------------------------

def _compiled(pattern: Optional[str]):
    return re.compile(pattern) if pattern else None


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if args.ssh_key:
        args.ssh_key = os.path.expanduser(args.ssh_key)
        if not os.path.exists(args.ssh_key):
            print("error: SSH key not found: {0}".format(args.ssh_key),
                  file=sys.stderr)
            return 1

    hosts = resolve_servers(args)
    reach = reachable_nodes(hosts, args.user, args.ssh_key, args.ssh_timeout,
                            args.parallel)
    if not reach:
        print("error: none of the servers were reachable over SSH as {0}: {1}"
              .format(args.user, ", ".join(hosts)), file=sys.stderr)
        return 1
    reach_short = [short(h) for h in reach]
    coord = reach[0]
    unreachable = [h for h in hosts if h not in reach]

    grid_home = args.grid_home or discover_grid_home(
        coord, args.user, args.ssh_key, args.ssh_timeout)
    scan_host, scan_port = discover_scan(coord, grid_home, args.user,
                                         args.ssh_key, args.ssh_timeout)

    # Optional: test RAC databases through a specific node VIP instead of SCAN.
    vip_host = None
    if args.vip:
        vip_host = resolve_node_vip(coord, grid_home, args.vip, args.user,
                                    args.ssh_key, args.ssh_timeout)
        if not vip_host:
            print("warning: could not resolve a VIP for '{0}' via srvctl; "
                  "using it verbatim as the host".format(args.vip),
                  file=sys.stderr)
            vip_host = args.vip

    db_filter = _compiled(args.db_filter)
    svc_filter = _compiled(args.service_filter)
    any_filter = _compiled(args.filter)

    # ---- inventory (parallel per database) ----
    names = list_databases(coord, grid_home, args.user, args.ssh_key,
                           args.ssh_timeout)
    if db_filter:
        names = [n for n in names if db_filter.search(n)]
    databases = [Database(n) for n in names]

    def _load(db):
        load_database(coord, grid_home, db, args.user, args.ssh_key,
                      args.ssh_timeout)
        if not db.error:
            resolve_endpoint(db, scan_host, scan_port, reach_short,
                             args.user, args.ssh_key, args.ssh_timeout,
                             vip_host=vip_host)

    with ThreadPoolExecutor(max_workers=args.parallel) as pool:
        list(pool.map(_load, databases))

    # ---- build the list of (database, service) tests ----
    Test = namedtuple("Test", ["db", "service"])
    tests = []  # type: List[Test]
    for db in databases:
        svcs = list(db.services)
        if svc_filter:
            svcs = [s for s in svcs if svc_filter.search(s)]
        if any_filter:
            svcs = [s for s in svcs
                    if any_filter.search(s) or any_filter.search(db.unique_name)]
        for s in svcs:
            tests.append(Test(db, s))
        if not svcs and not svc_filter:
            # Keep the database visible even with no (matching) services,
            # unless a service filter explicitly narrowed it out.
            if not any_filter or any_filter.search(db.unique_name):
                tests.append(Test(db, ""))

    # ---- run connectivity tests in parallel ----
    results = {}  # type: Dict[int, Tuple[str, str]]

    def _run(idx_test):
        idx, t = idx_test
        db = t.db
        if db.error:
            return idx, (R_SKIP, "inventory error: {0}".format(db.error))
        if not t.service:
            return idx, (R_SKIP, "no services registered")
        run_host = pick_node(db, reach_short) or coord
        return idx, test_svc_connectivity(
            db, t.service, run_host, args.test_user, args.test_password,
            args.user, args.ssh_key, args.ssh_timeout, args.login_timeout)

    with ThreadPoolExecutor(max_workers=args.parallel) as pool:
        for idx, res in pool.map(_run, list(enumerate(tests))):
            results[idx] = res

    # In --vip mode, a service whose instance does not run on the targeted
    # node is *expected* to fail with ORA-12514 (that node's listener does
    # not know it). Flag those so they don't read as real problems.
    vip_target = short(args.vip) if (vip_host and args.vip) else None

    def _expected_vip_fail(db) -> bool:
        if not vip_target or not db.is_rac:
            return False
        return vip_target not in {short(i.node) for i in db.running}

    # ---- render ----
    rows = []
    n_ok = n_fail = n_skip = n_expected = 0
    for idx, t in enumerate(tests):
        result, note = results[idx]
        if result == R_SUCCESS:
            n_ok += 1
            note = ""   # notes not needed for successful tests
        elif result == R_FAIL:
            if _expected_vip_fail(t.db):
                n_expected += 1
                note = "{0}  [expected: {1} runs no instance of {2}]".format(
                    note, args.vip, t.db.unique_name)
            else:
                n_fail += 1
        else:
            n_skip += 1
        rows.append([t.db.unique_name, t.service or "(none)",
                     t.db.running_str, result, note])

    print(render_table(rows, ["DATABASE", "SERVICE", "RUNNING INSTANCES",
                              "RESULT", "NOTES"]))
    print()
    if vip_host:
        rac_target = "node VIP '{0}' (RAC, port from remote_listener)".format(
            vip_host)
    else:
        rac_target = "SCAN '{0}:{1}' (RAC)".format(scan_host, scan_port)
    print("endpoint: {0} tested services via {1} / local_listener (single)"
          .format(len(tests), rac_target))
    fail_str = str(n_fail)
    if n_expected:
        fail_str += " + {0} expected".format(n_expected)
    print("summary : {0} SUCCESS, {1} FAIL, {2} SKIP   "
          "(test user '{3}')".format(n_ok, fail_str, n_skip, args.test_user))
    if n_expected:
        print("note    : in --vip mode, {0} failure(s) are expected — the "
              "service's instance does not run on {1} (ORA-12514). Only "
              "unexpected failures set the exit code."
              .format(n_expected, args.vip))
    if unreachable:
        print("note    : unreachable nodes skipped: {0}"
              .format(", ".join(unreachable)))
    return 2 if n_fail else 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="test_svc_connectivity.py",
        description="Test Oracle service connectivity across a RAC cluster "
                    "using an invalid login (ORA-01017 == reachable).",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    sel = p.add_mutually_exclusive_group(required=False)
    sel.add_argument("-g", "--group", metavar="FILE",
                     help="file with one server per line (dcli-style). "
                          "Defaults to ~/dbs_group if neither -g nor -c given.")
    sel.add_argument("-c", "--cells", metavar="LIST",
                     help="comma-separated list of servers (dcli-style)")
    p.add_argument("-l", "--user", default="oracle",
                   help="SSH user to connect as (default: oracle)")
    p.add_argument("-i", "--ssh-key", metavar="KEYFILE",
                   help="SSH private key file (passed to ssh -i)")
    p.add_argument("-p", "--parallel", type=int, default=8, metavar="N",
                   help="max tests to run in parallel (default: 8)")
    p.add_argument("-f", "--filter", metavar="REGEX",
                   help="only databases/services whose name matches REGEX "
                        "(matches database OR service name)")
    p.add_argument("--db-filter", metavar="REGEX",
                   help="only databases whose unique name matches REGEX")
    p.add_argument("--service-filter", metavar="REGEX",
                   help="only services whose name matches REGEX")
    p.add_argument("--vip", metavar="NODE",
                   help="test RAC databases through this node's VIP instead "
                        "of the SCAN (port is kept from remote_listener). "
                        "Accepts a node name (VIP resolved via srvctl) or a "
                        "VIP host/IP used verbatim")
    p.add_argument("--test-user", default="svc_conn_test",
                   help="invalid test user for the login (default: "
                        "svc_conn_test)")
    p.add_argument("--test-password", default="svc_conn_test",
                   help="invalid test password (default: svc_conn_test)")
    p.add_argument("--grid-home", metavar="PATH",
                   help="Grid Infrastructure home (default: auto from "
                        "/etc/oracle/olr.loc)")
    p.add_argument("--ssh-timeout", type=int, default=15, metavar="SECS",
                   help="SSH connect timeout (default: 15)")
    p.add_argument("--login-timeout", type=int, default=15, metavar="SECS",
                   help="per-connection sqlplus timeout (default: 15)")
    return p


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\ninterrupted", file=sys.stderr)
        sys.exit(130)
