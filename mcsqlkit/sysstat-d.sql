/*
 script: sysstat-d.sql
 author: Maicon Carneiro (dibiei.blog)

 description: Dispatcher for the d report: runs sp-sysstat-d.sql or awr-sysstat-d.sql according to the repository type defined in _REPO_TYPE (see use_awr.sql). History of a SYSSTAT statistic per day: total, per second and per transaction.
 Source.: STATSPACK or AWR, depending on _REPO_TYPE
 inst_id = 0 for all instances (cluster), or the instance number.

 usage..: SQL> @sysstat-d <statistic> <days> <inst_id>
 example: SQL> @sysstat-d "user commits" 7 0
*/

@&_REPO_TYPE-sysstat-d.sql "&1" &2 &3