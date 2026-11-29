/*
 Script......: p.sql
 Description.: Execution plan of a cursor from DBMS_XPLAN.DISPLAY_CURSOR with the full format
               (ALL ALLSTATS LAST +OUTLINE +NOTE +PEEKED_BINDS +PROJECTION +ALIAS +COST +BYTES +PARALLEL +PARTITION).
 Syntax......: @p <SQL_ID> <CHILD_NUMBER>
 Parameters..: SQL_ID       - SQL identifier
               CHILD_NUMBER - cursor child number
 Example.....: @p c3bpu9sapxhpw 0
 Author......: Maicon Carneiro (dibiei.blog)
*/

SET LIN 1000
SET PAGESIZE 10000
SELECT * FROM table
 (DBMS_XPLAN.DISPLAY_CURSOR
   ( SQL_ID          => '&1', 
     CURSOR_CHILD_NO => &2, 
     FORMAT          => 'ALL ALLSTATS LAST +OUTLINE +NOTE +PEEKED_BINDS +PROJECTION +ALIAS +COST +BYTES +PARALLEL +PARTITION'
    )
 );

-- 'ALL ALLSTATS LAST +OUTLINE +NOTE +PEEKED_BINDS +PROJECTION +ALIAS +COST +BYTES +PARALLEL +PARTITION +REMOTE +ADAPTIVE'