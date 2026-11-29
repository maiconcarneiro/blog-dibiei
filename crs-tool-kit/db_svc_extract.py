#!/usr/bin/env python3
"""
db_svc_extract.py — generate srvctl commands to recreate databases/services.

Reads the configuration of every database registered in Oracle Clusterware /
Oracle Restart (`srvctl config database`) and of every service registered on
it (`srvctl config service`), then prints the `srvctl add ...` commands that
recreate them with the same settings. Nothing is executed against the
cluster except read-only `srvctl config` calls; the output is a script you
review and run yourself on the target.

Typical use: rebuilding a database after a cluster re-image, cloning the
registration to a DR/standby cluster, or keeping a text record of the
registered configuration.

Per database it emits:
  * srvctl add database   (home, spfile, pwfile, role, policy, disk groups, ...)
  * srvctl add instance   (admin-managed RAC: one per instance/node)
  * srvctl disable database   (only if the database is disabled)
  * srvctl add service    (one per service, with every non-default attribute)
  * srvctl disable service    (only if the service is disabled)
  * srvctl start database/service   (only with --start)

Run it on a cluster node as the Grid/Oracle owner with `srvctl` on PATH (or
pass --srvctl / --grid-home).

Examples:
    # All databases, print to the terminal
    ./db_svc_extract.py

    # One database (regex on the unique name), save to a file
    ./db_svc_extract.py --db '^earth_c3$' -o recreate_earth.sh

    # Include start commands, use a specific Grid home
    ./db_svc_extract.py --start --grid-home /u01/app/19.0.0/grid
"""

# Targets Python 3.6+ (no dataclasses, no subprocess.run(capture_output=)).
# Oracle DB/grid hosts frequently ship an old vendor/system Python.

import argparse
import os
import re
import shlex
import subprocess
import sys
from datetime import datetime
from typing import Dict, List, Optional, Tuple


# --------------------------------------------------------------------------
# srvctl wrapper
# --------------------------------------------------------------------------

class SrvctlError(RuntimeError):
    pass


def run_srvctl(srvctl: str, args: List[str], check: bool = True) -> str:
    """Run a read-only `srvctl` command and return stdout."""
    cmd = [srvctl] + args
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, universal_newlines=True)
    except FileNotFoundError:
        raise SrvctlError(
            "`{0}` was not found. Run this on a cluster node as the Oracle "
            "owner with the environment sourced, or use --srvctl / "
            "--grid-home.".format(srvctl))
    if check and proc.returncode != 0:
        raise SrvctlError("Command failed ({0}): {1}\n{2}".format(
            proc.returncode, " ".join(cmd),
            proc.stderr.strip() or proc.stdout.strip()))
    return proc.stdout


# --------------------------------------------------------------------------
# Field parsing
# --------------------------------------------------------------------------

# Some `srvctl config` builds drop the newline after a blank field, gluing
# the next label onto the same line ("Available instances: CSS critical: no").
# Value capture therefore stops at the end of the line OR at the start of the
# next known label, not just at the end of the line.

DB_LABELS = [
    "Database unique name", "Database name", "Oracle home", "Oracle user",
    "Spfile", "Password file", "Domain", "Start options", "Stop options",
    "Database role", "Management policy", "Server pools", "Disk Groups",
    "Mount point paths", "Services", "Type", "Start concurrency",
    "Stop concurrency", "OSDBA group", "OSOPER group", "Database instances",
    "Configured nodes", "CSS critical", "CPU count", "Memory target",
    "Maximum memory", "Default network number for database services",
    "PRKO-", "Database is administrator managed", "Database is policy managed",
    "Database is enabled", "Database is disabled",
]

SVC_LABELS = [
    "Service name", "Server pool", "Cardinality", "Service role",
    "Management policy", "DTP transaction", "AQ HA notifications", "Global",
    "Commit Outcome", "Failover type", "Failover method", "Failover retries",
    "Failover delay", "Failover restore", "TAF failover retries",
    "TAF failover delay", "Connection Load Balancing Goal",
    "Runtime Load Balancing Goal", "TAF policy specification", "Edition",
    "Pluggable database name", "Maximum lag time",
    "SQL Translation Profile", "Retention", "Replay Initiation Time",
    "Drain timeout", "Stop option", "Session State Consistency",
    "GSM flags", "Service is enabled", "Service is disabled",
    "Preferred instances", "Available instances", "CSS critical",
]


def _lookahead(labels: List[str]) -> str:
    return "|".join(re.escape(l) + r":" for l in labels)


def extract(text: str, label: str, labels: List[str]) -> Optional[str]:
    """Value of `label: value`, or None if absent/blank."""
    pattern = (r"(?:^|\s){0}:[ \t]*(.*?)(?=\s*(?:{1})|[ \t]*$)"
               .format(re.escape(label), _lookahead(labels)))
    m = re.search(pattern, text, re.MULTILINE)
    if not m:
        return None
    return m.group(1).strip() or None


def first_int(val: Optional[str]) -> Optional[str]:
    """'86400 seconds' -> '86400'."""
    if not val:
        return None
    m = re.match(r"\d+", val)
    return m.group(0) if m else None


# --------------------------------------------------------------------------
# Command builders
# --------------------------------------------------------------------------

class Cmd(object):
    """A srvctl command built from (flag, value) pairs; blank values are
    dropped so callers can pass optional fields unconditionally."""

    def __init__(self, *words: str) -> None:
        self.words = list(words)

    def opt(self, flag: str, value: Optional[str],
            skip: Tuple[str, ...] = ()) -> "Cmd":
        if value is None or value == "":
            return self
        if value.lower() in [s.lower() for s in skip]:
            return self
        self.words += [flag, shlex.quote(value)]
        return self

    def render(self) -> str:
        head, rest = [], []
        for w in self.words:
            (rest if w.startswith("-") or rest else head).append(w)
        # one "-flag value" pair per continuation line
        pairs, i = [], 0
        while i < len(rest):
            if i + 1 < len(rest) and not rest[i + 1].startswith("-"):
                pairs.append(rest[i] + " " + rest[i + 1])
                i += 2
            else:
                pairs.append(rest[i])
                i += 1
        return " \\\n    ".join([" ".join(head)] + pairs)


def is_zero(val: Optional[str]) -> bool:
    return not val or val.strip() in ("0", "")


# --------------------------------------------------------------------------
# Database
# --------------------------------------------------------------------------

def database_commands(db: str, cfg: str, start: bool) -> List[str]:
    f = lambda label: extract(cfg, label, DB_LABELS)   # noqa: E731
    unique = f("Database unique name") or db
    dbtype = (f("Type") or "").upper()
    policy_managed = "Database is policy managed" in cfg
    insts = [x.strip() for x in (f("Database instances") or "").split(",")
             if x.strip()]
    nodes = [x.strip() for x in (f("Configured nodes") or "").split(",")
             if x.strip()]

    out = []  # type: List[str]
    kind = "policy managed" if policy_managed else "administrator managed"
    out.append("# ---- database {0}  (type {1}, {2}) ----".format(
        unique, dbtype or "?", kind))

    add = Cmd("srvctl", "add", "database")
    add.opt("-db", unique)
    dbname = f("Database name")
    if dbname and dbname != unique:
        add.opt("-dbname", dbname)
    add.opt("-oraclehome", f("Oracle home"))
    add.opt("-user", f("Oracle user"))
    add.opt("-dbtype", dbtype)
    add.opt("-spfile", f("Spfile"))
    add.opt("-pwfile", f("Password file"))
    add.opt("-domain", f("Domain"))
    add.opt("-role", f("Database role"))
    add.opt("-startoption", f("Start options"))
    add.opt("-stopoption", f("Stop options"))
    add.opt("-policy", f("Management policy"))
    add.opt("-diskgroup", f("Disk Groups"))
    add.opt("-acfspath", f("Mount point paths"))
    add.opt("-group", f("OSDBA group"))
    add.opt("-groupoper", f("OSOPER group"))
    add.opt("-netnum", f("Default network number for database services"),
            skip=("1",))
    add.opt("-css_critical", f("CSS critical"), skip=("no",))
    for flag, label in (("-cpucount", "CPU count"),
                        ("-memorytarget", "Memory target"),
                        ("-maxmemory", "Maximum memory")):
        v = f(label)
        if not is_zero(v):
            add.opt(flag, v)
    add.opt("-startconcurrency", f("Start concurrency"))
    add.opt("-stopconcurrency", f("Stop concurrency"))

    if policy_managed:
        add.opt("-serverpool", f("Server pools"))
    elif dbtype.startswith("RACONE"):
        # RAC One Node: placement node + instance-name prefix.
        add.opt("-node", nodes[0] if nodes else None)
        add.opt("-instance", insts[0] if insts else None)
    elif dbtype == "SINGLE" and nodes:
        add.opt("-node", nodes[0])
    out.append(add.render())

    # Admin-managed RAC: instances are registered separately.
    if not policy_managed and dbtype == "RAC" and insts:
        if len(insts) == len(nodes):
            for inst, node in zip(insts, nodes):
                out.append(Cmd("srvctl", "add", "instance")
                           .opt("-db", unique).opt("-instance", inst)
                           .opt("-node", node).render())
        else:
            out.append("# WARNING: instances ({0}) and configured nodes ({1}) "
                       "don't pair up; add the instances by hand "
                       "(srvctl add instance).".format(
                           ",".join(insts), ",".join(nodes)))

    if "Database is disabled" in cfg:
        out.append("srvctl disable database -db {0}".format(shlex.quote(unique)))
    elif start:
        out.append("srvctl start database -db {0}".format(shlex.quote(unique)))
    return out


# --------------------------------------------------------------------------
# Services
# --------------------------------------------------------------------------

def split_service_blocks(text: str) -> List[str]:
    # Slice on "Service name:" by hand: re.split() on a zero-width pattern
    # raises ValueError on Python 3.6.
    starts = [m.start() for m in
              re.finditer(r"^Service name:\s*", text, re.MULTILINE)]
    return [text[s: starts[i + 1] if i + 1 < len(starts) else len(text)]
            for i, s in enumerate(starts)]


def service_commands(db: str, block: str, policy_managed: bool,
                     start: bool) -> List[str]:
    f = lambda label: extract(block, label, SVC_LABELS)   # noqa: E731
    name = f("Service name")
    if not name:
        return []
    out = ["# service {0}".format(name)]

    add = Cmd("srvctl", "add", "service")
    add.opt("-db", db).opt("-service", name)

    pref = f("Preferred instances")
    avail = f("Available instances")
    if policy_managed:
        add.opt("-serverpool", f("Server pool"))
        add.opt("-cardinality", f("Cardinality"))
    else:
        add.opt("-preferred", pref)
        add.opt("-available", avail)

    add.opt("-pdb", f("Pluggable database name"))
    add.opt("-role", f("Service role"), skip=("PRIMARY",))
    add.opt("-policy", f("Management policy"), skip=("AUTOMATIC",))
    add.opt("-clbgoal", f("Connection Load Balancing Goal"), skip=("LONG",))
    add.opt("-rlbgoal", f("Runtime Load Balancing Goal"), skip=("NONE",))
    add.opt("-notification", f("AQ HA notifications"), skip=("false",))
    add.opt("-dtp", f("DTP transaction"), skip=("false",))
    add.opt("-global", f("Global"), skip=("false",))
    add.opt("-commit_outcome", f("Commit Outcome"), skip=("false",))
    add.opt("-failovertype", f("Failover type"), skip=("NONE",))
    add.opt("-failovermethod", f("Failover method"), skip=("NONE",))
    add.opt("-failoverretry",
            first_int(f("Failover retries") or f("TAF failover retries")),
            skip=("0",))
    add.opt("-failoverdelay",
            first_int(f("Failover delay") or f("TAF failover delay")),
            skip=("0",))
    add.opt("-failover_restore", f("Failover restore"), skip=("NONE",))
    add.opt("-tafpolicy", f("TAF policy specification"), skip=("NONE",))
    add.opt("-edition", f("Edition"))
    add.opt("-maxlag", f("Maximum lag time"), skip=("ANY",))
    add.opt("-sql_translation_profile", f("SQL Translation Profile"))
    add.opt("-retention", first_int(f("Retention")), skip=("0",))
    add.opt("-replay_init_time", first_int(f("Replay Initiation Time")),
            skip=("0",))
    add.opt("-drain_timeout", first_int(f("Drain timeout")))
    add.opt("-stopoption", f("Stop option"), skip=("NONE",))
    add.opt("-session_state", f("Session State Consistency"),
            skip=("DYNAMIC",))
    add.opt("-css_critical", f("CSS critical"), skip=("no",))
    out.append(add.render())

    if re.search(r"Service is disabled", block):
        out.append("srvctl disable service -db {0} -service {1}".format(
            shlex.quote(db), shlex.quote(name)))
    elif start:
        out.append("srvctl start service -db {0} -service {1}".format(
            shlex.quote(db), shlex.quote(name)))
    return out


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def resolve_srvctl(args: argparse.Namespace) -> str:
    if args.srvctl:
        return args.srvctl
    if args.grid_home:
        return os.path.join(args.grid_home, "bin", "srvctl")
    try:
        with open("/etc/oracle/olr.loc") as fh:
            m = re.search(r"^crs_home=(.+)$", fh.read(), re.M)
        if m:
            cand = os.path.join(m.group(1).strip(), "bin", "srvctl")
            if os.path.exists(cand):
                return cand
    except (IOError, OSError):
        pass
    return "srvctl"


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Generate srvctl commands that recreate the registered "
                    "databases and services with the same configuration.")
    ap.add_argument("--db", "--filter", dest="db_filter", metavar="REGEX",
                    help="only databases whose unique name matches REGEX")
    ap.add_argument("--service-filter", metavar="REGEX",
                    help="only services whose name matches REGEX")
    ap.add_argument("--no-services", action="store_true",
                    help="emit database commands only")
    ap.add_argument("--start", action="store_true",
                    help="also emit srvctl start database/service commands")
    ap.add_argument("-o", "--output", metavar="FILE",
                    help="write the script to FILE instead of stdout")
    ap.add_argument("--srvctl", metavar="PATH",
                    help="srvctl binary to use (default: Grid home from "
                         "/etc/oracle/olr.loc, else PATH)")
    ap.add_argument("--grid-home", metavar="PATH",
                    help="Grid Infrastructure home (uses PATH/bin/srvctl)")
    args = ap.parse_args()

    srvctl = resolve_srvctl(args)
    try:
        names = [l.strip() for l in
                 run_srvctl(srvctl, ["config", "database"]).splitlines()
                 if l.strip()]
        if args.db_filter:
            rx = re.compile(args.db_filter)
            names = [n for n in names if rx.search(n)]
        svc_rx = re.compile(args.service_filter) if args.service_filter else None

        lines = [
            "#!/usr/bin/env bash",
            "# srvctl commands to recreate databases/services — generated by "
            "db_svc_extract.py",
            "# source host: {0}   generated: {1}".format(
                os.uname().nodename, datetime.now().strftime("%Y-%m-%dT%H:%M:%S")),
            "# Review before running: paths, nodes and disk groups must exist "
            "on the target.",
            "# Run as the Oracle owner with srvctl from the matching home.",
            "",
        ]
        for db in names:
            cfg = run_srvctl(srvctl, ["config", "database", "-db", db])
            policy = "Database is policy managed" in cfg
            lines += database_commands(db, cfg, args.start)
            if not args.no_services:
                svc_out = run_srvctl(srvctl, ["config", "service", "-db", db],
                                     check=False)
                for block in split_service_blocks(svc_out):
                    name = extract(block, "Service name", SVC_LABELS)
                    if svc_rx and not (name and svc_rx.search(name)):
                        continue
                    lines.append("")
                    lines += service_commands(db, block, policy, args.start)
            lines.append("")
    except SrvctlError as e:
        print("error: {0}".format(e), file=sys.stderr)
        return 1

    if not names:
        print("error: no databases matched.", file=sys.stderr)
        return 1

    script = "\n".join(lines)
    if args.output:
        with open(args.output, "w") as fh:
            fh.write(script)
        os.chmod(args.output, 0o755)
        print("wrote {0} ({1} database(s))".format(args.output, len(names)),
              file=sys.stderr)
    else:
        print(script)
    return 0


if __name__ == "__main__":
    sys.exit(main())
