/*
 Script......: awr-hsa.sql
 Description.: History per snapshot and plan hash value of a SQL ID from AWR DBA_HIST_SQLSTAT: executions and
               avg buffer gets, disk reads, rows, CPU and elapsed time (ms) per execution (only snapshots with executions).
 Syntax......: @awr-hsa <SQL_ID> <DAYS> <INST_ID>
 Parameters..: SQL_ID     - SQL identifier
               DAYS       - number of days to report (since sysdate - DAYS)
               INST_ID    - instance number (0 = all instances)
 Example.....: @awr-hsa 29qp10usqkqh0 7 0
 Author......: Maicon Carneiro (dibiei.blog)
*/

-- get instance names
column NODE new_value VNODE 
column CNAME new_value VCNAME 
SET termout off
SELECT LISTAGG(instance_name, ',') WITHIN GROUP (ORDER BY inst_id) AS NODE FROM GV$INSTANCE WHERE (&3 = 0 or inst_id = &3);
SELECT sys_context('USERENV','CON_NAME') as CNAME FROM dual;
SET termout ON

-- set the report summary
PROMP
PROMP Metric....: History of SQL ID per Snapshot (AWR)
PROMP SQL ID....: &1
PROMP Qt. Days..: &2
PROMP Instance..: &VNODE
PROMP Con. Name.: &VCNAME
PROMP

SET VERIFY OFF
SET PAGES 50
set linesize 400
def NUMBER_FORMAT='999,999,999,999.99'
def NUMBER_FORMAT_INT='999,999,999,999'
col hist_date      HEADING "Date"                  format a10
col First          HEADING "First"                 format a10
col Last           HEADING "Last"                  format a10
col Execs          HEADING "Execs"                 format &NUMBER_FORMAT_INT
col Buffer_Gets    HEADING "(Buffer Gets avg)"     format &NUMBER_FORMAT
col Elapsed_Time   HEADING "(Elapsed Time avg ms)" format &NUMBER_FORMAT
col Disk_Reads     HEADING "(Disk Reads avg)"      format &NUMBER_FORMAT
col rows_processed HEADING "(Rows Processed avg)"  format &NUMBER_FORMAT
col CPU_Time       HEADING "(CPU Time avg ms)"     format &NUMBER_FORMAT
col Elapsed_Time   HEADING "(Elapsed avg ms)"      format &NUMBER_FORMAT
col sql_id         HEADING  "SQL Id"               format a20

set feedback off
ALTER SESSION SET NLS_DATE_FORMAT='YYYY-MM-DD';
ALTER SESSION SET NLS_TIMESTAMP_FORMAT='YYYY-MM-DD';
set feedback on

select sql_id,
       plan_hash_value,
       a.snap_id,
       min(b.end_interval_time)                                         as hist_date,
       to_char(min(b.begin_interval_time),'hh24:mi:ss')                 as First,
       to_char(max(b.end_interval_time),'hh24:mi:ss')                   as Last,
       sum(executions_delta)                                            as Execs,
       sum(buffer_gets_delta)       / greatest(sum(executions_delta),1) as Buffer_Gets,
       sum(disk_reads_delta)        / greatest(sum(executions_delta),1) as Disk_Reads,
       sum(rows_processed_delta)    / greatest(sum(executions_delta),1) as rows_processed,
       sum(cpu_time_delta/1000)     / greatest(sum(executions_delta),1) as CPU_Time,
       sum(elapsed_time_delta/1000) / greatest(sum(executions_delta),1) as Elapsed_Time
from dba_hist_sqlstat a
join dba_hist_snapshot b on (a.dbid = b.dbid and a.snap_id = b.snap_id and a.instance_number = b.instance_number)
where 1=1
and sql_id in ('&1')
and executions_delta > 0
and b.end_interval_time >= sysdate - &2
and (&3 = 0 or b.instance_number = &3)
group by sql_id, plan_hash_value, a.snap_id
order by snap_id, plan_hash_value;
