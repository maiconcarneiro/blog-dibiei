--
-- Get the start and end date of the specified AWR snapshot interval
-- The end_interval_time is always used with AWR filters instead of begin_interval_time
-- Last reviewed on 2026-11-28
-- Maicon Carneiro (dibiei.blog)
--
column START_DATE new_value _START_DATE
column END_DATE   new_value _END_DATE
SET TERMOUT OFF
SELECT TO_CHAR(min(end_interval_time), 'YYYY-MM-DD HH24:MI') AS START_DATE,
       TO_CHAR(max(end_interval_time) ,'YYYY-MM-DD HH24:MI') AS END_DATE
FROM dba_hist_snapshot
WHERE SNAP_ID IN (&1, &2);
SET termout ON