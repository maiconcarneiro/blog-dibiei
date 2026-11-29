/*
 Script......: iops2.sql
 Description.: Physical IOPS and MBPS (read, write incl. redo, total) per AWR snapshot for the last N hours
               from DBA_HIST_SYSMETRIC_SUMMARY. Calls iops_helper.sql grouping by snap_id with the sum aggregation.
 Syntax......: @iops2 <HOURS> <INST_ID>
 Parameters..: HOURS   - number of hours back from sysdate
               INST_ID - instance number (0 = all instances)
 Example.....: @iops2 6 0
 Author......: Maicon Carneiro (dibiei.blog)
*/

@iops_helper snap_id &1/24 &2 sum