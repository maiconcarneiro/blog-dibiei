/*
 Script......: cputime.sql
 Description.: Matrix (day x hour) with the DB CPU time. Dispatches to awr/awr-cputime or sp/sp-cputime
               according to _REPO_TYPE.
 Syntax......: @cputime <DAYS> <INST_ID>
 Parameters..: DAYS       - number of days to report
               INST_ID    - instance number (0 = all instances)
 Example.....: @cputime 30 0
 Author......: Maicon Carneiro (dibiei.blog)
*/

@&_REPO_TYPE/&_REPO_TYPE-cputime.sql &1 &2