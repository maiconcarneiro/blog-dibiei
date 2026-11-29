/*
 Script......: awr-hs.sql
 Description.: History per day of a SQL ID from AWR DBA_HIST_SQLSTAT: first/last snapshot time, number of
               plans, executions and avg buffer gets, disk reads, rows, CPU and elapsed time (ms) per execution.
 Syntax......: @awr-hs <SQL_ID> <DAYS> <INST_ID>
 Parameters..: SQL_ID     - SQL identifier
               DAYS       - number of days to report (since trunc(sysdate) - DAYS)
               INST_ID    - instance number (0 = all instances)
 Example.....: @awr-hs 29qp10usqkqh0 30 0
               @awr-hs 29qp10usqkqh0 15 1
 Author......: Maicon Carneiro (dibiei.blog)
*/

column NODE new_value VNODE 
column CNAME new_value VCNAME 
SET termout off
SELECT LISTAGG(instance_name, ',') WITHIN GROUP (ORDER BY inst_id) AS NODE FROM GV$INSTANCE WHERE (&3 = 0 or inst_id = &3);
SELECT sys_context('USERENV','CON_NAME') as CNAME FROM dual;
SET termout ON


PROMP
PROMP Metric....: History of SQL ID per Date
PROMP SQL ID....: &1
PROMP Qt. Days..: &2
PROMP Instance..: &VNODE
PROMP Con. Name.: &VCNAME
PROMP

alter session set nls_date_format='yyyy-mm-dd Dy';

SET VERIFY OFF
SET PAGES 50
set linesize 400
SET FEEDBACK ON

col sql_id         HEADING "SQL Id"                format a18
col report_date    HEADING "Date"                  format a15
col begin         HEADING "First"                 format a5
col end          HEADING "Last"                  format a5
col Buffer_Gets    HEADING "(Buffer Gets avg)"     format 999,999,999,999.99
col Elapsed_Time   HEADING "(Elapsed Time avg ms)" format 999,999,999,999.99
col Execs          HEADING "Execs"                 format 999,999,999,999
col Disk_Reads     HEADING "(Disk Reads avg)"      format 999,999,999,999.99
col rows_processed HEADING "(Rows Processed avg)"  format 999,999,999,999.99
col CPU_Time       HEADING "(CPU Time avg ms)"     format 999,999,999,999.99
col Elapsed_Time   HEADING "(Elapsed ms avg)"      format 999,999,999,999.99
col phvs         HEADING "PHVs"                  format 999
col writes_mbytes   HEADING "(Writes MBytes)"      format 999,999,999,999

select sql_id,
 trunc(b.end_interval_time)                                       as report_date,
 to_char(min(b.end_interval_time),'hh24:mi')                      as begin,
 to_char(max(b.end_interval_time),'hh24:mi')                      as end,
 count(distinct(PLAN_HASH_VALUE))                                 as phvs,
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
  --and executions_delta > 0
  and b.end_interval_time >= trunc(sysdate) - &2
  and (&3 = 0 or b.instance_number = &3)
group by sql_id, trunc(b.end_interval_time)
order by 2;
