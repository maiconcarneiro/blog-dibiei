/*
 Script......: sscan.sql
 Description.: Physical IO / optimized / total bytes statistics (MBytes) of one session from GV$SESSTAT,
               useful to check Exadata Smart Scan and cell offload efficiency.
 Syntax......: @sscan <SID> <INST_ID>
 Parameters..: SID     - session id
               INST_ID - instance number of the session
 Example.....: @sscan 1234 1
 Author......: Maicon Carneiro (dibiei.blog)
*/

set verify off
col mbytes format 999,999,999,999.99
select s.name, m.value/1024/1024 mbytes
from gv$sesstat m, v$sysstat s 
where m.statistic#=s.statistic# 
and (s.name like '%physical IO%' or s.name like '%optimized%' or s.name like 'physical%total bytes')
and m.sid = &1
and m.inst_id = &2;
