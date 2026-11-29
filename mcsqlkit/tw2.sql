/*
 Script......: tw2.sql
 Description.: Shows the SQL text of a SQL_ID from AWR (DBA_HIST_SQLTEXT) formatted by the
               FORMAT_SQL database function.
 Syntax......: @tw2 <SQL_ID>
 Parameters..: SQL_ID - SQL identifier
 Example.....: @tw2 g81cbrq5yamf5
 Notes.......: Requires a FORMAT_SQL function in the database (not provided by this kit).
 Author......: Maicon Carneiro (dibiei.blog)
*/

set feedback off
set heading off
set verify off
set linesize 1000
set long 999999
col sql_text format a500
select format_sql(sql_text) as sql_text from dba_hist_sqltext where sql_id='&1' and rownum=1;
set heading on
set feedback on
