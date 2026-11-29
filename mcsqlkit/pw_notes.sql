/*
 Script......: pw_notes.sql
 Description.: Shows, for each AWR plan of a SQL_ID (DBA_HIST_SQL_PLAN), whether it is an adaptive plan
               (adaptive_plan info parsed from OTHER_XML).
 Syntax......: @pw_notes <SQL_ID>
 Parameters..: SQL_ID - SQL id to check
 Example.....: @pw_notes a6gfw65g1ggum
 Author......: Maicon Carneiro (dibiei.blog)
*/

set linesize 400
col sql_id format a15
col plan_hash_value HEADING "Plan|Hash Value"  format 99999999999999
col adaptive_plan  HEADING "Is|Adaptive?" format a10
SELECT p.sql_id, p.plan_hash_value, x.adaptive_plan
FROM dba_hist_sql_plan p,
     XMLTABLE('/other_xml/info[@type="adaptive_plan"]' 
              PASSING XMLTYPE(p.other_xml) 
              COLUMNS adaptive_plan VARCHAR2(10) PATH 'text()') x
WHERE p.other_xml IS NOT NULL
and sql_id = '&1';