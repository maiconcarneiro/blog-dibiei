/*
 script: sysstat-x2.sql
 author: Maicon Carneiro (dibiei.blog)

 description: Dispatcher for the x2 report: runs sp-sysstat-x2.sql or awr-sysstat-x2.sql according to the repository type defined in _REPO_TYPE (see use_awr.sql). Matrix (day x hour) with the per second rate of a SYSSTAT statistic per hour. Bytes are shown in MBytes, other values are divided by 1000.
 Source.: STATSPACK or AWR, depending on _REPO_TYPE
 inst_id = 0 for all instances (cluster), or the instance number.

 usage..: SQL> @sysstat-x2 <statistic> <days> <inst_id>
 example: SQL> @sysstat-x2 "redo size" 7 0
*/

@&_REPO_TYPE-sysstat-x2.sql "&1" &2 &3