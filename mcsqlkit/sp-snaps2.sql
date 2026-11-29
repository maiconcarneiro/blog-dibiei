/*
 Script......: sp-snaps2.sql
 Description.: Lists the STATSPACK snapshots (STATS$SNAPSHOT) taken in the last N hours with dbid, snap_id
               and snapshot time.
 Syntax......: @sp-snaps2 <HOURS>
 Parameters..: HOURS - number of hours
 Example.....: @sp-snaps2 24
 Author......: Maicon Carneiro (dibiei.blog)
*/

set feedback off;
alter session set nls_date_format='yyyy-mm-dd hh24:mi:ss';
set feedback on;
SELECT dbid, 
       snap_id,
       min(SNAP_TIME) as end_snap
 FROM STATS$SNAPSHOT
 WHERE SNAP_TIME >= sysdate - &1/24
GROUP BY dbid, 
         snap_id
ORDER BY 1,2;
