/*
 Script......: osstat.sql
 Description.: Day x hour matrix of an OS statistic captured by AWR (DBA_HIST_OSSTAT).
               Prompts for the aggregation type (avg, sum, max, min - default avg) and calls osstat_helper.sql.
 Syntax......: @osstat <STAT_NAME> <DAYS> <INST_ID>
 Parameters..: STAT_NAME - DBA_HIST_OSSTAT stat name (e.g. SYS_TIME, BUSY_TIME, LOAD)
               DAYS      - number of days back from today
               INST_ID   - instance number (0 = all instances)
 Example.....: @osstat SYS_TIME 30 1
 Created.....: Salvador-BA, 01/11/2024
 Author......: Maicon Carneiro (dibiei.blog)
*/

ACCEPT vOP CHAR PROMPT 'Aggregation type (avg|sum|max|min) [avg]: ' DEFAULT 'avg'

-- get the report info
column NODE new_value VNODE 
column OPERATION new_value vOPERATION 
column SNAME new_value vSNAME
SET termout off
SELECT CASE WHEN &3 = 0 THEN 'Cluster' ELSE instance_name || ' / ' || host_name END AS NODE,
       --CASE WHEN upper('&1') LIKE '%TIME%' THEN 'sum' ELSE 'avg' END AS OPERATION, 
       upper('&1') as SNAME
  FROM GV$INSTANCE 
 WHERE (&3 = 0 or inst_id = &3);

SET termout ON


-- report summary
PROMP
PROMP Metric....: OS statistics captured in AWR (&1)
PROMP Num. Days.: &2
PROMP Instance..: &VNODE
PROMP Type......: &vOP 
PROMP 
PROMP

-- run the script
@osstat_helper &vSNAME &2 &3 &vOP 