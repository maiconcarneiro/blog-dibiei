/*
 Script......: compare_plan.sql
 Description.: Compares two execution plans of a SQL ID stored in AWR using DBMS_XPLAN.COMPARE_PLANS
               (TEXT report, TYPICAL level, all sections).
 Syntax......: @compare_plan <SQL_ID> <PHV_REFERENCE> <PHV_COMPARE>
 Parameters..: SQL_ID        - SQL identifier
               PHV_REFERENCE - plan hash value used as reference
               PHV_COMPARE   - plan hash value to compare with
 Example.....: @compare_plan 7h35uxf5uhmm1 1388734953 2650541112
 Requirement.: Oracle 12.2 or later (DBMS_XPLAN.COMPARE_PLANS)
 Author......: Maicon Carneiro (dibiei.blog)
*/

VARIABLE v_rep CLOB
DECLARE
 vDBID number;
 vCON_DBID number;
BEGIN
  select dbid, con_dbid into vDBID, vCON_DBID from v$database;
  
  :v_rep := DBMS_XPLAN.COMPARE_PLANS
  ( 
    reference_plan    => awr_object('&1', vDBID, vCON_DBID, &2),
    compare_plan_list => plan_object_list(awr_object('&1', vDBID, vCON_DBID, &3) ),
    type              => 'TEXT', -- TEXT | HTML | XML
    level             => 'TYPICAL',  -- BASIC | TYPICAL | ALL
    section           => 'ALL'      -- ALL | SUMMARY | FINDINGS | PLANS | INFORMATION | ERRORS
    );
END;
/

SET PAGESIZE 50000
SET LONG 100000
SET LINESIZE 210
COL report FORMAT a200
SELECT :v_rep REPORT FROM DUAL;




