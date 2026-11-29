/*
 Script......: chp.sql
 Description.: Execution plan (DBMS_XPLAN.DISPLAY_CURSOR via p.sql) of a child cursor of the last SQL ID
               used in ch.sql or ds.sql (_LAST_SQL_ID).
 Syntax......: @chp <CHILD_NUMBER>
 Parameters..: CHILD_NUMBER - child cursor number
 Example.....: @chp 0
 Author......: Maicon Carneiro (dibiei.blog)
*/

@p &_LAST_SQL_ID &1