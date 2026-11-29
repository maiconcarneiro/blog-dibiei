/*
 Script......: stascript.sql
 Description.: Generates the SQL script with the recommendations of a SQL Tuning Advisor task
               owned by the current user (DBMS_SQLTUNE.SCRIPT_TUNING_TASK).
 Syntax......: @stascript <TASK_NAME>
 Parameters..: TASK_NAME - SQL Tuning Advisor task name (case sensitive)
 Example.....: @stascript TASK_12345
 Author......: Maicon Carneiro (dibiei.blog)
*/

set long 1000;
set longchunksize 1000
set pagesize 10000
set linesize 1000
set heading off
SELECT DBMS_SQLTUNE.SCRIPT_TUNING_TASK(owner_name=>USER, task_name=> '&1') AS script FROM dual;
set heading on;