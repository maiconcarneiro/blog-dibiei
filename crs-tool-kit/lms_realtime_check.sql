-- lms_realtime_check.sql
-- Real-time view of the AWR "RAC Statistics" figures "Number of LMS's" and
-- "Number of realtime LMS's" for the INSTANCE you are connected to.
--
-- Source: X$KJMSDP (one row per LMS process; the PRIORITY column is what AWR
-- counts as "realtime": PRIORITY > 0 => realtime LMS). X$ tables are only
-- visible to SYSDBA, so connect with:   sqlplus / as sysdba
-- (X$KJMSDP only holds the local instance, so run it on each RAC instance.
--  For the OS side - RR/TS scheduling of the LMS threads on every node -
--  use check_lms_priority.py.)
--
-- Columns:
--   LMS#             LMS process number (0 = ora_lms0_<SID>, 1 = ora_lms1_<SID>, ...)
--   PRIORITY         > 0: instance considers this LMS elevated ("realtime"), 0: not elevated
--   PRIORITY_CHANGES how many times LMS priority was changed since instance startup
--                    (dynamic priority handling; AWR reports the delta between snapshots)
--
-- Note: PRIORITY is the instance's own view. From 18c the OS scheduling of the
-- LMS is on a child thread of the ora_lmsN process and can be RR/FF (real-time)
-- or TS with a negative nice (e.g. 23ai: TS / nice -20). Confirm at OS level
-- with check_lms_priority.py.

set lines 200 pages 100 verify off feedback off
col instance  for a12
col status    for a12 heading "STATUS"

prompt
prompt == LMS processes (instance level) ==
select i.instance_name                          instance,
       k.pid                                    "LMS#",
       k.priority,
       k.priority_changes,
       case when k.priority > 0 then 'REALTIME' else 'NOT ELEVATED' end status
  from x$kjmsdp k, v$instance i
 order by k.pid;

prompt
prompt == Same figures reported in the AWR RAC Statistics section ==
select i.instance_name                          instance,
       count(*)                                 "Number of LMS's",
       sum(case when k.priority > 0 then 1 else 0 end) "Number of realtime LMS's",
       sum(k.priority_changes)                  "Priority changes (since startup)"
  from x$kjmsdp k, v$instance i
 group by i.instance_name;

set feedback on
