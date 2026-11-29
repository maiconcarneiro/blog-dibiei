/*
 Script......: tw_new.sql
 Description.: Spools the full SQL text of a SQL_ID from AWR (DBA_HIST_SQLTEXT) to the file
               sqltext_<SQL_ID>.sql in the current directory.
 Syntax......: @tw_new <SQL_ID>
 Parameters..: SQL_ID - SQL identifier
 Example.....: @tw_new g81cbrq5yamf5
 Author......: Maicon Carneiro (dibiei.blog)
*/

set feedback off
set heading off
set verify off


VAR v_sql_text CLOB;
DECLARE 
 vResult CLOB;
BEGIN
 select sql_text into vResult from dba_hist_sqltext where sql_id='&1' and rownum=1;
 :v_sql_text := vResult;
END;
/

spool sqltext_&1..sql
set long 1000000 longchunksize 1000000 linesize 200 head off feedback off echo off
PRINT :v_sql_text
spool off;

set heading on
set feedback on