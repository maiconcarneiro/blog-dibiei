/*
 Script......: hsp_io.sql
 Description.: IO metrics history per day for a SQL_ID from AWR (DBA_HIST_SQLSTAT), per execution: disk
               reads, IO wait, buffer gets, Exadata offload eligible/interconnect/return bytes, physical
               and optimized read requests, CC/AP waits, CPU and elapsed time.
 Syntax......: @hsp_io <SQL_ID> <DAYS> <INST_ID>
 Parameters..: SQL_ID  - SQL identifier
               DAYS    - number of days to look back (from trunc(sysdate))
               INST_ID - instance number (0 = all instances)
 Example.....: @hsp_io c3bpu9sapxhpw 30 0
 Notes.......: DAYS and INST_ID are only shown in the summary, the day/instance filters
               are commented out (whole AWR retention, all instances)
 Author......: Maicon Carneiro (dibiei.blog)
*/

column NODE new_value VNODE 
column CNAME new_value VCNAME 
SET termout off
SELECT LISTAGG(instance_name, ',') WITHIN GROUP (ORDER BY inst_id) AS NODE FROM GV$INSTANCE WHERE (&3 = 0 or inst_id = &3);
SELECT sys_context('USERENV','CON_NAME') as CNAME FROM dual;
SET termout ON

PROMP
PROMP Metric....: History of IO metrics for SQL ID (AWR) 
PROMP SQL ID....: &1
PROMP Qt. Days..: &2
PROMP Instance..: &VNODE
PROMP

SET FEEDBACK OFF
ALTER SESSION SET NLS_DATE_FORMAT='YYYY-MM-DD';
SET VERIFY OFF
SET PAGES 50
set linesize 400
SET FEEDBACK ON

col con_id         HEADING "Con|ID"                format 999
col report_date    HEADING "Date"                  format a10
col min_time       HEADING "Min|hh:mi"             format a6
col max_time       HEADING "Max|hh:mi"             format a6
col Buffer_Gets    HEADING "Buffer Gets"     format 999,999,999.99
col Elapsed_Time   HEADING "Elapsed | Time (ms)" format 999,999,999.99
col Execs          HEADING "Execs"                 format 999,999,999,999
col Disk_Reads     HEADING "Disk Reads"      format 999,999,999.99
col io_mbytes      HEADING "IO MBPS"         format 999,999,999.99
col rows_processed HEADING "Rows"  format 999,999,999,999.99
col iowait_delta   HEADING "IO Wait (ms)"      format 999,999.99
col CPU_Time       HEADING "CPU Time (ms)"     format 999,999,999.99
col sql_id         HEADING  "SQL Id"               format a18
col plan_hash_value HEADING "Plan|Hash Value"      format 99999999999999
col io_off_elig_bytes HEADING "IO Offload|Elig (MB)" format 999,999,999.99
col io_interconnect_bytes HEADING "IO Interconnect| (MB)" format 999,999,999.99
col phy_reads_reqs HEADING "Physical|Reads Req" format 999,999,999.99
col opt_phy_reads_reqs HEADING "Optimized Physical|Reads Req" format 999,999,999.99
col cell_uncompressed_bytes HEADING "Cell|Uncompressed (MB)" format 999,999,999.99
col io_offload_return_bytes HEADING "IO Offload|Return (MB)" format 999,999,999.99
col CCWAIT         HEADING "CC Wait (ms)"        format 999,999.99
col APWAIT         HEADING "AP Wait (ms)"        format 999,999.99
select --plan_hash_value                                                                 as plan_hash_value,
       trunc(b.end_interval_time)                                                      as report_date,
       to_char(min(b.end_interval_time),'hh24:mi')                                     as min_time,
       to_char(max(b.end_interval_time),'hh24:mi')                                     as max_time,
       sum(executions_delta)                                                           as Execs,
       sum(disk_reads_delta)                       / greatest(sum(executions_delta),1) as Disk_Reads,
       sum(io_interconnect_bytes_delta/1024/1024)  / greatest(sum(executions_delta),1) as io_mbytes,
       sum(iowait_delta/1000)                      / greatest(sum(executions_delta),1) as iowait_delta,
       sum(buffer_gets_delta)                      / greatest(sum(executions_delta),1) as Buffer_Gets,
       sum(io_offload_elig_bytes_delta)/1024/1024  / greatest(sum(executions_delta),1) as io_off_elig_bytes,
       sum(IO_INTERCONNECT_BYTES_DELTA)/1024/1024   / greatest(sum(executions_delta),1) as io_interconnect_bytes,
       sum(physical_read_requests_delta)          / greatest(sum(executions_delta),1) as phy_reads_reqs,
       sum(optimized_physical_reads_delta)         / greatest(sum(executions_delta),1) as opt_phy_reads_reqs,
       sum(cell_uncompressed_bytes_delta)/1024/1024  / greatest(sum(executions_delta),1) as cell_uncompressed_bytes,
       sum(IO_OFFLOAD_RETURN_BYTES_DELTA)/1024/1024  / greatest(sum(executions_delta),1) as io_offload_return_bytes,
       sum(CCWAIT_DELTA)/1000  / greatest(sum(executions_delta),1) as CCWAIT,
       sum(APWAIT_DELTA)/1000  / greatest(sum(executions_delta),1) as APWAIT, 
       sum(cpu_time_delta/1000)                    / greatest(sum(executions_delta),1) as CPU_Time,
       sum(elapsed_time_delta/1000)                / greatest(sum(executions_delta),1) as Elapsed_Time
from dba_hist_sqlstat a
join dba_hist_snapshot b on (a.dbid = b.dbid and a.snap_id = b.snap_id and a.instance_number = b.instance_number)
where 1=1
and sql_id in ('&1')
-- and executions_delta > 0
--and b.end_interval_time >= trunc(sysdate) - &2
--and (&3 = 0 or b.instance_number = &3)
--and b.dbid = (&_SUBQUERY_DBID)
group by trunc(b.end_interval_time)
order by report_date;