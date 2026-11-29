/*
 Script......: iops.sql
 Description.: Daily physical IOPS and MBPS (read, write incl. redo, total) from DBA_HIST_SYSMETRIC_SUMMARY.
               Calls iops_helper.sql grouping by day with the sum aggregation.
 Syntax......: @iops <DAYS> <INST_ID>
 Parameters..: DAYS    - number of days back from sysdate
               INST_ID - instance number (0 = all instances)
 Example.....: @iops 7 0
 Author......: Maicon Carneiro (dibiei.blog)
*/

@iops_helper begin_time &1 &2 sum