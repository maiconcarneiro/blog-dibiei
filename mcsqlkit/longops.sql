/*
 Script......: longops.sql
 Description.: Active long operations from GV$SESSION_LONGOPS with start time, elapsed minutes,
               minutes remaining and percent of work done.
 Syntax......: @longops
 Parameters..: none
 Example.....: @longops
 Author......: Maicon Carneiro (dibiei.blog)
*/

set linesize 300
set pagesize 500
col sid format 99999
col target format a40
col start_time format a20
col elapsed format 999,999,999,999.99
col min_remaining format 999,999,999,999.99
col work format 999.99
col message format a100
select inst_id,
       sid,
       target,
       to_char(start_time,'yyyy-mm-dd hh24:mi:ss') start_time,
       elapsed_seconds/60 elapsed,
       round(time_remaining/60,2) "min_remaining",
       round(sofar/totalwork*100,2) as work,
       message
from gv$session_longops 
where time_remaining > 0;