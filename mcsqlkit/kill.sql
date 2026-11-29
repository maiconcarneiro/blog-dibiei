/*
 Script......: kill.sql
 Description.: Generates (does not execute) ALTER SYSTEM KILL SESSION commands for the USER sessions
               in GV$SESSION that match a free WHERE filter.
 Syntax......: @kill "<FILTER>"
 Parameters..: FILTER - SQL predicate applied to GV$SESSION (enclose in double quotes)
 Example.....: @kill "username='SCOTT' and status='INACTIVE'"
 Author......: Maicon Carneiro (dibiei.blog)
*/

set verify off
set pages 0
set linesize 300
set feedback off
col comando format a250
promp
promp *************** Commands to Kill Sessions Based on Filter &1 *****************************
select 'ALTER SYSTEM KILL SESSION '''||b.SID||','||b.SERIAL#||',@'||b.INST_ID||''' immediate;' as comando
from gv$session b
where type = 'USER'
and &1
;
promp
set feedback on