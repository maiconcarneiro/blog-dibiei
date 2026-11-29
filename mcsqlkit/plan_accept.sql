/*
 Script......: plan_accept.sql
 Description.: Accepts a SQL Plan Baseline: gets the SQL_HANDLE of the plan name and runs
               DBMS_SPM.EVOLVE_SQL_PLAN_BASELINE with VERIFY=NO and COMMIT=YES (skips the verification step).
 Syntax......: @plan_accept <PLAN_NAME>
 Parameters..: PLAN_NAME - SQL Plan Baseline plan name
 Example.....: @plan_accept SQL_PLAN_7n6k2wj7aw0vb5c7a1e2f
 Created.....: 18/01/2023
 Author......: Maicon Carneiro (dibiei.blog)
*/

SET TERMOUT OFF
column sql_handle new_value f_handle
column plan_name new_value f_plan
select sql_handle, plan_name from dba_sql_plan_baselines where plan_name='&1';
SET TERMOUT ON;

PROMP
PROMP This procedure can take a few minutes...
PROMP

SET SERVEROUTPUT ON
SET LONG 10000
DECLARE
 report clob;
BEGIN
report := dbms_spm.evolve_sql_plan_baseline (
 '&f_handle',
 '&f_plan',
  VERIFY=>'NO' ,
  COMMIT=>'YES'
  );
DBMS_OUTPUT.PUT_LINE(report);
END;
/