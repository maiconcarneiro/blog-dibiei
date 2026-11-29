/*
 Script......: bind.sql
 Description.: Captured bind variables of a SQL ID from GV$SQL_BIND_CAPTURE: child, bind name, datatype,
               value and last captured time.
 Syntax......: @bind <SQL_ID>
 Parameters..: SQL_ID     - SQL identifier
 Example.....: @bind 7h35uxf5uhmm1
 Author......: Maicon Carneiro (dibiei.blog)
*/

set linesize 400
set pages 100
col inst_id format 99
col name format a30
col DATATYPE_STRING format a30
col VALUE_STRING format a30
col LAST_CAPTURED format a30
SELECT INST_ID, CHILD_NUMBER, NAME, DATATYPE_STRING,VALUE_STRING, to_char(LAST_CAPTURED,'yyyy-mm-dd hh24:mi:ss') as LAST_CAPTURED
FROM GV$SQL_BIND_CAPTURE
WHERE 1=1
AND SQL_ID='&1'
ORDER BY INST_ID, CHILD_NUMBER, NAME;
