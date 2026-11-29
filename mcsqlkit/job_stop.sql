/*
 Script......: job_stop.sql
 Description.: Stops a running DBMS_SCHEDULER job.
 Syntax......: @job_stop <JOB_NAME>
 Parameters..: JOB_NAME - scheduler job name (optionally OWNER.JOB_NAME)
 Example.....: @job_stop APP.MY_JOB
 Author......: Maicon Carneiro (dibiei.blog)
*/

exec dbms_scheduler.stop_job(job_name=>'&1');