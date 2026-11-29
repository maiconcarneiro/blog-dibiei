/*
 Script......: xdisplay.sql
 Description.: Shows the execution plan of the last EXPLAIN PLAN in PLAN_TABLE (DBMS_XPLAN.DISPLAY).
 Syntax......: @xdisplay
 Parameters..: none
 Example.....: @xdisplay
 Author......: Maicon Carneiro (dibiei.blog)
*/

SET LINESIZE 130
SET PAGESIZE 0
SELECT * FROM TABLE(DBMS_XPLAN.DISPLAY);
