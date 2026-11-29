/*
 Script......: p2.sql
 Description.: Compact execution plan of a cursor from DBMS_XPLAN.DISPLAY_CURSOR
               (format allstats last +cost +predicate), without column headings.
 Syntax......: @p2 <SQL_ID> <CHILD_NUMBER>
 Parameters..: SQL_ID       - SQL identifier
               CHILD_NUMBER - cursor child number
 Example.....: @p2 c3bpu9sapxhpw 0
 Author......: Maicon Carneiro (dibiei.blog)
*/

SET HEAD OFF;
SET LIN 1000
SET PAGESIZE 10000
SELECT * FROM table(DBMS_XPLAN.DISPLAY_CURSOR(SQL_ID=>'&1', CURSOR_CHILD_NO=>&2, FORMAT=>'allstats last +cost +predicate'));

SET HEAD ON;