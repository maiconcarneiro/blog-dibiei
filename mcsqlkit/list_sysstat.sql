/*
 Script......: list_sysstat.sql
 Description.: Searches V$STATNAME for statistic names matching a pattern (class, statistic# and name).
 Syntax......: @list_sysstat <PATTERN>
 Parameters..: PATTERN - part of the statistic name (case-insensitive)
 Example.....: @list_sysstat redo
 Author......: Maicon Carneiro (dibiei.blog)
*/

set linesize 200
set pages 50
col class format 9999
col statistic# format 99999
col name format a80
select class, statistic#, name 
from v$statname
where name like lower('%&1%')
order by name;