# mcsqlkit

A collection of SQL*Plus / SQLcl scripts for Oracle Database performance analysis and day-to-day DBA work: AWR and Statspack history, SQL tuning, execution plans, SQL Plan Management, sessions and locks, segments, space, In-Memory, Exadata, Data Guard and RMAN.

Author: **Maicon Carneiro** ([dibiei.blog](https://dibiei.blog))

## Getting started

```bash
export ORACLE_PATH=/path/to/mcsqlkit
sqlplus / as sysdba        # or: sql user/password@service
```

```sql
SQL> @login
```

`login.sql` sets the SQL*Plus environment and the substitution variables used by most scripts (`_DBID`, `_CON_DBID`, `_ORA_VERSION`, `_REPO_TYPE`, ...). Run it first in every session. If `ORACLE_PATH` points to this folder, SQL*Plus runs it automatically.

### AWR or Statspack

Many reports exist in two versions: `awr/awr-<name>.sql` (AWR, needs the Diagnostics Pack) and `sp/sp-<name>.sql` (Statspack). `login.sql` picks the repository automatically: `awr` on Enterprise Edition with `control_management_pack_access` set to `DIAGNOSTIC...`, otherwise `sp`. Run the short wrapper name (for example `@hs`, `@topcpu` or `@dbtime`) and it calls the right version. `@use_awr` forces AWR.

### Conventions

- `INST_ID`: an instance number, or `0` for all instances (cluster-wide).
- `DAYS` / `HOURS`: how far back to look from now.
- `BEGIN_SNAP` / `END_SNAP`: snapshot ids. Use `@snaps` or `@snaps2` to find them.
- Snapshot times are taken from `END_INTERVAL_TIME`. `BEGIN_INTERVAL_TIME` is shown only when a report lists both the begin and the end of the same snapshot.
- Every script starts with a header that has its description, syntax, parameters and an example.

---

## AWR / Statspack wrappers

These call `awr/awr-<name>` or `sp/sp-<name>` according to `_REPO_TYPE`.

| Script | Description | Syntax | Example |
|---|---|---|---|
| `snaps.sql` | Day x hour matrix with the first snapshot id of each hour. | `@snaps <DAYS>` | `@snaps 7` |
| `snaps2.sql` | List of snapshot ids with their times (AWR: days, Statspack: hours). | `@snaps2 <PERIOD>` | `@snaps2 1` |
| `dbtime.sql` | Day x hour matrix of DB Time (minutes). | `@dbtime <DAYS> <INST_ID>` | `@dbtime 30 0` |
| `cputime.sql` | Day x hour matrix of DB CPU time (minutes). | `@cputime <DAYS> <INST_ID>` | `@cputime 30 0` |
| `topcpu.sql` | TOP 20 SQL by CPU time between two snapshots. | `@topcpu <BEGIN_SNAP> <END_SNAP> <INST_ID>` | `@topcpu 1200 1210 0` |
| `topelap.sql` | TOP 20 SQL by elapsed time between two snapshots. | `@topelap <BEGIN_SNAP> <END_SNAP> <INST_ID>` | `@topelap 1200 1210 0` |
| `topreads.sql` | TOP 20 SQL by physical reads between two snapshots. | `@topreads <BEGIN_SNAP> <END_SNAP> <INST_ID>` | `@topreads 1200 1210 0` |
| `topevent.sql` | TOP 20 foreground wait events (plus DB CPU) between two snapshots. | `@topevent <BEGIN_SNAP> <END_SNAP> <INST_ID>` | `@topevent 1200 1210 0` |
| `hs.sql` | SQL_ID history per day: executions and averages per execution. | `@hs <SQL_ID> <DAYS> <INST_ID>` | `@hs c3bpu9sapxhpw 30 0` |
| `hsa.sql` | SQL_ID history per snapshot. | `@hsa <SQL_ID> <DAYS> <INST_ID>` | `@hsa c3bpu9sapxhpw 2 0` |
| `hsp.sql` | SQL_ID history per day and plan hash value (AWR only). | `@hsp <SQL_ID> <DAYS> <INST_ID>` | `@hsp c3bpu9sapxhpw 30 0` |
| `execs.sql` | Day x hour matrix of executions of a SQL_ID. | `@execs <SQL_ID> <DAYS> <INST_ID>` | `@execs c3bpu9sapxhpw 10 0` |
| `he.sql` | Wait event history per day (waits, avg/min/max wait). | `@he "<EVENT_NAME>" <DAYS> <INST_ID>` | `@he "log file sync" 7 0` |
| `hea.sql` | Wait event history per snapshot for the last N hours. | `@hea "<EVENT_NAME>" <HOURS> <INST_ID>` | `@hea "log file sync" 12 0` |
| `waits.sql` | Day x hour matrix of the wait count of a wait event. | `@waits "<EVENT_NAME>" <DAYS> <INST_ID>` | `@waits "log file sync" 7 0` |
| `sysstat-d.sql` | Daily history of a SYSSTAT statistic (total, per second, per transaction). | `@sysstat-d "<STAT_NAME>" <DAYS> <INST_ID>` | `@sysstat-d "user commits" 7 0` |
| `sysstat-s.sql` | Per-snapshot history of a SYSSTAT statistic for the last N hours. | `@sysstat-s "<STAT_NAME>" <HOURS> <INST_ID>` | `@sysstat-s "physical read total bytes" 6 1` |
| `sysstat-s2.sql` | Per-snapshot history of a SYSSTAT statistic between two snapshots. | `@sysstat-s2 "<STAT_NAME>" <BEGIN_SNAP> <END_SNAP> <INST_ID>` | `@sysstat-s2 "physical read total bytes" 774 776 0` |
| `sysstat-x.sql` | Day x hour matrix with the hourly total of a SYSSTAT statistic. | `@sysstat-x "<STAT_NAME>" <DAYS> <INST_ID>` | `@sysstat-x "physical read total bytes" 7 0` |
| `sysstat-x2.sql` | Day x hour matrix with the per-second rate of a SYSSTAT statistic. | `@sysstat-x2 "<STAT_NAME>" <DAYS> <INST_ID>` | `@sysstat-x2 "redo size" 7 0` |
| `topseg.sql` | Menu of the Top Segments scripts. | `@topseg` | `@topseg` |
| `use_awr.sql` | Forces the wrappers to use the AWR versions. | `@use_awr` | `@use_awr` |

## AWR

Each `awr/awr-<name>.sql` wrapped above can also be run directly with the same syntax (for example `@awr/awr-hs c3bpu9sapxhpw 30 0`). Other AWR scripts:

| Script | Description | Syntax | Example |
|---|---|---|---|
| `awr/awr-snaps2.sql` | List of AWR snapshots with begin and end interval time. | `@awr/awr-snaps2 <DAYS>` | `@awr/awr-snaps2 2` |
| `awrconfig.sql` | AWR settings (snapshot interval, retention, TOPNSQL) for non-CDB and CDB/PDB. | `@awrconfig` | `@awrconfig` |
| `create_snap.sql` | Creates a manual AWR snapshot. | `@create_snap` | `@create_snap` |
| `getawr.sql` | Interactive AWR HTML report generated on the client side (RAC Global supported). | `@getawr` | `@getawr` |
| `getawr2.sql` | Non-interactive AWR HTML report for a snapshot range, per instance or Global. | `@getawr2 <BEGIN_SNAP> <END_SNAP> <INST_ID>` | `@getawr2 104782 104786 0` |
| `getawr22.sql` | AWR HTML report for a single snapshot interval (END_SNAP-1 to END_SNAP). | `@getawr22 <END_SNAP> <INST_ID>` | `@getawr22 104786 0` |
| `getsqlrpt.sql` | AWR SQL report (HTML) for a SQL_ID between two snapshots. | `@getsqlrpt <BEGIN_SNAP> <END_SNAP> <SQL_ID>` | `@getsqlrpt 104782 104786 c3bpu9sapxhpw` |
| `hs2.sql` | SQL_ID history per day from AWR plus current GV$SQL totals. | `@hs2 <SQL_ID> <DAYS> <INST_ID>` | `@hs2 29qp10usqkqh0 30 0` |
| `hsi.sql` | SQL_ID history per snapshot, instance and plan hash value. | `@hsi <SQL_ID> <DAYS> <INST_ID>` | `@hsi c3bpu9sapxhpw 2 0` |
| `hss.sql` | Summary per plan hash value of a SQL_ID over the whole AWR retention. | `@hss <SQL_ID>` | `@hss c3bpu9sapxhpw` |
| `awr/awr-hsp2.sql` | SQL_ID history per day and plan with Exadata offload metrics (% IO saved), plus a per-snapshot listing. | `@awr/awr-hsp2 <SQL_ID> <DAYS> <INST_ID>` | `@awr/awr-hsp2 dscrhpdxkfj5c 30 0` |
| `hsp_io.sql` | Daily IO metrics per execution of a SQL_ID (reads, IO wait, offload, interconnect). | `@hsp_io <SQL_ID> <DAYS> <INST_ID>` | `@hsp_io c3bpu9sapxhpw 30 0` |
| `ch3.sql` | Per-snapshot history of a SQL_ID with plan, avg time, rows and the TOP 5 ASH events. | `@ch3 <SQL_ID> <DAYS>` | `@ch3 7h35uxf5uhmm1 7` |
| `elap.sql` | Day x hour matrix of the avg elapsed time per execution of a SQL_ID. | `@elap <SQL_ID> <DAYS> <INST_ID> <UNIT>` | `@elap c3bpu9sapxhpw 10 1 ms` |
| `elapms.sql` / `elapsec.sql` / `elapmin.sql` | Shortcuts for `elap.sql` in ms, seconds or minutes. | `@elapsec <SQL_ID> <DAYS> <INST_ID>` | `@elapsec c3bpu9sapxhpw 10 0` |
| `awr/awr-execs2.sql` | Older variant of the execution matrix (values in thousands). | `@awr/awr-execs2 <SQL_ID> <DAYS> <INST_ID>` | `@awr/awr-execs2 c3bpu9sapxhpw 10 1` |
| `dif_awr.sql` | Compares the best avg elapsed time per SQL/plan since a date with earlier AWR history (new, better or worse). | `@dif_awr <YYYY-MM-DD>` | `@dif_awr 2024-10-01` |
| `iops.sql` | Daily physical IOPS and MBPS (read, write, total) from the sysmetric summary. | `@iops <DAYS> <INST_ID>` | `@iops 7 0` |
| `iops2.sql` | Physical IOPS and MBPS per snapshot for the last N hours. | `@iops2 <HOURS> <INST_ID>` | `@iops2 6 0` |
| `maxiops.sql` | Top 30 snapshots by IOPS and by throughput (MBPS). | `@maxiops <DAYS>` | `@maxiops 30` |
| `load.sql` / `hl.sql` | Day x hour matrix of the OS load average (DBA_HIST_OSSTAT). | `@load <DAYS> <INST_ID>` | `@load 7 1` |
| `loadavg.sql` | OS load average per snapshot, one column per node. | `@loadavg <DAYS>` | `@loadavg 2` |
| `osstat.sql` | Day x hour matrix of an OS statistic, asking for the aggregation type. | `@osstat <STAT_NAME> <DAYS> <INST_ID>` | `@osstat SYS_TIME 30 1` |
| `pgawa.sql` | Day x hour matrix of PGA workarea executions (optimal, one-pass, multi-pass, total). | `@pgawa <DAYS> <INST_ID> <TYPE>` | `@pgawa 7 0 2` |
| `waitavg.sql` | Day x hour matrix of the average wait time (ms) of a wait event. | `@waitavg "<EVENT_NAME>" <DAYS> <INST_ID>` | `@waitavg "db file sequential read" 7 0` |
| `waits2.sql` / `waits3.sql` | Day x hour matrix of the wait count of a wait event (waits3 shows values over 1M as M). | `@waits2 "<EVENT_NAME>" <DAYS> <INST_ID>` | `@waits2 "log file sync" 7 0` |
| `hist_param.sql` | History of value changes of an initialization parameter. | `@hist_param <PARAMETER_NAME>` | `@hist_param optimizer_adaptive_plans` |

## Statspack

Each `sp/sp-<name>.sql` is the Statspack version of the matching AWR report and uses the same syntax (for example `@sp/sp-topcpu 1200 1210 0`). Statspack-only extras:

| Script | Description | Syntax | Example |
|---|---|---|---|
| `sp/sp-topgets.sql` | TOP 20 SQL by buffer gets between two Statspack snapshots. | `@sp/sp-topgets <BEGIN_SNAP> <END_SNAP> <INST_ID>` | `@sp/sp-topgets 1200 1210 0` |
| `sp/sp-topapp.sql` | TOP 20 SQL by application wait time between two Statspack snapshots. | `@sp/sp-topapp <BEGIN_SNAP> <END_SNAP> <INST_ID>` | `@sp/sp-topapp 1200 1210 0` |
| `sp/sp-hsa.sql` | Per-snapshot history of a SQL_ID for the last N hours. | `@sp/sp-hsa <SQL_ID> <HOURS> <INST_ID>` | `@sp/sp-hsa 29qp10usqkqh0 24 0` |

## Segments

| Script | Description | Syntax | Example |
|---|---|---|---|
| `topsegall.sql` | Runs every Top Segments report between two snapshots. | `@topsegall <BEGIN_SNAP> <END_SNAP>` | `@topsegall 1200 1210` |
| `topseglr.sql` / `topsegpr.sql` / `topsegpw.sql` | TOP 5 segments by logical reads / physical reads / physical writes. | `@topseglr <BEGIN_SNAP> <END_SNAP>` | `@topseglr 1200 1210` |
| `topsegprr.sql` / `topsegpwr.sql` / `topsegdpr.sql` / `topsegdpw.sql` | TOP 5 segments by read requests / write requests / direct reads / direct writes (AWR only). | `@topsegprr <BEGIN_SNAP> <END_SNAP>` | `@topsegprr 1200 1210` |
| `topsegbch.sql` / `topsegbusy.sql` / `topseglock.sql` / `topsegitl.sql` / `topsegscan.sql` | TOP 5 segments by block changes / buffer busy waits / row lock waits / ITL waits / table scans. | `@topsegbusy <BEGIN_SNAP> <END_SNAP>` | `@topsegbusy 1200 1210` |
| `hseg.sql` | Menu of the per-object segment history scripts. | `@hseg` | `@hseg` |
| `hseglr.sql`, `hsegpr.sql`, `hsegpw.sql`, `hsegprr.sql`, `hsegpwr.sql`, `hsegdpr.sql`, `hsegdpw.sql`, `hsegbch.sql`, `hsegbusy.sql`, `hseglock.sql`, `hsegitl.sql`, `hsegscan.sql` | Day x hour matrix of one segment statistic for an object, from AWR. | `@hseglr <OWNER> <OBJECT_NAME> <DAYS>` | `@hseglr SOE CUSTOMERS 30` |
| `part.sql` | Partition key and partitions of a table (high value, rows, stats). | `@part <TABLE_NAME>` | `@part SALES` |
| `tsize.sql` | Size of a table with its indexes and LOBs. | `@tsize <OWNER> <TABLE_NAME>` | `@tsize SOE ORDERS` |
| `size.sql` | Size of a segment by owner and segment type. | `@size <SEGMENT_NAME>` | `@size EMPLOYEES` |

## SQL tuning and execution plans

| Script | Description | Syntax | Example |
|---|---|---|---|
| `ds.sql` | GV$SQL statistics per execution of a SQL_ID (picks the ds_filter for the DB version). | `@ds <SQL_ID>` | `@ds 7h35uxf5uhmm1` |
| `dsa.sql` | GV$SQL statistics per plan, child and instance, with Smart Scan and % IO saved. | `@dsa <SQL_ID>` | `@dsa 7h35uxf5uhmm1` |
| `dsp.sql` / `dsi.sql` | GV$SQL statistics of a SQL_ID grouped by plan hash value / by instance. | `@dsp <SQL_ID>` | `@dsp c3bpu9sapxhpw` |
| `dsim.sql` | GV$SQL statistics per plan with In-Memory scan totals. | `@dsim <SQL_ID>` | `@dsim c3bpu9sapxhpw` |
| `ds_filter.sql` | GV$SQL statistics with any GROUP BY / WHERE / ORDER BY (19c+; `ds_filter11`, `ds_filter12` for older versions). | `@ds_filter <GROUP_BY> "<FILTER>" <ORDER_BY>` | `@ds_filter sql_id,plan_hash_value "module='New Orders'" 1,2` |
| `ch.sql` | Child cursors of a SQL_ID with profile, baseline, patch and bind flags. | `@ch <SQL_ID>` | `@ch 7h35uxf5uhmm1` |
| `chi.sql` | Child cursor details: optimizer mode and cost, non-default parameters, sharing reasons. | `@chi <SQL_ID>` | `@chi 7h35uxf5uhmm1` |
| `chp.sql` | Plan of a child cursor of the last SQL_ID used in `ch`/`ds`. | `@chp <CHILD_NUMBER>` | `@chp 0` |
| `p.sql` / `p1.sql` / `p2.sql` | Cursor plan (DISPLAY_CURSOR): full / ALL with outline and peeked binds / compact allstats. | `@p <SQL_ID> <CHILD_NUMBER>` | `@p c3bpu9sapxhpw 0` |
| `p9i.sql` | Plan tree from V$SQL_PLAN without DBMS_XPLAN. | `@p9i <SQL_ID> <CHILD_NUMBER>` | `@p9i c3bpu9sapxhpw 0` |
| `pall.sql` | Plan of every distinct plan hash value of a SQL_ID in GV$SQL. | `@pall <SQL_ID>` | `@pall c3bpu9sapxhpw` |
| `pw.sql` | AWR plan of a SQL_ID and plan hash value for the current container. | `@pw <SQL_ID> <PLAN_HASH_VALUE>` | `@pw a6gfw65g1ggum 837656283` |
| `pw2.sql` | AWR plan for a given CON_ID. | `@pw2 <SQL_ID> <PLAN_HASH_VALUE> <CON_ID>` | `@pw2 a6gfw65g1ggum 837656283 3` |
| `pw3.sql` / `pw11.sql` | AWR plan via DISPLAY_AWR (with +REMOTE / for older releases). | `@pw3 <SQL_ID> <PLAN_HASH_VALUE>` | `@pw3 a6gfw65g1ggum 837656283` |
| `pw_notes.sql` | Shows whether each AWR plan of a SQL_ID is adaptive. | `@pw_notes <SQL_ID>` | `@pw_notes a6gfw65g1ggum` |
| `hh1.sql` | All plan hash values of a SQL_ID in AWR, with cost, first and last use, and avg elapsed. | `@hh1 <SQL_ID>` | `@hh1 c3bpu9sapxhpw` |
| `compare_plan.sql` | Compares two AWR plans of a SQL_ID (DBMS_XPLAN.COMPARE_PLANS, 12.2+). | `@compare_plan <SQL_ID> <PHV_REF> <PHV_COMPARE>` | `@compare_plan 7h35uxf5uhmm1 1388734953 2650541112` |
| `xdisplay.sql` | Plan of the last EXPLAIN PLAN. | `@xdisplay` | `@xdisplay` |
| `lmo.sql` | Objects referenced by the plans of a SQL_ID, with creation and last DDL time. | `@lmo <SQL_ID>` | `@lmo c3bpu9sapxhpw` |
| `sql-tab-desc.sql` | Columns and data types of the tables in the plan of a SQL_ID. | `@sql-tab-desc <SQL_ID>` | `@sql-tab-desc 0v2k88j1m9b7c` |
| `sql-tab-idx.sql` | Indexes of the tables in the plan of a SQL_ID. | `@sql-tab-idx <SQL_ID>` | `@sql-tab-idx 0v2k88j1m9b7c` |
| `bind.sql` | Captured bind values of a SQL_ID. | `@bind <SQL_ID>` | `@bind 7h35uxf5uhmm1` |
| `t.sql` | Full SQL text from the cursor cache. | `@t <SQL_ID>` | `@t g81cbrq5yamf5` |
| `tw.sql` / `tw_new.sql` | SQL text from AWR (tw_new spools it to `sqltext_<SQL_ID>.sql`). | `@tw <SQL_ID>` | `@tw g81cbrq5yamf5` |
| `generate_sql_test.sql` | Generates the SQL text with binds replaced by their captured values. | `@generate_sql_test <SQL_ID>` | `@generate_sql_test c3bpu9sapxhpw` |
| `generate_sql_test_bind.sql` | Generates a test script with bind declarations and captured values. | `@generate_sql_test_bind <SQL_ID>` | `@generate_sql_test_bind c3bpu9sapxhpw` |
| `rayx.sql` | SQL_ID "X-ray": runs dsa, hsp, execs, elapsec, pall, sql-tab-idx, sql-tab-desc and generate_sql_test in sequence. | `@rayx <SQL_ID>` | `@rayx a6gfw65g1ggum` |
| `get-rayx.sh` | Runs rayx.sql as sysdba and saves the output to a file. | `./get-rayx.sh <SQL_ID>` | `./get-rayx.sh c3bpu9sapxhpw` |
| `sta.sql` | Creates a SQL Tuning Advisor task for a SQL_ID and runs it in background. | `@sta <SQL_ID>` | `@sta a6gfw65g1ggum` |
| `stalist.sql` | SQL Tuning Advisor jobs created by `sta.sql`. | `@stalist` | `@stalist` |
| `starpt.sql` | SQL Tuning Advisor report of a task. | `@starpt <TASK_NAME>` | `@starpt TASK_12345` |
| `stascript.sql` | Recommendations script of a SQL Tuning Advisor task. | `@stascript <TASK_NAME>` | `@stascript TASK_12345` |
| `task_plans.sql` | Statistics per SQL_ID and plan of an advisor execution. | `@task_plans <EXEC_NAME>` | `@task_plans EXEC_1234` |
| `purge.sql` | Purges all cursors of a SQL_ID from the shared pool on every RAC instance. | `@purge <SQL_ID>` | `@purge 0v2k88j1m9b7c` |
| `purge_phv.sql` | Purges all cursors with a given plan hash value on every instance. | `@purge_phv <PLAN_HASH_VALUE>` | `@purge_phv 1234567890` |
| `gtable.sql` | Gathers table statistics (auto sample size, cascade). | `@gtable <OWNER> <TABLE_NAME>` | `@gtable SOE CUSTOMERS` |

## SQL Plan Management, Profiles and Patches

| Script | Description | Syntax | Example |
|---|---|---|---|
| `plan_help.sql` | Quick reference of the plan management scripts. | `@plan_help` | `@plan_help` |
| `plan_list.sql` | Baselines, SQL profiles and in-memory plans of a SQL_ID. | `@plan_list <SQL_ID>` | `@plan_list c3bpu9sapxhpw` |
| `plan_fix.sql` | Creates a SQL Plan Baseline for a SQL_ID and plan hash value (from the cursor cache or AWR). | `@plan_fix <SQL_ID> <PLAN_HASH_VALUE>` | `@plan_fix c3bpu9sapxhpw 1234567890` |
| `plan_accept.sql` | Accepts a baseline plan without verification. | `@plan_accept <PLAN_NAME>` | `@plan_accept SQL_PLAN_7n6k2wj7aw0vb5c7a1e2f` |
| `plan_enable.sql` / `plan_disable.sql` | Enables / disables a baseline plan. | `@plan_enable <PLAN_NAME>` | `@plan_enable SQL_PLAN_7n6k2wj7aw0vb5c7a1e2f` |
| `plan_drop.sql` | Drops a baseline plan. | `@plan_drop <SQL_HANDLE> <PLAN_NAME>` | `@plan_drop SQL_7a1b2c3d4e5f6a7b SQL_PLAN_7n6k2wj7aw0vb5c7a1e2f` |
| `spm_all.sql` | Lists all SQL Plan Baselines. | `@spm_all` | `@spm_all` |
| `profiles.sql` | SQL Profiles created or changed in the last N days. | `@profiles <DAYS>` | `@profiles 30` |
| `sts_profiles.sql` | SQL Profiles created from SQL Tuning Advisor in the last N days. | `@sts_profiles <DAYS>` | `@sts_profiles 7` |
| `profile_enable.sql` / `profile_disable.sql` | Enables / disables a SQL Profile. | `@profile_enable <PROFILE_NAME>` | `@profile_enable SYS_SQLPROF_0123456789abcdef` |
| `drop_profile.sql` | Drops a SQL Profile. | `@drop_profile <PROFILE_NAME>` | `@drop_profile SYS_SQLPROF_0123456789abcdef` |
| `hints.sql` | Outline hints stored in SQL Profiles. | `@hints <PROFILE_NAME>` | `@hints SYS_SQLPROF_0123456789abcdef` |
| `create_sqlpatch_hint.sql` | Creates a SQL Patch with the given hints. | `@create_sqlpatch_hint <SQL_ID> '<HINTS>'` | `@create_sqlpatch_hint 7h35uxf5uhmm1 'GATHER_PLAN_STATISTICS'` |
| `create_sqlpatch_phv.sql` | Creates a SQL Patch with the outline of a plan hash value in AWR. | `@create_sqlpatch_phv <SQL_ID> <PLAN_HASH_VALUE>` | `@create_sqlpatch_phv 7h35uxf5uhmm1 1388734953` |
| `lspatches.sql` | Lists SQL Patches. | `@lspatches` | `@lspatches` |

## ASH

| Script | Description | Syntax | Example |
|---|---|---|---|
| `toplevel.sql` | TOP 20 SQL_IDs run under a top-level SQL_ID (memory and AWR ASH). | `@toplevel <TOP_LEVEL_SQL_ID> <DAYS>` | `@toplevel 8xyz12abc34de 1` |
| `toplevel2.sql` | GV$SQL metrics of the SQL_IDs found under a top-level SQL_ID. | `@toplevel2 <TOP_LEVEL_SQL_ID>` | `@toplevel2 8xyz12abc34de` |
| `toppga.sql` | TOP 20 SQL_IDs by max PGA allocated between two snapshots. | `@toppga <BEGIN_SNAP> <END_SNAP> <INST_ID>` | `@toppga 1200 1210 0` |
| `toptemp.sql` | TOP 20 SQL_IDs by max TEMP allocated between two snapshots. | `@toptemp <BEGIN_SNAP> <END_SNAP> <INST_ID>` | `@toptemp 1200 1210 0` |
| `ashline.sql` | ASH activity of the last hour by plan line and event for a cursor. | `@ashline <SQL_ID> <PLAN_HASH_VALUE> <CHILD_NUMBER>` | `@ashline 7h35uxf5uhmm1 1388734953 0` |
| `l10.sql` | Top 20 SQL_IDs in ASH for the last 10 minutes. | `@l10` | `@l10` |

## Sessions, locks and transactions

| Script | Description | Syntax | Example |
|---|---|---|---|
| `s.sql` | Active user sessions with SQL_ID, seconds running and event. | `@s <INST_ID>` | `@s 0` |
| `sd.sql` | Detailed status of one session (wait, blocking chain, failover, parallel). | `@sd <SID> <INST_ID>` | `@sd 1234 1` |
| `sd2.sql` | Connection details of one session (auth, PDB, client ids, machine, service). | `@sd2 <SID> <INST_ID>` | `@sd2 1234 1` |
| `ss.sql` | Active sessions running a SQL_ID. | `@ss <SQL_ID>` | `@ss a6gfw65g1ggum` |
| `se.sql` | Active sessions waiting on a wait event. | `@se "<EVENT_NAME>"` | `@se "db file sequential read"` |
| `su.sql` / `sm.sql` / `sh.sql` | Sessions by username / module / machine. | `@su <USERNAME>` | `@su SOE` |
| `ce.sql` | Count of active sessions by SQL_ID and event. | `@ce` | `@ce` |
| `ces.sql` / `cep.sql` | Count of active sessions of a SQL_ID (and plan) by event. | `@ces <SQL_ID>` | `@ces 7h35uxf5uhmm1` |
| `ci.sql` | Count of active sessions per instance. | `@ci` | `@ci` |
| `cs.sql` | TOP 10 SQL_IDs by number of active sessions. | `@cs` | `@cs` |
| `count.sql` | Session counts (active, inactive, killed) grouped by any GV$SESSION columns. | `@count <COLUMN_LIST> <INST_ID>` | `@count username,module 0` |
| `session_event.sql` | Non-idle wait events of one session. | `@session_event <INST_ID> <SID>` | `@session_event 1 1234` |
| `topsession_io.sql` | TOP 10 sessions by physical reads. | `@topsession_io` | `@topsession_io` |
| `lock.sql` | Blocking tree of sessions. | `@lock` | `@lock` |
| `lock_final.sql` | Final (root) blockers with the number of blocked sessions. | `@lock_final` | `@lock_final` |
| `lock2.sql` / `locko.sql` | Lock holders and waiters (with lock modes / locked object). | `@locko` | `@locko` |
| `locko2.sql` | Sessions locking tables whose name matches a pattern. | `@locko2 <TABLE_NAME>` | `@locko2 ORDERS` |
| `ot.sql` / `otr.sql` | Open transactions / transactions rolling back. | `@ot` | `@ot` |
| `longops.sql` | Active long operations with time remaining. | `@longops` | `@longops` |
| `resumable.sql` | Suspended resumable sessions. | `@resumable` | `@resumable` |
| `spx.sql` | Parallel execution sessions with coordinator, server set and degree. | `@spx` | `@spx` |
| `kill.sql` | Generates KILL SESSION commands for sessions matching a filter. | `@kill "<FILTER>"` | `@kill "username='SCOTT' and status='INACTIVE'"` |
| `kill_sid.sql` | Generates the kill command for one session. | `@kill_sid <SID> <INST_ID>` | `@kill_sid 1234 1` |
| `kill_all_sqlid.sql` | Kills all user sessions running a SQL_ID, on every instance. | `@kill_all_sqlid <SQL_ID>` | `@kill_all_sqlid c3bpu9sapxhpw` |

## Instance, memory and configuration

| Script | Description | Syntax | Example |
|---|---|---|---|
| `is.sql` | Status, role, open mode, host and startup time of all instances. | `@is` | `@is` |
| `whoami.sql` | Database name and current session identity. | `@whoami` | `@whoami` |
| `tz.sql` | Database time zone. | `@tz` | `@tz` |
| `adv.sql` | SGA, Buffer Cache and PGA advisors. | `@adv <INST_ID>` | `@adv 0` |
| `adv3.sql` | Shared Pool advisor. | `@adv3` | `@adv3` |
| `pgastat.sql` | GV$PGASTAT statistics, one column per instance. | `@pgastat <NAME_PATTERN>` | `@pgastat PGA` |
| `list_sysstat.sql` | Searches statistic names. | `@list_sysstat <PATTERN>` | `@list_sysstat redo` |
| `iopdb.sql` | IO Resource Manager metrics of a PDB. | `@iopdb <PDB_NAME>` | `@iopdb PDB1` |
| `show-user.sql` | All DBA_USERS attributes of a user (asks for the user name). | `@show-user` | `@show-user` |
| `set.sql` | Switches to another container and runs login.sql again. | `@set <CON_NAME>` | `@set PDB1` |

## Space and storage

| Script | Description | Syntax | Example |
|---|---|---|---|
| `tbs.sql` | Tablespace usage (max, allocated, used, free, % used). | `@tbs` | `@tbs` |
| `temp.sql` | TEMP free space, TOP SQL_IDs and sessions using TEMP. | `@temp` | `@temp` |
| `asm.sql` | ASM diskgroup total, free and usable space. | `@asm` | `@asm` |
| `asmstat.sql` | ASM I/O statistics by diskgroup and disk. | `@asmstat` | `@asmstat` |
| `index.sql` | Indexes of a table with their columns. | `@index <OWNER> <TABLE_NAME>` | `@index SOE ORDERS` |
| `index2.sql` | Same as index.sql, taking OWNER.TABLE. | `@index2 <OWNER.TABLE>` | `@index2 SOE.ORDERS` |

## In-Memory

| Script | Description | Syntax | Example |
|---|---|---|---|
| `im.sql` | In-Memory overview (runs im_area, im_segments and im_jg). | `@im` | `@im` |
| `im_area.sql` | In-Memory area per instance and pool. | `@im_area` | `@im_area` |
| `im_segments.sql` | Segments in the In-Memory column store. | `@im_segments` | `@im_segments` |
| `im_jg.sql` | In-Memory Join Groups. | `@im_jg` | `@im_jg` |
| `im_adv.sql` | In-Memory Advisor recommendations. | `@im_adv` | `@im_adv` |

## Exadata

| Script | Description | Syntax | Example |
|---|---|---|---|
| `hoff.sql` | Daily history of a SQL_ID with Smart Scan offload eligibility and IO saved %. | `@hoff <SQL_ID> <DAYS>` | `@hoff c3bpu9sapxhpw 30` |
| `he_cell_read.sql` | Cell single block read waits and latency split by Hard Disk, Flash, RDMA and PMEM. | `@he_cell_read <DAYS>` | `@he_cell_read 7` |
| `sscan.sql` | Smart Scan IO statistics of one session. | `@sscan <SID> <INST_ID>` | `@sscan 1234 1` |
| `exavault.sql` | Exascale vault IOPS, space and cache provisioning. | `@exavault` | `@exavault` |

## Data Guard, redo and RMAN

| Script | Description | Syntax | Example |
|---|---|---|---|
| `checkdg.sql` | Standby health check (SCN, MRP/RFS, Data Guard stats, last sequence). | `@checkdg` | `@checkdg` |
| `switch.sql` | Redo log switches per hour over the last 30 days. | `@switch` | `@switch` |
| `switchgb.sql` | Archived log GB per hour. | `@switchgb <DAYS>` | `@switchgb 7` |
| `rman.sql` | RMAN backup job history with duration, size and compression ratio. | `@rman <INPUT_TYPE> <DAYS>` | `@rman ARCHIVELOG 7` |
| `longrman.sql` | Running RMAN operations with progress and GB per minute. | `@longrman` | `@longrman` |

## Utilities

| Script | Description | Syntax | Example |
|---|---|---|---|
| `login.sql` | Default login script that sets the environment and variables used by the kit. | `@login` | `@login` |
| `jr.sql` | Jobs currently running in DBMS_SCHEDULER and DBMS_JOB. | `@jr` | `@jr` |
| `job_run.sql` / `job_stop.sql` | Runs / stops a DBMS_SCHEDULER job. | `@job_run <JOB_NAME>` | `@job_run APP.MY_JOB` |
| `set_module.sql` | Sets MODULE and ACTION of the current session. | `@set_module <MODULE> <ACTION>` | `@set_module MYAPP BATCH01` |
| `length.sql` | Length of a string. | `@length <STRING>` | `@length c3bpu9sapxhpw` |
| `get_audit_id.sql` | Prints a unified audit trail record column by column. | `@get_audit_id` | `@get_audit_id` |
| `updateScripts.sh` | Downloads the latest mcsqlkit from GitHub over the local copy. | `sh updateScripts.sh` | `sh updateScripts.sh` |

---

Helper scripts (`*_helper*.sql`, `awr/awr-topseg_helper*.sql`, `sp/sp-topseg_helper*.sql`, `ds_filter*.sql`, `modify_*_helper.sql`) are called by the scripts above. The `shared/` folder holds third-party scripts, each credited to its original author.
