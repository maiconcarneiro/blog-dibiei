/*
 Script......: awr-snaps2.sql
 Description.: List of AWR snapshots of the current database from DBA_HIST_SNAPSHOT with the begin
               and end interval time of each snapshot.
 Syntax......: @awr-snaps2 <DAYS>
 Parameters..: DAYS       - number of days to report (since sysdate - DAYS)
 Example.....: @awr-snaps2 2
 Author......: Maicon Carneiro (dibiei.blog)
*/

set linesize 400
col dbid format 99999999999999
col snap_id format 9999999
col begin_interval_time format a20
col end_interval_time format a20
set feedback off;
alter session set nls_timestamp_format='yyyy-mm-dd hh24:mi:ss';
set feedback on;
SELECT dbid, snap_id,
       min(BEGIN_INTERVAL_TIME) BEGIN_INTERVAL_TIME,
       min(END_INTERVAL_TIME)  END_INTERVAL_TIME
  FROM DBA_HIST_SNAPSHOT
 WHERE END_INTERVAL_TIME >= (sysdate - &1)
   AND DBID = (select dbid from v$database)
 GROUP BY  dbid, snap_id
 ORDER By dbid, snap_id;