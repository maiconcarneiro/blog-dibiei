/*
 script: sysstat-s.sql
 author: Maicon Carneiro (dibiei.blog)

 description: Dispatcher for the s report: runs sp-sysstat-s.sql or awr-sysstat-s.sql according to the repository type defined in _REPO_TYPE (see use_awr.sql). History of a SYSSTAT statistic per snapshot over the last N hours: total, per second and per transaction. Bytes are shown in MBytes.
 Source.: STATSPACK or AWR, depending on _REPO_TYPE
 inst_id = 0 for all instances (cluster), or the instance number.

 usage..: SQL> @sysstat-s <statistic> <hours> <inst_id>
 example: SQL> @sysstat-s "physical read total bytes" 6 1
*/

@&_REPO_TYPE-sysstat-s.sql "&1" &2 &3