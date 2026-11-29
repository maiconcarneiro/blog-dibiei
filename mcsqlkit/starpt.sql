/*
 Script......: starpt.sql
 Description.: Shows the SQL Tuning Advisor report (DBMS_SQLTUNE.REPORT_TUNING_TASK) of a
               tuning task owned by the current user.
 Syntax......: @starpt <TASK_NAME>
 Parameters..: TASK_NAME - SQL Tuning Advisor task name (e.g. created by sta.sql)
 Example.....: @starpt TASK_12345
 Author......: Maicon Carneiro (dibiei.blog)
*/

set long 1000000;
set longchunksize 1000
set pagesize 10000
set linesize 1000
set heading off
select dbms_sqltune.report_tuning_task(
    task_name=> UPPER('&1'), 
    OWNER_NAME=> UPPER(USER) 
) as task_output 
from dual;
set heading on;