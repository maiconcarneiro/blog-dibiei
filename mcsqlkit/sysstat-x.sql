/*
 Script......: sysstat-x.sql
 Description.: Matrix (day x hour) with the total of a SYSSTAT statistic per hour (bytes shown in
               MBytes, other values divided by 1000).
               Dispatches to awr/awr-sysstat-x.sql or sp/sp-sysstat-x.sql according to _REPO_TYPE (see use_awr.sql).
 Syntax......: @sysstat-x <STAT_NAME> <DAYS> <INST_ID>
 Parameters..: STAT_NAME - statistic name (double quotes if it has spaces)
               DAYS      - number of days to report
               INST_ID   - instance number (0 = all instances)
 Example.....: @sysstat-x "physical read total bytes" 7 0
 Author......: Maicon Carneiro (dibiei.blog)
*/

@&_REPO_TYPE/&_REPO_TYPE-sysstat-x.sql "&1" &2 &3