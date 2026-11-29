/*
 Script......: plan_disable.sql
 Description.: Disables a SQL Plan Baseline (ENABLED = NO): gets the SQL_HANDLE of the plan name
               and calls modify_baseline_helper.sql.
 Syntax......: @plan_disable <PLAN_NAME>
 Parameters..: PLAN_NAME - SQL Plan Baseline plan name
 Example.....: @plan_disable SQL_PLAN_7n6k2wj7aw0vb5c7a1e2f
 Created.....: 31/12/2023
 Author......: Maicon Carneiro (dibiei.blog)
*/

SET TERMOUT OFF
column sql_handle new_value f_handle
column plan_name new_value f_plan
select sql_handle, plan_name from dba_sql_plan_baselines where plan_name='&1';
SET TERMOUT ON;

@modify_baseline_helper &f_handle &f_plan ENABLED NO