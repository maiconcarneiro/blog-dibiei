/*
 Script......: tw.sql
 Description.: Shows the SQL text (first 4000 chars) of a SQL_ID from AWR (DBA_HIST_SQLTEXT).
 Syntax......: @tw <SQL_ID>
 Parameters..: SQL_ID - SQL identifier
 Example.....: @tw g81cbrq5yamf5
 Author......: Maicon Carneiro (dibiei.blog)
*/

set feedback off
set heading off
set verify off
set linesize 1000
set long 999999
--select sql_text from dba_hist_sqltext where sql_id='&1' and rownum=1;
select dbms_lob.substr(sql_text,4000,1)  as sql_text from dba_hist_sqltext where sql_id='&1' and rownum=1;
set heading on
set feedback on
