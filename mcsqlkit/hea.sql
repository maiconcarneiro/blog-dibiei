/*
 Script......: hea.sql
 Description.: History of a wait event per snapshot (waits and average wait time) for the last N hours.
               Dispatches to awr/awr-hea.sql or sp/sp-hea.sql according to _REPO_TYPE.
 Syntax......: @hea <EVENT_NAME> <HOURS> <INST_ID>
 Parameters..: EVENT_NAME - wait event name (use double quotes when it has spaces)
               HOURS      - number of hours to look back
               INST_ID    - instance number (0 = all instances)
 Example.....: @hea "log file sync" 12 0
 Author......: Maicon Carneiro (dibiei.blog)
*/

@&_REPO_TYPE/&_REPO_TYPE-hea.sql '&1' &2 &3