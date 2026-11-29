/*
 Script......: ashline.sql
 Description.: ASH activity of the last hour by SQL plan line id and operation for a given
               SQL_ID, plan hash value and child number, from GV$ACTIVE_SESSION_HISTORY.
 Syntax......: @ashline <SQL_ID> <PLAN_HASH_VALUE> <CHILD_NUMBER>
 Parameters..: SQL_ID          - SQL identifier
               PLAN_HASH_VALUE - plan hash value of the cursor
               CHILD_NUMBER    - child cursor number
 Example.....: @ashline 7h35uxf5uhmm1 1388734953 0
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
col sql_plan_line_id   heading "Plan|Line"   format 99999
col sql_plan_operation heading "Operation"   format a30
col sql_plan_options   heading "Options"     format a30
col event              heading "Event"       format a40

select * from (
select count(*)                                                  as seconds,
       round(count(*) / 3600, 1)                                 as aas,
       round(ratio_to_report(count(*)) over () * 100, 1)         as pct_total,
       sql_plan_line_id,
       sql_plan_operation,
       sql_plan_options,
       nvl(event, 'ON CPU')                                      as event,
       to_char(min(sample_time), 'yyyy-mm-dd hh24:mi:ss')        as first_seen,
       to_char(max(sample_time), 'yyyy-mm-dd hh24:mi:ss')        as last_seen
  from gv$active_session_history
 where sample_time >= sysdate - 1/24
   and sql_id = '&1'
   and sql_plan_hash_value = &2
   and sql_child_number = &3
 group by sql_plan_line_id, sql_plan_operation, sql_plan_options, nvl(event, 'ON CPU')
 order by seconds desc
)
where rownum <= 20;
