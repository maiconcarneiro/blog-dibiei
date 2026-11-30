/*
 Script......: sysstat-s.sql
 Description.: History of a SYSSTAT statistic per snapshot over the last N hours: total, per second
               and per transaction (bytes shown in MBytes).
               Dispatches to awr/awr-sysstat-s.sql or sp/sp-sysstat-s.sql according to _REPO_TYPE (see use_awr.sql).
 Syntax......: @sysstat-s <STAT_NAME> <HOURS> <INST_ID>
 Parameters..: STAT_NAME - statistic name (double quotes if it has spaces)
               HOURS     - number of hours to report
               INST_ID   - instance number (0 = all instances)
 Example.....: @sysstat-s "physical read total bytes" 6 1
 Author......: Maicon Carneiro (dibiei.blog)
*/

@&_REPO_TYPE/&_REPO_TYPE-sysstat-s.sql "&1" &2 &3