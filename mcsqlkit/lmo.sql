/*
 Script......: lmo.sql
 Description.: List Modified Objects. Lists all objects referenced by the execution plans of a SQL ID
               (cursor cache and AWR) with the object type, creation time and last DDL time.
               Useful to check if a table or index was changed (DDL, stats gathering, etc) around the time of a plan change.
 Syntax......: @lmo <SQL_ID>
 Parameters..: SQL_ID - SQL identifier
 Example.....: @lmo c3bpu9sapxhpw
 Source......: GV$SQL_PLAN + DBA_HIST_SQL_PLAN + DBA_OBJECTS
 Note........: Views are not listed, only the objects that appear in the plan. Run login.sql first (_SUBQUERY_DBID).
 Author......: Maicon Carneiro (dibiei.blog)
*/

set verify off
set feedback off
set linesize 300
set pages 100
alter session set nls_date_format='yyyy-mm-dd hh24:mi';

col owner         heading 'Owner'          format a25
col object_name   heading 'Object Name'    format a40
col object_type   heading 'Object Type'    format a20
col created       heading 'Created'        format a16
col last_ddl_time heading 'Last DDL Time'  format a16
col days_since_ddl heading 'Days Since|Last DDL' format 999,990
col plan_source   heading 'Plan Source'    format a11

PROMP
PROMP Report....: Objects referenced by the SQL ID plans
PROMP SQL ID....: &1
PROMP

set feedback on

with plan_objects as (
  select object_owner as owner, object_name, 1 as in_cursor, 0 as in_awr
    from gv$sql_plan
   where sql_id = '&1'
     and object_name is not null
     and object_owner is not null
  union all
  select object_owner, object_name, 0, 1
    from dba_hist_sql_plan
   where sql_id = '&1'
     and dbid = (&_SUBQUERY_DBID)
     and object_name is not null
     and object_owner is not null
),
plan_objects_grp as (
  select owner, object_name, max(in_cursor) as in_cursor, max(in_awr) as in_awr
    from plan_objects
   group by owner, object_name
)
select p.owner,
       p.object_name,
       o.object_type,
       o.created,
       o.last_ddl_time,
       round(sysdate - o.last_ddl_time, 1) as days_since_ddl,
       case when p.in_cursor = 1 and p.in_awr = 1 then 'CURSOR+AWR'
            when p.in_cursor = 1 then 'CURSOR'
            else 'AWR'
       end as plan_source
  from plan_objects_grp p
  left join dba_objects o on (o.owner = p.owner and o.object_name = p.object_name and o.subobject_name is null)
 order by o.last_ddl_time desc nulls last, p.owner, p.object_name;
