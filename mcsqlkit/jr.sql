/*
 Script......: jr.sql
 Description.: List Jobs running in DBMS_SCHEDULER and DBMS_JOBS
 Syntax......: @jr
 Parameters..: N/A
 Example.....: @jr
 Author......: Maicon Carneiro (dibiei.blog)
*/

PROMPT 
PROMPT Report: Jobs running in DBMS_SCHEDULER and DBMS_JOBS

PROMPT 
PROMPT ****************************************************************************************************************************
PROMPT => DBMS_SCHEDULER
PROMPT ****************************************************************************************************************************

-- dbms_scheduler
set lines 300
col owner format a20
col running_instance heading 'Running|Instance' format a8
col session_id heading 'Session|ID' format a8
col slave_process_id heading 'Slave|Process' format a10
col job_name format A40
col elapsed_time format a20
SELECT OWNER, 
       JOB_NAME,
       RUNNING_INSTANCE,
       SESSION_ID, 
       ELAPSED_TIME, 
       SLAVE_PROCESS_ID, 
       LOG_ID 
FROM DBA_SCHEDULER_RUNNING_JOBS
WHERE 1=1 
--AND OWNER NOT IN ('SYS')
;

-- dbms_jobs
PROMPT
PROMPT ****************************************************************************************************************************
PROMPT => DBMS_JOB
PROMPT ****************************************************************************************************************************

SELECT R.*, J.INTERVAL, J.WHAT 
FROM DBA_JOBS_RUNNING R
JOIN DBA_JOBS J ON R.JOB=J.JOB;

PROMPT