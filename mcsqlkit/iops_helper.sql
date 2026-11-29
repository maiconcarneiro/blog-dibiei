/*
 Script......: iops_helper.sql
 Description.: Physical IOPS and MBPS history (read, write incl. redo, total) from DBA_HIST_SYSMETRIC_SUMMARY,
               grouped by a given column and aggregated with a given function.
               Helper called by iops.sql (per day) and iops2.sql (per snapshot), not meant to be called directly.
 Syntax......: @iops_helper <GROUP_COLUMN> <DAYS> <INST_ID> <AGGR_FUNC>
 Parameters..: GROUP_COLUMN - column used to group the rows (begin_time = per day, snap_id = per snapshot)
               DAYS         - number of days back from sysdate (expressions like 6/24 are accepted)
               INST_ID      - instance number (0 = all instances)
               AGGR_FUNC    - aggregation function applied to the metrics (sum, avg, max, min)
 Example.....: @iops_helper begin_time 7 0 sum
 Credits.....: Originally from mig360 (Alex Zaballa at enkitec).
               Adapted to group by DATE and allow changing the aggregation function dynamically.
 Adapted by..: Maicon Carneiro (dibiei.blog)
*/

def AGGR_FUNC='&4'

set feedback off
set verify off
set linesize 400
set pages 50
col begin_time         heading "Date"                             format a15
col instance_number    heading "Inst ID"                          format 999
col snap_id            heading "Snap ID"                          format 999999
col start_time          heading 'Begin'                            format a5
col end_time            heading 'End'                              format a5
col Phys_IOPS_Read     heading 'Physical IOPS|Read (&AGGR_FUNC)'  format 999,999,999,999.99
col Phys_IOPS_Write    heading 'Physical IOPS|Write (&AGGR_FUNC)' format 999,999,999,999.99
col Phys_IOPS_Tot      heading 'Physical IOPS|Total (&AGGR_FUNC)' format 999,999,999,999.99
col Phys_IO_MBps_Read  heading 'Physical MBPS|Read (&AGGR_FUNC)'  format 999,999,999,999.99
col Phys_IO_MBps_Write heading 'Physical MBPS|Write (&AGGR_FUNC)' format 999,999,999,999.99
col Phys_IO_Tot_MBps   heading 'Physical MBPS|Total (&AGGR_FUNC)' format 999,999,999,999.99

-- get instance name
column NODE new_value VNODE 
column CNAME new_value VCNAME 
SET termout off
SELECT LISTAGG(instance_name, ',') WITHIN GROUP (ORDER BY inst_id) AS NODE FROM GV$INSTANCE WHERE (&3 = 0 or inst_id = &3);
SELECT sys_context('USERENV','CON_NAME') as CNAME FROM dual;
SET termout ON

-- report sumamry
PROMP
PROMP Metric....: Physical IOPS and MBPS History from AWR
PROMP Days......: &2
PROMP Instance..: &VNODE
PROMP Con. Name.: &VCNAME
PROMP Aggregate.: &AGGR_FUNC
PROMP

alter session set nls_date_format='yyyy-mm-dd Dy';
set feedback on;

PROMP 
PROMP Physical IOPS: Physical Read Total IO Requests Per Sec + Physical Write Total IO Requests Per Sec + Redo Writes Per Sec
PROMP Physical MPPS: Physical Read Total Bytes Per Sec       + Physical Write Total Bytes Per Sec       + Redo Generated Per Sec
PROMP

select trunc(&1) as &1, 
       to_char(min(begin_time),'hh24:mi') start_time,
       to_char(max(end_time),'hh24:mi') end_time,
round( &AGGR_FUNC(case metric_name when 'Physical Read Total IO Requests Per Sec' then maxval end),2) as Phys_IOPS_Read,
round( &AGGR_FUNC(case metric_name when 'Physical Write Total IO Requests Per Sec' then maxval end) +
       &AGGR_FUNC(case metric_name when 'Redo Writes Per Sec' then maxval end)
,2) as Phys_IOPS_Write,
round(&AGGR_FUNC(case metric_name when 'Physical Read Total IO Requests Per Sec' then maxval end) +
      &AGGR_FUNC(case metric_name when 'Physical Write Total IO Requests Per Sec' then maxval end) +
      &AGGR_FUNC(case metric_name when 'Redo Writes Per Sec' then maxval end)
   ,2) Phys_IOPS_Tot,
round( &AGGR_FUNC(case metric_name when 'Physical Read Total Bytes Per Sec' then maxval end)/1024/1024 ,2) as Phys_IO_MBps_Read,
round( &AGGR_FUNC(case metric_name when 'Physical Write Total Bytes Per Sec' then maxval end)/1024/1024 ,2) as Phys_IO_MBps_Write,
round( &AGGR_FUNC(case metric_name when 'Physical Read Total Bytes Per Sec' then maxval end)/1024/1024 +
       &AGGR_FUNC(case metric_name when 'Physical Write Total Bytes Per Sec' then maxval end)/1024/1024 +
       &AGGR_FUNC(case metric_name when 'Redo Generated Per Sec' then maxval end)/1024/1024 
	,2) Phys_IO_Tot_MBps
from dba_hist_sysmetric_summary 
where begin_time >= sysdate-&2
 and (&3 = 0 or instance_number = &3)
 and dbid=(select dbid from v$database) 
group by trunc(&1) 
order by 1;
