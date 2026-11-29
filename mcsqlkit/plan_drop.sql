/*
 Script......: plan_drop.sql
 Description.: Drops a SQL Plan Baseline using DBMS_SPM.DROP_SQL_PLAN_BASELINE and prints the number of plans dropped.
 Syntax......: @plan_drop <SQL_HANDLE> <PLAN_NAME>
 Parameters..: SQL_HANDLE - SQL handle of the baseline
               PLAN_NAME  - plan name of the baseline
 Example.....: @plan_drop SQL_7a1b2c3d4e5f6a7b SQL_PLAN_7n6k2wj7aw0vb5c7a1e2f
 Author......: Maicon Carneiro (dibiei.blog)
*/

DECLARE
  v_dropped_plans number;
BEGIN
  v_dropped_plans := DBMS_SPM.DROP_SQL_PLAN_BASELINE (
   sql_handle => '&1',
   plan_name  => '&2'
);
  DBMS_OUTPUT.PUT_LINE('dropped ' || v_dropped_plans || ' plans');
END;
/