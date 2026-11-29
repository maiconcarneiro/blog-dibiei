/*
 script: sysstat-s2.sql
 author: Maicon Carneiro (dibiei.blog)

 description: Dispatcher for the s2 report: runs sp-sysstat-s2.sql or awr-sysstat-s2.sql according to the repository type defined in _REPO_TYPE (see use_awr.sql). History of a SYSSTAT statistic per snapshot between two snapshot IDs: total, per second and per transaction.
 Source.: STATSPACK or AWR, depending on _REPO_TYPE
 inst_id = 0 for all instances (cluster), or the instance number.

 usage..: SQL> @sysstat-s2 <statistic> <begin_snap_id> <end_snap_id> <inst_id>
 example: SQL> @sysstat-s2 "physical read total bytes" 774 776 0
*/

@&_REPO_TYPE-sysstat-s2.sql "&1" &2 &3 &4