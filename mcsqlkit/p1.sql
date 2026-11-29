/*
 Script......: p1.sql
 Description.: Execution plan of a cursor from DBMS_XPLAN.DISPLAY_CURSOR (format ALL allstats +OUTLINE +PEEKED_BINDS).
 Syntax......: @p1 <SQL_ID> <CHILD_NUMBER>
 Parameters..: SQL_ID       - SQL identifier
               CHILD_NUMBER - cursor child number
 Example.....: @p1 c3bpu9sapxhpw 0
 Author......: Maicon Carneiro (dibiei.blog)
*/

SET LIN 1000
SET PAGESIZE 10000
SELECT * FROM table(DBMS_XPLAN.DISPLAY_CURSOR(SQL_ID=>'&1', CURSOR_CHILD_NO=>&2, FORMAT=>'ALL allstats +OUTLINE +PEEKED_BINDS'));
