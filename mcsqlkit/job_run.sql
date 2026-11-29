/*
 Script......: job_run.sql
 Description.: Runs a DBMS_SCHEDULER job in background (use_current_session = false).
 Syntax......: @job_run <JOB_NAME>
 Parameters..: JOB_NAME - scheduler job name (optionally OWNER.JOB_NAME)
 Example.....: @job_run APP.MY_JOB
 Author......: Maicon Carneiro (dibiei.blog)
*/

exec dbms_scheduler.run_job(job_name=>'&1', use_current_session=>false);