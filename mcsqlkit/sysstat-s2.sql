/*
 Script......: sysstat-s2.sql
 Description.: History of a SYSSTAT statistic per snapshot between two snapshot ids: total,
               per second and per transaction.
               Dispatches to awr/awr-sysstat-s2.sql or sp/sp-sysstat-s2.sql according to _REPO_TYPE (see use_awr.sql).
 Syntax......: @sysstat-s2 <STAT_NAME> <BEGIN_SNAP> <END_SNAP> <INST_ID>
 Parameters..: STAT_NAME  - statistic name (double quotes if it has spaces)
               BEGIN_SNAP - initial snapshot id
               END_SNAP   - final snapshot id
               INST_ID    - instance number (0 = all instances)
 Example.....: @sysstat-s2 "physical read total bytes" 774 776 0
 Author......: Maicon Carneiro (dibiei.blog)
*/

@&_REPO_TYPE/&_REPO_TYPE-sysstat-s2.sql "&1" &2 &3 &4