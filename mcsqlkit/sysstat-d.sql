/*
 Script......: sysstat-d.sql
 Description.: History of a SYSSTAT statistic per day: total, per second and per transaction.
               Dispatches to awr/awr-sysstat-d.sql or sp/sp-sysstat-d.sql according to _REPO_TYPE (see use_awr.sql).
 Syntax......: @sysstat-d <STAT_NAME> <DAYS> <INST_ID>
 Parameters..: STAT_NAME - statistic name (double quotes if it has spaces)
               DAYS      - number of days to report
               INST_ID   - instance number (0 = all instances)
 Example.....: @sysstat-d "user commits" 7 0
 Author......: Maicon Carneiro (dibiei.blog)
*/

@&_REPO_TYPE/&_REPO_TYPE-sysstat-d.sql "&1" &2 &3