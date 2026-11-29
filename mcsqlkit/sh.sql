/*
 Script......: sh.sql
 Description.: Active user sessions from GV$SESSION whose MACHINE matches a pattern: SID, machine, user,
               module, SQL_ID, last execution start and current event.
 Syntax......: @sh <MACHINE>
 Parameters..: MACHINE - text searched in MACHINE (LIKE %text%)
 Example.....: @sh appserver01
 Author......: Maicon Carneiro (dibiei.blog)
*/

set verify off
set pagesize 1000
set linesize 300
col n format 99
col sid format 999999
col serial# format 99999
col machine format a30 trunc
col osuser format a20 trunc
col username format a20 trunc
col program format a40 trunc
col status format a10 trunc
col last_time format a20
col event format a40 trunc
col snap format a12
col module format a30 trunc
select inst_id n, 
sid, 
serial#, 
machine, 
username,
--osuser,
module, 
--program, 
--status, 
sql_id,
--to_char(logon_time,'yyyy-mm-dd hh24:mi:ss') as last_time, 
to_char(NVL(SQL_EXEC_START,PREV_EXEC_START),'yyyy-mm-dd hh24:mi:ss') as last_time, 
event
from gv$session s
where 1=1
and type = 'USER'
and status = 'ACTIVE'
and machine LIKE '%&1%'
order by s.logon_time;
