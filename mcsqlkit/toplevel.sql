/*
 Script......: toplevel.sql
 Description.: TOP 20 SQL_IDs (by ASH sample count) executed under a top level SQL_ID (e.g. a PL/SQL
               call) in the last N days, from GV$ACTIVE_SESSION_HISTORY and DBA_HIST_ACTIVE_SESS_HISTORY.
 Syntax......: @toplevel <TOP_LEVEL_SQL_ID> <DAYS>
 Parameters..: TOP_LEVEL_SQL_ID - SQL_ID of the top level call (e.g. PL/SQL block)
               DAYS             - number of days back (fraction allowed)
 Example.....: @toplevel 8xyz12abc34de 1
 Author......: Rodrigo Gonçalves
 Adapted by..: Maicon Carneiro (dibiei.blog)
*/

SELECT * FROM (
SELECT sql_id, count(*) 
FROM GV$ACTIVE_SESSION_HISTORY 
where sample_time >= (sysdate-&2)
and top_level_sql_id = '&1'
group by sql_id order by 2 desc
) WHERE ROWNUM <= 20;

SELECT * FROM (
SELECT sql_id, count(*) 
FROM DBA_HIST_ACTIVE_SESS_HISTORY
where sample_time >= (sysdate-&2)
and top_level_sql_id = '&1'
group by sql_id order by 2 desc
) WHERE ROWNUM <= 20;