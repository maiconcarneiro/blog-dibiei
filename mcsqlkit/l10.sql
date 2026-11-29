/*
 Script......: l10.sql
 Description.: Top SQL_IDs from ASH in the last 10 minutes.
               Samples (seconds), average active sessions and % per SQL_ID from GV$ACTIVE_SESSION_HISTORY.
 Syntax......: @l10
 Parameters..: none
 Example.....: @l10
 Author......: Maicon Carneiro (dibiei.blog)
*/

set verify off
set feedback on
set linesize 400
set pages 50
col seconds      heading "Seconds"     format 999,999,990
col aas          heading "AAS"         format 9,990.9
col pct_total    heading "% This"      format 990.0
col first_seen   heading "First Seen"  format a19
col last_seen    heading "Last Seen"   format a19
col sql_id       heading "SQL Id"      format a15

select * from (
select count(*)                                                  as seconds,
       round(count(*) / 600, 1)                                  as aas,
       round(ratio_to_report(count(*)) over () * 100, 1)         as pct_total,
       sql_id,
       to_char(min(sample_time), 'yyyy-mm-dd hh24:mi:ss')        as first_seen,
       to_char(max(sample_time), 'yyyy-mm-dd hh24:mi:ss')        as last_seen
  from gv$active_session_history
 where sample_time >= sysdate - 10/1440
 group by sql_id
 order by seconds desc
)
where rownum <= 20;
