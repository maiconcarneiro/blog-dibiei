/*
 Script......: dbtime.sql
 Description.: Matrix (day x hour) with the DB Time. Dispatches to awr/awr-dbtime or sp/sp-dbtime
               according to _REPO_TYPE.
 Syntax......: @dbtime <DAYS> <INST_ID>
 Parameters..: DAYS       - number of days to report
               INST_ID    - instance number (0 = all instances)
 Example.....: @dbtime 30 0
 Author......: Maicon Carneiro (dibiei.blog)
*/

@&_REPO_TYPE/&_REPO_TYPE-dbtime.sql &1 &2