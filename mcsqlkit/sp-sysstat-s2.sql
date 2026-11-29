/*
 Script......: sp-sysstat-s2.sql
 Description.: History per snapshot of a SYSSTAT statistic from STATSPACK (STATS$SYSSTAT) between two snapshots:
               total, per second and per transaction.
 Syntax......: @sp-sysstat-s2 <STATISTIC> <BEGIN_SNAP> <END_SNAP> <INST_ID>
 Parameters..: STATISTIC  - statistic name (use quotes when it has spaces)
               BEGIN_SNAP - initial Statspack snapshot id
               END_SNAP   - final Statspack snapshot id
               INST_ID    - instance number (0 = all instances)
 Example.....: @sp-sysstat-s2 "physical read total bytes" 774 776 0
 Author......: Maicon Carneiro (dibiei.blog)
*/

set linesize 400
set pages 50
SET FEEDBACK OFF
alter session set nls_date_format='yyyy-mm-dd hh24:mi';

set verify off

col snap_id heading 'Snap ID' format 999999
col begin_time heading 'Begin Time'  format a18
col end_time heading 'End Time' format a18
col name heading 'Statistic' format a35
col value_delta heading 'Total' format 999,999,999,999,999
col value_per_sec heading 'per Second' format 999,999,999,999.9
col value_per_transaction  heading 'per Transaction'  format 999,999,999,999.9
col total_transactions heading 'Transactions' format 999,999,999,999

-- get instance name
column NODE new_value VNODE 
SET termout off
SELECT CASE WHEN &4 = 0 THEN 'Cluster' ELSE instance_name || ' / ' || host_name END AS NODE FROM GV$INSTANCE WHERE (&4 = 0 or inst_id = &4);
SET termout ON
@_get_interval_snap-sp &2 &3

-- report summary
PROMP
PROMP Report....: History of SYSSTAT Statistic per Snapshot (STATSPACK)
PROMP Statistic.: &1
PROMP Snaps.....: &2 &3 (&_START_DATE to &_END_DATE)
PROMP Instance..: &VNODE
PROMP


SET FEEDBACK ON

with transactions as (
select /*+ MATERIALIZE */ snap_id, instance_number, dbid, sum(value_delta) as total_transactions
 from (
  select s.snap_id, 
         s.instance_number,
         s.dbid,
         round((s.snap_time 
               - LAG(s.snap_time, 1, null) OVER (PARTITION BY m.name, s.startup_time, s.instance_number ORDER BY s.snap_id)
              ) * 24*60*60,2) as elapsed_secs,
         (value - LAG(value, 1, null) OVER (PARTITION BY m.name, s.startup_time, s.instance_number ORDER BY s.snap_id)) AS value_delta
    from STATS$SNAPSHOT s
    join STATS$SYSSTAT m on (s.snap_id = m.snap_id and s.dbid = m.dbid and s.instance_number = m.instance_number)
   where m.name in ('user rollbacks','user commits')
     and s.snap_id between &2 and &3
	and (&4 = 0 or m.instance_number = &4)
    )
where value_delta is not null
group by snap_id, instance_number, dbid
),
statspack as (
  select  /*+ MATERIALIZE */ s.dbid,
         s.instance_number,
         s.snap_id, 
         m.name,
         LAG(s.snap_time, 1, null) OVER (PARTITION BY m.name, s.startup_time, s.instance_number ORDER BY s.snap_id) as begin_interval_time,
         s.snap_time end_interval_time,
         round((s.snap_time 
               - LAG(s.snap_time, 1, null) OVER (PARTITION BY m.name, s.startup_time, s.instance_number ORDER BY s.snap_id)
              ) * 24*60*60,2) elapsed_secs,
         value,
         (value - LAG(value, 1, null) OVER (PARTITION BY m.name, s.startup_time, s.instance_number ORDER BY s.snap_id)) AS value_delta
    from STATS$SNAPSHOT s
    join STATS$SYSSTAT m on (s.snap_id = m.snap_id and s.dbid = m.dbid and s.instance_number = m.instance_number)
   where m.name = '&1'
     and s.snap_id between &2 and &3
	and (&4 = 0 or m.instance_number = &4)
)
select  s.snap_id
       ,s.begin_interval_time as begin_time
       ,s.end_interval_time as end_time
       ,s.name
       ,sum(value_delta) as value_delta
       ,round(sum(value_delta) / greatest(sum(elapsed_secs),1) ,2) as value_per_sec
       ,round(sum(value_delta) / greatest(sum(total_transactions),1) ,2) as value_per_transaction
       --,sum(total_transactions) total_transactions
  from statspack s
  join transactions t on (s.snap_id = t.snap_id and s.dbid = t.dbid and s.instance_number = t.instance_number)
 where begin_interval_time is not null
group by s.snap_id,
         s.begin_interval_time,
         s.end_interval_time,
         s.name
order by snap_id;