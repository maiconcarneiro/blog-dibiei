/*
 Script......: awr-sysstat-s2.sql
 Description.: History per snapshot of a SYSSTAT statistic between two AWR snapshots from DBA_HIST_SYSSTAT:
               total, per second and per transaction. Bytes are shown in MBytes.
 Syntax......: @awr-sysstat-s2 <STATISTIC> <BEGIN_SNAP> <END_SNAP> <INST_ID>
 Parameters..: STATISTIC  - statistic name (V$SYSSTAT.NAME)
               BEGIN_SNAP - initial AWR snapshot id
               END_SNAP   - final AWR snapshot id
               INST_ID    - instance number (0 = all instances)
 Example.....: @awr-sysstat-s2 "physical read total bytes" 774 776 0
 Author......: Maicon Carneiro (dibiei.blog)
*/

set linesize 400
set pages 50
SET FEEDBACK OFF
alter session set nls_date_format='yyyy-mm-dd hh24:mi';

set verify off

-- keep the arguments: the nested @ call below overwrites &1-&3
define v_stat='&1'
define v_snap1=&2
define v_snap2=&3
define v_inst=&4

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
SELECT CASE WHEN &v_inst = 0 THEN 'Cluster' ELSE instance_name || ' / ' || host_name END AS NODE FROM GV$INSTANCE WHERE (&v_inst = 0 or inst_id = &v_inst);
SET termout ON
@_get_interval_snap-awr &v_snap1 &v_snap2

-- report summary
PROMP
PROMP Report....: History of SYSSTAT Statistic per Snapshot (AWR)
PROMP Statistic.: &v_stat
PROMP Snaps.....: &v_snap1 &v_snap2 (&_START_DATE to &_END_DATE)
PROMP Instance..: &VNODE
PROMP


SET FEEDBACK ON

with transactions as (
select /*+ MATERIALIZE */ snap_id, instance_number, dbid, sum(value_delta) as total_transactions
 from (
  select s.snap_id, 
         s.instance_number,
         s.dbid,
         round((cast(s.end_interval_time as date) 
               - LAG(cast(s.end_interval_time as date), 1, null) OVER (PARTITION BY m.stat_name, s.startup_time, s.instance_number ORDER BY s.snap_id)
              ) * 24*60*60,2) as elapsed_secs,
         (value - LAG(value, 1, null) OVER (PARTITION BY m.stat_name, s.startup_time, s.instance_number ORDER BY s.snap_id)) AS value_delta
    from dba_hist_snapshot s
    join dba_hist_sysstat m on (s.snap_id = m.snap_id and s.dbid = m.dbid and s.instance_number = m.instance_number)
   where m.stat_name in ('user rollbacks','user commits')
     and s.snap_id between &v_snap1 and &v_snap2
	and (&v_inst = 0 or m.instance_number = &v_inst)
    )
where value_delta is not null
group by snap_id, instance_number, dbid
),
awr as (
  select  /*+ MATERIALIZE */ s.dbid,
         s.instance_number,
         s.snap_id, 
         m.stat_name as name,
         LAG(cast(s.end_interval_time as date), 1, null) OVER (PARTITION BY m.stat_name, s.startup_time, s.instance_number ORDER BY s.snap_id) as begin_interval_time,
         cast(s.end_interval_time as date) as end_interval_time,
         round((cast(s.end_interval_time as date) 
               - LAG(cast(s.end_interval_time as date), 1, null) OVER (PARTITION BY m.stat_name, s.startup_time, s.instance_number ORDER BY s.snap_id)
              ) * 24*60*60,2) elapsed_secs,
         value,
         (value - LAG(value, 1, null) OVER (PARTITION BY m.stat_name, s.startup_time, s.instance_number ORDER BY s.snap_id)) AS value_delta,
           (case when m.stat_name like '%bytes%' then 1024*1024 else 1 end) as bytes_factor -- convert bytes to mbytes
    from dba_hist_snapshot s
    join dba_hist_sysstat m on (s.snap_id = m.snap_id and s.dbid = m.dbid and s.instance_number = m.instance_number)
   where m.stat_name = '&v_stat'
     and s.snap_id between &v_snap1 and &v_snap2
	and (&v_inst = 0 or m.instance_number = &v_inst)
)
select  s.snap_id
       ,min(s.begin_interval_time) as begin_time
       ,max(s.end_interval_time) as end_time
       ,s.name
       ,sum(value_delta/bytes_factor) as value_delta
       ,round(sum(value_delta/bytes_factor) / greatest(sum(elapsed_secs)/count(distinct s.instance_number),1) ,2) as value_per_sec
       ,round(sum(value_delta/bytes_factor) / greatest(sum(total_transactions),1) ,2) as value_per_transaction
       --,sum(total_transactions) total_transactions
  from awr s
  join transactions t on (s.snap_id = t.snap_id and s.dbid = t.dbid and s.instance_number = t.instance_number)
 where begin_interval_time is not null
group by s.snap_id,
         s.name
order by snap_id;