/*
 Script......: plan_list.sql
 Description.: Lists SQL Plan Baselines, SQL Profiles and plans in memory for a SQL_ID using its exact matching
               signature (from GV$SQL). Calls plan_list2.sql.
 Syntax......: @plan_list <SQL_ID>
 Parameters..: SQL_ID - SQL identifier (must be in the cursor cache)
 Example.....: @plan_list c3bpu9sapxhpw
 Author......: Maicon Carneiro (dibiei.blog)
*/

PROMP SQL_ID....: &1
SET FEEDBACK OFF
SET VERIFY OFF
SET TERMOUT OFF;
COL exact_matching_signature NEW_VALUE signature_value format 999999999999999999999999999999
select distinct exact_matching_signature 
  from gv$sql 
 where sql_id='&1';

SET TERMOUT ON;

@plan_list2 &signature_value