/*
 Script......: waits.sql
 Description.: Matrix (day x hour) with the wait count of a wait event for the last N days.
               Dispatches to awr/awr-waits.sql or sp/sp-waits.sql according to _REPO_TYPE.
 Syntax......: @waits "<EVENT_NAME>" <DAYS> <INST_ID>
 Parameters..: EVENT_NAME - wait event name
               DAYS       - number of days to report
               INST_ID    - instance number (0 = all instances)
 Example.....: @waits "log file sync" 7 0
 Author......: Maicon Carneiro (dibiei.blog)
*/

@&_REPO_TYPE/&_REPO_TYPE-waits.sql '&1' &2 &3