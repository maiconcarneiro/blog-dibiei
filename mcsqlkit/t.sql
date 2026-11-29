/*
 Script......: t.sql
 Description.: Shows the full SQL text (SQL_FULLTEXT) of a SQL_ID from the cursor cache (GV$SQL).
 Syntax......: @t <SQL_ID>
 Parameters..: SQL_ID - SQL identifier
 Example.....: @t g81cbrq5yamf5
 Author......: Maicon Carneiro (dibiei.blog)
*/

set feedback off
set heading off
set verify off
set linesize 400
set long 999999
col sql_fulltext format a400
select sql_fulltext from gv$sql where sql_id='&1' and rownum=1;
set heading on
set feedback on
promp 