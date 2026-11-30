/*
 Script......: he.sql
 Description.: History of a wait event per day (waits and average wait time).
               Dispatches to awr/awr-he.sql or sp/sp-he.sql according to _REPO_TYPE.
 Syntax......: @he <EVENT_NAME> <DAYS> <INST_ID>
 Parameters..: EVENT_NAME - wait event name (use double quotes when it has spaces)
               DAYS       - number of days to look back (from trunc(sysdate))
               INST_ID    - instance number (0 = all instances)
 Example.....: @he "log file sync" 7 0
 Author......: Maicon Carneiro (dibiei.blog)
*/

@&_REPO_TYPE/&_REPO_TYPE-he.sql '&1' &2 &3