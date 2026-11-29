#!/usr/bin/env python3
"""
crs_svc_helper.py — Oracle Clusterware service drain/restore helper.

Discovers registered databases and services on an Oracle RAC cluster (via
`srvctl`), works out which services are running on one or more nodes, and
generates the `srvctl` commands needed to move them off those nodes before
a patch, then to bring them back afterwards.

Two ways to use it (per database/service action):

  --mode generate   Only print/save the srvctl commands. Nothing is run.
                     This is the safe default — review and run the commands
                     yourself.

  --mode execute     Print a human-readable plan (with any outage warnings),
                     ask for a y/N confirmation, then run the commands
                     (in parallel across services, in background threads),
                     wait for them to finish, and print the final service
                     status.

Typical workflow for a 2-node RAC (node1, node2):

    # Before patching node1: move/stop everything running there
    ./crs_svc_helper.py drain-node --node node1 --mode execute

    # ... patch node1, reboot, etc ...

    # Bring services back to exactly where they were before the drain
    ./crs_svc_helper.py restore --node node1 --mode execute

    # Repeat for node2
    ./crs_svc_helper.py drain-node --node node2 --mode execute
    # ... patch node2 ...
    ./crs_svc_helper.py restore --node node2 --mode execute

`--node` accepts more than one node, for patching several nodes in the same
batch (e.g. a 6-node cluster with independent 2-node databases on nodes
1-2, 3-4 and 5-6, patched as batches {1,3,5} then {2,4,6}). All nodes in
the batch are treated as unavailable together when deciding where a
service can go. Give a node its own fallback inline as NODE=FALLBACK, or
set `--fallback-node` as the default for any node that doesn't specify one:

    ./crs_svc_helper.py drain-node --node node1=node2 node3=node4 node5=node6 \\
        --mode execute

    ./crs_svc_helper.py restore --node node1 --mode execute
    ./crs_svc_helper.py restore --node node3 --mode execute
    ./crs_svc_helper.py restore --node node5 --mode execute

`restore` reconciles *current live status* against the state recorded just
before that drain, rather than blindly replaying the drain's commands in
reverse — so restoring an older snapshot after other drain/restore cycles
have already touched the same services still converges correctly instead
of erroring on a command that no longer applies (e.g. relocating onto an
instance that's already running).

See README.md for the full worked examples this is modeled on.

Assumptions / scope (see README.md for details):
  * Admin-managed databases only (fixed preferred/available instance lists).
    Policy-managed (server pool) databases are not handled.
  * Must be run as a user with `srvctl` on PATH and permission to query and
    modify the resources involved (typically the Oracle "oracle"/DB owner
    user, with the DB environment already sourced).
  * `srvctl` output is parsed with regular expressions. The wording is
    fairly stable across 12c/19c/21c but is not guaranteed — if your version
    differs, check `discover` output against `srvctl config/status` by hand
    before trusting `drain-node`/`restore` output, and adjust the parsing
    functions or the flags in Action.command() if needed.
"""

# Targets Python 3.6+ (no `from __future__ import annotations`, no
# `dataclasses` module, no `subprocess.run(capture_output=...)` — all of
# those need 3.7+). Oracle DB/grid hosts often ship an old vendor/system
# Python, so this deliberately avoids anything newer than 3.6 needs.

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional


# --------------------------------------------------------------------------
# srvctl wrapper
# --------------------------------------------------------------------------

class SrvctlError(RuntimeError):
    pass


def run_srvctl(args: List[str], check: bool = True) -> str:
    """Run an `srvctl` command and return stdout. Raises SrvctlError on
    non-zero exit when check=True."""
    cmd = ["srvctl"] + args
    try:
        # stdout/stderr=PIPE + universal_newlines (not capture_output=/
        # text=, which need Python 3.7+) for 3.6 compatibility.
        proc = subprocess.run(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            universal_newlines=True,
        )
    except FileNotFoundError:
        raise SrvctlError(
            "`srvctl` was not found on PATH. Run this script on a cluster "
            "node as the Oracle database/grid owner, with the environment "
            "sourced (e.g. `. oraenv`)."
        )
    if check and proc.returncode != 0:
        raise SrvctlError(
            f"Command failed ({proc.returncode}): {' '.join(cmd)}\n"
            f"{proc.stderr.strip() or proc.stdout.strip()}"
        )
    return proc.stdout


# Some `srvctl config service` builds (observed on certain 19c/21c point
# releases) drop the newline after a field whose value is blank, so e.g.
# an empty "Available instances:" runs straight into the next field on the
# same physical line — "Available instances: CSS critical: no" instead of
# two separate lines. A plain "rest of the line" capture then swallows the
# next field's label and value as if they were the (wrong) instance list.
# To guard against that, value capture stops at whichever comes first: the
# end of the line, or the start of another known config field label.
_SERVICE_CONFIG_FIELD_LABELS = [
    "Service is enabled on nodes", "Service is disabled on nodes",
    "Service name", "Service role", "Server pool", "Cardinality",
    "Disconnect", "Management policy", "DTP transaction",
    "AQ HA notifications", "Failover type", "Failover method",
    "TAF failover retries", "TAF failover delay",
    "Connection Load Balancing Goal", "Runtime Load Balancing Goal",
    "TAF policy specification", "Edition", "Pluggable database name",
    "Maximum lag time", "SQL Translation Profile", "Retention",
    "Replay Initiation Time", "Drain timeout", "Stop option",
    "Session State Consistency", "GSM Flags", "Preferred instances",
    "Available instances", "CSS critical",
]
_NEXT_LABEL_LOOKAHEAD = "|".join(
    re.escape(lbl) + r":" for lbl in _SERVICE_CONFIG_FIELD_LABELS
)


def _extract_field(text: str, label: str) -> Optional[str]:
    # Not anchored to the start of a line: a field can end up glued onto
    # the end of the *previous* field's (blank) value on the same physical
    # line just as easily as having something glued onto its own end (see
    # comment above), so we look for the label anywhere and only rely on
    # the lookahead below to bound the captured value.
    pattern = (
        rf"{re.escape(label)}:\s*(.*?)"
        rf"(?=\s*(?:{_NEXT_LABEL_LOOKAHEAD})|\s*$)"
    )
    m = re.search(pattern, text, re.MULTILINE)
    if not m:
        return None
    val = m.group(1).strip()
    return val or None


def _split_list(val: Optional[str]) -> List[str]:
    if not val:
        return []
    return [x.strip() for x in val.split(",") if x.strip()]


# --------------------------------------------------------------------------
# Data model
# --------------------------------------------------------------------------

class Service(object):
    def __init__(self, db, name, preferred=None, available=None,
                 running_instances=None):
        self.db = db
        self.name = name
        self.preferred = list(preferred) if preferred else []  # type: List[str]
        self.available = list(available) if available else []  # type: List[str]
        self.running_instances = (
            list(running_instances) if running_instances else []
        )  # type: List[str]

    def all_configured_instances(self):
        seen = []
        for i in self.preferred + self.available:
            if i not in seen:
                seen.append(i)
        return seen


class Database(object):
    def __init__(self, name, instance_to_node=None, services=None):
        self.name = name
        self.instance_to_node = (
            dict(instance_to_node) if instance_to_node else {}
        )  # type: Dict[str, str]
        self.services = dict(services) if services else {}  # type: Dict[str, Service]

    def node_of(self, instance):
        return self.instance_to_node.get(instance)


# --------------------------------------------------------------------------
# Discovery
# --------------------------------------------------------------------------

def discover_database_names() -> List[str]:
    out = run_srvctl(["config", "database"])
    return [line.strip() for line in out.splitlines() if line.strip()]


def discover_instance_node_map(db: str) -> Dict[str, str]:
    """Map instance name -> node name for an admin-managed database."""
    mapping: Dict[str, str] = {}
    out = run_srvctl(["status", "database", "-db", db], check=False)
    pattern = re.compile(
        r"Instance\s+(\S+)\s+is\s+(?:running|not running)\s+on node\s+(\S+)"
    )
    for m in pattern.finditer(out):
        inst, node = m.groups()
        mapping[inst.rstrip(".,")] = node.rstrip(".,")

    if mapping:
        return mapping

    # Fallback: derive from `srvctl config database -db <db>`, which lists
    # instances and configured nodes in parallel, comma-separated lists
    # (order-aligned) on admin-managed databases.
    cfg = run_srvctl(["config", "database", "-db", db])
    insts = _split_list(_extract_field(cfg, "Database instances"))
    nodes = _split_list(_extract_field(cfg, "Configured nodes"))
    if insts and nodes and len(insts) == len(nodes):
        mapping = dict(zip(insts, nodes))
    return mapping


def discover_services_config(db: str) -> Dict[str, Dict[str, List[str]]]:
    out = run_srvctl(["config", "service", "-db", db], check=False)
    services: Dict[str, Dict[str, List[str]]] = {}
    if not out.strip():
        return services
    # Each service's config block starts with "Service name: <x>". Slice
    # the text on those boundaries by hand rather than re.split() on a
    # zero-width lookahead pattern: splitting on a pattern that can match
    # an empty string only works from Python 3.7 (bpo-32308) — on 3.6 it
    # raises "ValueError: split() requires a non-empty pattern match".
    starts = [m.start() for m in re.finditer(r"^Service name:\s*", out, re.MULTILINE)]
    blocks = [
        out[start: starts[i + 1] if i + 1 < len(starts) else len(out)]
        for i, start in enumerate(starts)
    ]
    for block in blocks:
        name = _extract_field(block, "Service name")
        if not name:
            continue
        services[name] = {
            "preferred": _split_list(_extract_field(block, "Preferred instances")),
            "available": _split_list(_extract_field(block, "Available instances")),
        }
    return services


def discover_services_status(db: str) -> Dict[str, List[str]]:
    out = run_srvctl(["status", "service", "-db", db], check=False)
    status: Dict[str, List[str]] = {}
    for line in out.splitlines():
        line = line.strip()
        m = re.match(r"Service\s+(\S+)\s+is running on instance\(s\)\s+(.+?)\.?$", line)
        if m:
            name, insts = m.groups()
            status[name] = _split_list(insts)
            continue
        m2 = re.match(r"Service\s+(\S+)\s+is not running\.?$", line)
        if m2:
            status[m2.group(1)] = []
    return status


def discover_all(database_filter: Optional[List[str]] = None) -> Dict[str, Database]:
    databases: Dict[str, Database] = {}
    for db_name in discover_database_names():
        if database_filter and db_name not in database_filter:
            continue
        inst_node = discover_instance_node_map(db_name)
        cfg = discover_services_config(db_name)
        stat = discover_services_status(db_name)

        services: Dict[str, Service] = {}
        for svc_name, c in cfg.items():
            services[svc_name] = Service(
                db=db_name,
                name=svc_name,
                preferred=c["preferred"],
                available=c["available"],
                running_instances=stat.get(svc_name, []),
            )
        databases[db_name] = Database(
            name=db_name, instance_to_node=inst_node, services=services
        )
    return databases


# --------------------------------------------------------------------------
# Actions (the things a plan is made of)
# --------------------------------------------------------------------------

class Action(object):
    def __init__(self, kind, db, service, args, reason="", warning=None):
        self.kind = kind  # "relocate" | "stop" | "start" | "modify_available"
        self.db = db
        self.service = service
        self.args = args  # type: Dict[str, object]
        self.reason = reason
        self.warning = warning

    def command(self):
        if self.kind == "relocate":
            return [
                "srvctl", "relocate", "service",
                "-db", self.db, "-service", self.service,
                "-oldinst", str(self.args["old_instance"]),
                "-newinst", str(self.args["new_instance"]),
                "-force",
            ]
        if self.kind == "stop":
            return [
                "srvctl", "stop", "service",
                "-db", self.db, "-service", self.service,
                "-instance", str(self.args["instance"]),
            ]
        if self.kind == "start":
            return [
                "srvctl", "start", "service",
                "-db", self.db, "-service", self.service,
                "-instance", str(self.args["instance"]),
            ]
        if self.kind == "modify_available":
            # `-modifyconfig` turns out to be real after all (unlike an
            # earlier version of this comment claimed, based on a fetched
            # doc page whose second half is machine-summarized, not
            # verbatim — that summary silently dropped the flag). Direct
            # evidence from two real srvctl runs on a live cluster, in
            # order:
            #   1. `-modifyconfig -available X` (no -preferred)
            #        -> PRKO-2001: Invalid command line syntax
            #   2. `-preferred X -available Y` (no -modifyconfig)
            #        -> PRKO-3145: Option '-preferred' requires
            #           '-modifyconfig' option to be specified
            # Together these say `-modifyconfig` is required whenever
            # `-preferred`/`-available` are used, and that `-preferred`
            # and `-available` are expected together. So: all three,
            # every time, with `-preferred` carrying its *unchanged*
            # value (never omitted — an accidental change to it would be
            # worse than a redundant flag).
            available = ",".join(self.args["available"])  # type: ignore[arg-type]
            preferred = ",".join(self.args["preferred"])  # type: ignore[arg-type]
            return [
                "srvctl", "modify", "service",
                "-db", self.db, "-service", self.service,
                "-modifyconfig",
                "-preferred", preferred, "-available", available,
            ]
        raise ValueError(f"unknown action kind: {self.kind}")

    def command_str(self) -> str:
        return " ".join(shlex.quote(x) for x in self.command())

    def to_dict(self) -> dict:
        return {
            "kind": self.kind, "db": self.db, "service": self.service,
            "args": self.args, "reason": self.reason, "warning": self.warning,
        }

    @staticmethod
    def from_dict(d: dict) -> "Action":
        return Action(
            kind=d["kind"], db=d["db"], service=d["service"], args=d["args"],
            reason=d.get("reason", ""), warning=d.get("warning"),
        )


# --------------------------------------------------------------------------
# Planner: drain a node
# --------------------------------------------------------------------------

def plan_drain(
    databases: Dict[str, Database],
    nodes,
    fallback_map=None,
) -> "tuple[list[Action], list[str], dict]":
    """Build the list of actions needed to move/stop everything running on
    `nodes` — one or more nodes being patched in the same batch. All of
    `nodes` are treated as unavailable together: a service only counts as
    "still covered" if it's running on an instance outside the *whole*
    batch, and a relocation target must be outside the whole batch too.

    `fallback_map` is an optional `{node: fallback_node}` dict. For a
    service that ends up with nowhere configured outside the batch, if its
    stranded instance's node has an entry in `fallback_map`, that
    fallback node's instance is temporarily added to the service's
    `available` list and used as the relocation target instead of just
    stopping the service. Different nodes in the same batch can have
    different fallbacks.

    Logic per service currently running on an instance located on one of
    `nodes`:
      1. If the service is ALSO running on an instance outside the whole
         batch already (e.g. a service configured on more nodes than are
         being drained together), just STOP it on the node being
         drained — traffic is already served elsewhere.
      2. Else, if the service has another configured (preferred or
         available) instance outside the batch that isn't currently
         running (and hasn't already been claimed as another stranded
         instance's target within this same plan), RELOCATE to it.
      3. Else, if the stranded instance's node has a usable fallback
         (see `fallback_map` above), MODIFY the service to temporarily
         add that node's instance as available, then RELOCATE to it. The
         change is recorded so `restore` can revert it later.
      4. Otherwise, there is truly nowhere to move it: it will be STOPPED
         and a warning is raised (this is a service outage).

    Returns `(actions, warnings, before_state)`. `before_state` is a
    `{db_name: {service_name: {"preferred": [...], "available": [...],
    "running": [...]}}}` snapshot of exactly what each *touched* service's
    config/status looked like right before this plan was built — this is
    what `restore` later reconciles live status back to (see
    `plan_restore`), independent of the specific actions generated here.
    """
    node_list = [nodes] if isinstance(nodes, str) else list(nodes)
    nodes_set = set(node_list)
    fallback_map = fallback_map or {}
    batch_label = ", ".join(sorted(nodes_set))

    actions: List[Action] = []
    warnings: List[str] = []
    before_state: Dict[str, Dict[str, dict]] = {}

    for db in databases.values():
        # This db's instance for each fallback node named in fallback_map
        # (only nodes that are actually part of *this* database's cluster
        # have an entry here).
        fallback_instances = {}
        for n, fb_node in fallback_map.items():
            if not fb_node:
                continue
            inst = next(
                (i for i, nn in db.instance_to_node.items() if nn == fb_node), None
            )
            if inst:
                fallback_instances[n] = inst

        for svc in db.services.values():
            drained_running = [
                i for i in svc.running_instances if db.node_of(i) in nodes_set
            ]
            if not drained_running:
                continue

            # Record this service's state as it was right before any
            # action below is computed — this is the restore target,
            # independent of whichever specific actions we're about to
            # generate (see plan_restore()).
            before_state.setdefault(db.name, {})[svc.name] = {
                "preferred": svc.preferred[:],
                "available": svc.available[:],
                "running": svc.running_instances[:],
            }

            # Instances already claimed as a relocation target for THIS
            # service within this same plan, so two different stranded
            # instances of the same service (e.g. one on each of two
            # nodes in the same batch) never get pointed at the same
            # target.
            claimed = set()

            for inst in drained_running:
                inst_node = db.node_of(inst)
                other_running = [
                    i for i in svc.running_instances if db.node_of(i) not in nodes_set
                ]
                if other_running:
                    actions.append(Action(
                        "stop", db.name, svc.name, {"instance": inst},
                        reason=(
                            f"{svc.name} is already running on {', '.join(other_running)} "
                            f"(outside this batch); stopping the instance on {inst_node}"
                        ),
                    ))
                    continue

                configured_elsewhere = [
                    i for i in svc.all_configured_instances()
                    if db.node_of(i) not in nodes_set
                    and i not in svc.running_instances
                    and i not in claimed
                ]
                if configured_elsewhere:
                    target = configured_elsewhere[0]
                    claimed.add(target)
                    actions.append(Action(
                        "relocate", db.name, svc.name,
                        {"old_instance": inst, "new_instance": target},
                        reason=f"Relocating {svc.name} from {inst_node} to configured "
                               f"instance {target} on {db.node_of(target)}",
                    ))
                    continue

                fallback_instance = fallback_instances.get(inst_node)
                if (
                    fallback_instance
                    and fallback_instance not in svc.running_instances
                    and fallback_instance not in claimed
                    and db.node_of(fallback_instance) not in nodes_set
                ):
                    claimed.add(fallback_instance)
                    fb_node_name = fallback_map.get(inst_node)
                    new_available = svc.available[:]
                    if fallback_instance not in new_available:
                        new_available.append(fallback_instance)
                    actions.append(Action(
                        "modify_available", db.name, svc.name,
                        {
                            "available": new_available,
                            "previous_available": svc.available[:],
                            "preferred": svc.preferred[:],
                        },
                        reason=(
                            f"{svc.name} has no instance configured off the drained "
                            f"batch ({batch_label}); temporarily adding "
                            f"{fallback_instance} on {fb_node_name} as available "
                            f"(fallback for {inst_node})"
                        ),
                    ))
                    actions.append(Action(
                        "relocate", db.name, svc.name,
                        {"old_instance": inst, "new_instance": fallback_instance},
                        reason=f"Relocating {svc.name} from {inst_node} to "
                               f"{fallback_instance} on {fb_node_name}",
                    ))
                    continue

                warning = (
                    f"[OUTAGE] {db.name}/{svc.name} has no instance configured off "
                    f"the drained batch ({batch_label}) and no usable fallback for "
                    f"{inst_node}; it will be STOPPED with no replacement instance."
                )
                warnings.append(warning)
                actions.append(Action(
                    "stop", db.name, svc.name, {"instance": inst},
                    reason=f"No relocation target available off the drained batch "
                           f"(instance {inst} on {inst_node})",
                    warning=warning,
                ))

    return actions, warnings, before_state


# --------------------------------------------------------------------------
# Snapshot store (for restore)
# --------------------------------------------------------------------------

class SnapshotStore:
    def __init__(self, state_dir: Path):
        self.state_dir = state_dir
        self.state_dir.mkdir(parents=True, exist_ok=True)

    def save(self, nodes, actions: List[Action], warnings: List[str],
             before_state: dict) -> Path:
        node_list = sorted([nodes] if isinstance(nodes, str) else list(nodes))
        ts = datetime.now().strftime("%Y%m%dT%H%M%S")
        label = "+".join(node_list)
        path = self.state_dir / f"drain_{label}_{ts}.json"
        payload = {
            "nodes": node_list,
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "actions": [a.to_dict() for a in actions],
            "warnings": warnings,
            # Pre-drain {db: {service: {preferred, available, running}}} —
            # what `restore` reconciles live status back to. See
            # plan_restore().
            "before": before_state,
        }
        path.write_text(json.dumps(payload, indent=2))
        return path

    def latest_for_node(self, node: Optional[str]) -> Optional[Path]:
        """Most recent snapshot whose drained batch includes `node` (the
        batch may have covered other nodes too), or the most recent
        snapshot overall if `node` is None. Checked against each
        snapshot's own "nodes" list rather than the filename, so it
        doesn't matter how the batch was ordered or joined there."""
        candidates = sorted(self.state_dir.glob("drain_*.json"))
        if not node:
            return candidates[-1] if candidates else None
        matches = []
        for p in candidates:
            try:
                payload = json.loads(p.read_text())
            except (ValueError, OSError):
                continue
            if node in payload.get("nodes", []):
                matches.append(p)
        return matches[-1] if matches else None

    @staticmethod
    def load(path: Path) -> dict:
        return json.loads(path.read_text())


def plan_restore(
    snapshot: dict, databases: Dict[str, Database]
) -> "tuple[list[Action], list[str]]":
    """Build the actions needed to bring `databases` — CURRENT, freshly
    discovered live state — back to what `snapshot["before"]` recorded for
    each service right before that drain ran.

    This diffs live status against the recorded target instead of
    replaying the drain's own action list inverted-and-reversed, so it
    stays correct no matter what has happened to these services since the
    snapshot was taken — including other drain/restore cycles run on them
    in between. For example: drain node1 (service relocates to node2),
    then separately drain node2 (service relocates back to node1), then
    restore the *first* (node1) snapshot — a blind inversion would try to
    relocate the service onto node1's instance, which is already running,
    and fail with something like "already running on instance"; this
    instead sees the live instance already matches the recorded target and
    does nothing for it. Restoring an old snapshot, or the same snapshot
    twice, is safe either way.

    Returns `(actions, notes)`. `notes` lists services that needed no
    action because live state already matched the recorded target, or
    that weren't found in the current inventory at all (e.g. dropped
    since the drain).
    """
    before = snapshot.get("before")
    if before is None:
        raise SrvctlError(
            "This snapshot has no recorded pre-drain state (\"before\"); "
            "it was written by an older version of crs_svc_helper.py "
            "that can't be reconciled against current status. Re-run "
            "`drain-node` with this version to create a new snapshot."
        )

    actions: List[Action] = []
    notes: List[str] = []

    for db_name, services in before.items():
        db = databases.get(db_name)
        if db is None:
            notes.append(f"{db_name}: not found in current inventory, skipped.")
            continue
        for svc_name, target in services.items():
            svc = db.services.get(svc_name)
            if svc is None:
                notes.append(f"{db_name}/{svc_name}: not found in current inventory, skipped.")
                continue

            target_preferred = list(target.get("preferred", []))
            target_available = list(target.get("available", []))
            target_running = set(target.get("running", []))
            actual_running = set(svc.running_instances)

            to_start = sorted(target_running - actual_running)
            to_stop = sorted(actual_running - target_running)

            # Pair leftover stops with leftover starts as relocates (more
            # graceful than a bare stop+start) where a same-service swap
            # is genuinely happening; anything left over after pairing is
            # a plain stop (running but shouldn't be) or start (should be
            # running but isn't and nothing needs to make room for it).
            n = min(len(to_start), len(to_stop))
            for old_inst, new_inst in zip(to_stop[:n], to_start[:n]):
                actions.append(Action(
                    "relocate", db_name, svc_name,
                    {"old_instance": old_inst, "new_instance": new_inst},
                    reason=f"Restore: relocating {svc_name} back to {new_inst} "
                           f"(was running there before the drain)",
                ))
            for inst in to_stop[n:]:
                actions.append(Action(
                    "stop", db_name, svc_name, {"instance": inst},
                    reason=f"Restore: stopping {inst} "
                           f"(not part of {svc_name}'s pre-drain running set)",
                ))
            for inst in to_start[n:]:
                actions.append(Action(
                    "start", db_name, svc_name, {"instance": inst},
                    reason=f"Restore: starting {inst} (was running before the drain)",
                ))

            config_changed = (
                sorted(svc.available) != sorted(target_available)
                or sorted(svc.preferred) != sorted(target_preferred)
            )
            if config_changed:
                # Comes after the relocate/stop/start actions above, so a
                # temporarily-added fallback instance is relocated away
                # from before it's removed from `available` — same
                # ordering as the original drain, reversed.
                actions.append(Action(
                    "modify_available", db_name, svc_name,
                    {"available": target_available, "preferred": target_preferred},
                    reason="Restore: reverting 'available instances' to its original list",
                ))

            if not to_start and not to_stop and not config_changed:
                notes.append(
                    f"{db_name}/{svc_name}: already matches its pre-drain "
                    f"state, nothing to do."
                )

    return actions, notes


# --------------------------------------------------------------------------
# Rendering
# --------------------------------------------------------------------------

def render_inventory(databases: Dict[str, Database]) -> str:
    """One row per database/service: DATABASE, SERVICE, PREFERRED,
    AVAILABLE, RUNNING ON. Sized for clusters with dozens of databases and
    a handful of services each, where the old per-database block layout
    got too long to scan."""
    headers = ["DATABASE", "SERVICE", "PREFERRED", "AVAILABLE", "RUNNING ON"]
    rows: List[List[str]] = []

    for db in sorted(databases.values(), key=lambda d: d.name):
        if not db.services:
            rows.append([db.name, "-", "-", "-", "(no services registered)"])
            continue
        for svc in sorted(db.services.values(), key=lambda s: s.name):
            preferred = ", ".join(svc.preferred) or "-"
            available = ", ".join(svc.available) or "-"
            running = ", ".join(svc.running_instances) or "STOPPED"
            rows.append([db.name, svc.name, preferred, available, running])

    if not rows:
        return "No databases found.\n"

    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))

    def fmt_row(cells: List[str]) -> str:
        return "  ".join(cell.ljust(widths[i]) for i, cell in enumerate(cells))

    lines = [fmt_row(headers), fmt_row(["-" * w for w in widths])]
    lines.extend(fmt_row(row) for row in rows)
    lines.append("")
    n_dbs = len(databases)
    lines.append(f"{len(rows)} service row(s) across {n_dbs} database(s).")
    return "\n".join(lines) + "\n"


def render_plan(actions: List[Action], warnings: List[str]) -> str:
    lines = []
    if not actions:
        lines.append("Nothing to do — no matching services found.")
        return "\n".join(lines)
    for i, a in enumerate(actions, 1):
        marker = " !! " if a.warning else "    "
        lines.append(f"{i:>2}.{marker}[{a.kind:<15}] {a.db}/{a.service} — {a.reason}")
        lines.append(f"       $ {a.command_str()}")
    if warnings:
        lines.append("")
        lines.append("WARNINGS:")
        for w in warnings:
            lines.append(f"  - {w}")
    return "\n".join(lines)


def render_commands_only(actions: List[Action]) -> str:
    lines = ["#!/usr/bin/env bash", "set -euo pipefail", ""]
    for a in actions:
        lines.append(f"# {a.reason}")
        if a.warning:
            lines.append(f"# WARNING: {a.warning}")
        lines.append(a.command_str())
        lines.append("")
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Execution
# --------------------------------------------------------------------------

def execute_actions(actions: List[Action]) -> List[dict]:
    """Run actions in the background, grouped by (db, service) so actions
    that touch the same service run in the required order, while different
    services run concurrently. Returns a list of result dicts."""
    groups: Dict[tuple, List[Action]] = {}
    for a in actions:
        groups.setdefault((a.db, a.service), []).append(a)

    def run_group(group_actions: List[Action]) -> List[dict]:
        results = []
        for a in group_actions:
            start = time.time()
            proc = subprocess.run(
                a.command(), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                universal_newlines=True,
            )
            results.append({
                "action": a.to_dict(),
                "command": a.command_str(),
                "returncode": proc.returncode,
                "stdout": proc.stdout.strip(),
                "stderr": proc.stderr.strip(),
                "seconds": round(time.time() - start, 1),
            })
            if proc.returncode != 0:
                # Stop this group's remaining actions (e.g. don't try to
                # relocate onto an instance whose "available" modification
                # just failed), but let other groups continue.
                break
        return results

    all_results: List[dict] = []
    with ThreadPoolExecutor(max_workers=max(1, len(groups))) as pool:
        futures = {pool.submit(run_group, acts): key for key, acts in groups.items()}
        for fut in as_completed(futures):
            all_results.extend(fut.result())
    return all_results


def render_execution_results(results: List[dict]) -> str:
    lines = []
    for r in results:
        ok = "OK  " if r["returncode"] == 0 else "FAIL"
        lines.append(f"[{ok}] ({r['seconds']}s) $ {r['command']}")
        if r["returncode"] != 0:
            lines.append(f"       {r['stderr'] or r['stdout']}")
    return "\n".join(lines)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def _confirm(prompt: str) -> bool:
    try:
        answer = input(f"{prompt} [y/N]: ").strip().lower()
    except EOFError:
        return False
    return answer in ("y", "yes")


def _parse_node_entry(s):
    """argparse `type=` for --node entries: either a bare NODE, or
    NODE=FALLBACK to give that node its own fallback inline. Returns
    (node, fallback_or_None)."""
    if "=" in s:
        node, fb = s.split("=", 1)
        node, fb = node.strip(), fb.strip()
        if not node or not fb:
            raise argparse.ArgumentTypeError(
                f"{s!r} is not in NODE=FALLBACK form (e.g. node1=node2)"
            )
        return (node, fb)
    node = s.strip()
    if not node:
        raise argparse.ArgumentTypeError(f"{s!r} is not a valid node name")
    return (node, None)


def cmd_discover(args):
    databases = discover_all(args.databases)
    sys.stdout.write(render_inventory(databases))


def _build_fallback_map(node_entries, fallback_node):
    """Combine each --node entry's own inline NODE=FALLBACK (if given)
    with --fallback-node as the default for any node that didn't specify
    one, into one {node: fallback_node} dict."""
    fallback_map = {}
    if fallback_node:
        for n, _fb in node_entries:
            fallback_map[n] = fallback_node
    for n, fb in node_entries:
        if fb:
            fallback_map[n] = fb
    return fallback_map


def cmd_drain_node(args):
    databases = discover_all(args.databases)
    nodes = [n for n, _fb in args.node]
    fallback_map = _build_fallback_map(args.node, args.fallback_node)
    actions, warnings, before_state = plan_drain(databases, nodes, fallback_map=fallback_map)

    nodes_label = ", ".join(nodes)
    store = SnapshotStore(Path(args.state_dir))
    snapshot_path = store.save(nodes, actions, warnings, before_state)

    if not actions:
        print(f"Nothing running on node(s) {nodes_label} for the discovered services.")
        print(f"(Snapshot saved anyway: {snapshot_path})")
        return

    if args.mode == "generate":
        script_path = snapshot_path.with_suffix(".sh")
        script_path.write_text(render_commands_only(actions))
        os.chmod(script_path, 0o750)
        print(f"# Plan to drain node(s): {nodes_label}")
        print(render_plan(actions, warnings))
        print()
        print(f"Commands written to: {script_path}")
        print(f"Snapshot (needed for `restore`) saved to: {snapshot_path}")
        return

    # execute mode
    print(f"Plan to drain node(s): {nodes_label}")
    print(render_plan(actions, warnings))
    print()
    print(f"Snapshot saved to: {snapshot_path}")
    if warnings:
        print()
        print(f"** {len(warnings)} action(s) above will cause a service OUTAGE. **")
    if not _confirm("Proceed with executing these commands now?"):
        print("Aborted. No commands were run. You can still run them manually from "
              "the snapshot, or re-run with --mode generate to get a script.")
        return

    results = execute_actions(actions)
    print()
    print("Execution results:")
    print(render_execution_results(results))

    print()
    print("Final status:")
    dbs_touched = sorted({a.db for a in actions})
    final = discover_all(dbs_touched)
    print(render_inventory(final))


def _print_restore_notes(notes):
    if not notes:
        return
    print()
    print("Already OK (no action needed):")
    for note in notes:
        print(f"  - {note}")


def cmd_restore(args):
    store = SnapshotStore(Path(args.state_dir))
    if args.snapshot:
        snapshot_path = Path(args.snapshot)
    else:
        snapshot_path = store.latest_for_node(args.node)
    if not snapshot_path or not snapshot_path.exists():
        print("No snapshot found. Pass --snapshot <file>, or run `drain-node` first.",
              file=sys.stderr)
        sys.exit(1)

    snapshot = SnapshotStore.load(snapshot_path)
    dbs_touched = sorted(snapshot.get("before", {}).keys())
    if not dbs_touched:
        print(f"Nothing to restore from {snapshot_path} (no recorded state).")
        return

    # Restore reconciles against CURRENT live status, discovered fresh
    # here — not against whatever the drain's own commands assumed —
    # so it stays correct even if other drain/restore cycles have
    # happened to these services since this snapshot was taken.
    databases = discover_all(dbs_touched)
    actions, notes = plan_restore(snapshot, databases)

    if not actions:
        print(f"Nothing to restore from {snapshot_path} — current status "
              f"already matches the pre-drain state.")
        for note in notes:
            print(f"  - {note}")
        return

    if args.mode == "generate":
        script_path = snapshot_path.with_name(snapshot_path.stem + "_restore.sh")
        script_path.write_text(render_commands_only(actions))
        os.chmod(script_path, 0o750)
        print(f"# Plan to restore state captured in: {snapshot_path}")
        print(render_plan(actions, []))
        _print_restore_notes(notes)
        print()
        print(f"Commands written to: {script_path}")
        return

    print(f"Plan to restore state captured in: {snapshot_path}")
    print(f"(originally drained node(s): {', '.join(snapshot['nodes'])}, "
          f"at {snapshot['created_at']})")
    print(render_plan(actions, []))
    _print_restore_notes(notes)
    print()
    if not _confirm("Proceed with executing these commands now?"):
        print("Aborted. No commands were run.")
        return

    results = execute_actions(actions)
    print()
    print("Execution results:")
    print(render_execution_results(results))

    print()
    print("Final status:")
    dbs_touched = sorted({a.db for a in actions})
    final = discover_all(dbs_touched)
    print(render_inventory(final))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="crs_svc_helper.py",
        description="Discover Oracle Clusterware services and generate/execute "
                     "srvctl commands to drain or restore a node's services.",
    )
    p.add_argument(
        "--state-dir", default=str(Path.home() / ".crs_svc_helper" / "state"),
        help="Directory to store/read drain snapshots (default: ~/.crs_svc_helper/state)",
    )

    # `required=True` on add_subparsers() needs Python 3.7+; enforced by
    # hand in main() instead so this runs on 3.6 too.
    sub = p.add_subparsers(dest="command")

    p_disc = sub.add_parser("discover", help="Print the current inventory: databases, "
                                               "instances/nodes, services, and status.")
    p_disc.add_argument("--databases", nargs="+", default=None,
                         help="Limit to these database unique names (default: all).")
    p_disc.set_defaults(func=cmd_discover)

    p_drain = sub.add_parser(
        "drain-node",
        help="Move/stop services running on one or more nodes (a patching batch).",
    )
    p_drain.add_argument(
        "--node", "--nodes", dest="node", nargs="+", required=True,
        metavar="NODE[=FALLBACK]", type=_parse_node_entry,
        help="Node(s) to drain, space-separated (e.g. --node node1 node3 node5 "
             "to patch several nodes in the same batch). Give a node its own "
             "fallback inline as NODE=FALLBACK (e.g. --node node1=node2 "
             "node3=node4 node5=node6) — used if that node ends up with a "
             "service that has nowhere else configured to go; --fallback-node "
             "sets a default for any node here that doesn't specify one. All "
             "nodes given are treated as unavailable together when deciding "
             "where a service can go.",
    )
    p_drain.add_argument("--databases", nargs="+", default=None,
                          help="Limit to these database unique names (default: all).")
    p_drain.add_argument(
        "--fallback-node", default=None,
        help="Default fallback node for any --node entry that doesn't specify "
             "its own NODE=FALLBACK. If a service has no instance configured "
             "off the drained node(s), the fallback node's instance is "
             "temporarily added as 'available' and relocated to instead of "
             "stopping the service. The config change is reverted by "
             "`restore`.",
    )
    p_drain.add_argument("--mode", choices=["generate", "execute"], default="generate",
                          help="generate: print/save commands only (default). "
                               "execute: show plan, confirm, run, print final status.")
    p_drain.set_defaults(func=cmd_drain_node)

    p_restore = sub.add_parser(
        "restore",
        help="Bring a drained node's services back, reconciled against current status.",
    )
    p_restore.add_argument("--node", default=None,
                            help="Restore the most recent snapshot covering this node "
                                 "(default: most recent snapshot overall).")
    p_restore.add_argument("--snapshot", default=None,
                            help="Explicit snapshot JSON file to restore from "
                                 "(overrides --node lookup). Works from any snapshot "
                                 "regardless of what's happened to these services "
                                 "since it was taken — restore diffs live status "
                                 "against the snapshot's recorded target state.")
    p_restore.add_argument("--mode", choices=["generate", "execute"], default="generate",
                            help="generate: print/save commands only (default). "
                                 "execute: show plan, confirm, run, print final status.")
    p_restore.set_defaults(func=cmd_restore)

    return p


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        parser.print_usage(sys.stderr)
        parser.exit(2, "{}: error: a command is required "
                        "(discover, drain-node, restore)\n".format(parser.prog))
    try:
        args.func(args)
    except SrvctlError as e:
        print(f"error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
