/*
 Script......: stalist.sql
 Description.: Lists the SQL Tuning Advisor scheduler jobs created by sta.sql: running jobs
               (DBA_SCHEDULER_JOBS) and jobs completed in the last 2 days (DBA_SCHEDULER_JOB_LOG),
               with SQL_ID, task name, state/status and dates.
 Syntax......: @stalist
 Parameters..: none
 Example.....: @stalist
 Notes.......: Updated 19/10/2024
 Author......: Maicon Carneiro (dibiei.blog)
*/

set feedback off
SET PAGES 50
set linesize 400
COL JOB_NAME FORMAT A40
COL START_DATE FORMAT a20
COL STATUS FORMAT A15
COL STATE FORMAT A15
COL SQL_ID FORMAT A20
COL COMMENTS FORMAT A70
COL TASK_NAME FORMAT A15
COL LOG_DATE FORMAT A20

PROMP Running jobs:

SELECT lower(REGEXP_SUBSTR(JOB_NAME, '[^_]+_[^_]+_[^_]+_(.*)', 1, 1, NULL, 1)) AS SQL_ID, 
       REGEXP_SUBSTR(JOB_NAME, '^[^_]+_([^_]+_[^_]+)', 1, 1, NULL, 1) AS TASK_NAME,
       JOB_NAME,
       STATE, 
       TO_CHAR(START_DATE,'YYYY-MM-DD HH24:MI:SS') AS START_DATE,
       SUBSTR(COMMENTS,1,70) AS COMMENTS
FROM DBA_SCHEDULER_JOBS 
WHERE JOB_NAME LIKE 'STA%';

PROMP
PROMP Completed jobs:

SELECT lower(REGEXP_SUBSTR(JOB_NAME, '[^_]+_[^_]+_[^_]+_(.*)', 1, 1, NULL, 1)) AS SQL_ID, 
       REGEXP_SUBSTR(JOB_NAME, '^[^_]+_([^_]+_[^_]+)', 1, 1, NULL, 1) AS TASK_NAME, 
       JOB_NAME,
       TO_CHAR(LOG_DATE,'YYYY-MM-DD HH24:MI:SS') AS LOG_DATE,
       STATUS
FROM DBA_SCHEDULER_JOB_LOG 
WHERE JOB_NAME LIKE 'STA%' 
AND LOG_DATE >= SYSTIMESTAMP-2
ORDER BY LOG_ID DESC;

PROMP
