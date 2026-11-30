/*
 Script......: execs.sql
 Description.: Matrix (day x hour) with the execution count of a SQL_ID.
               Dispatches to awr/awr-execs.sql or sp/sp-execs.sql according to _REPO_TYPE.
 Syntax......: @execs <SQL_ID> <DAYS> <INST_ID>
 Parameters..: SQL_ID  - SQL identifier
               DAYS    - number of days to look back (from trunc(sysdate))
               INST_ID - instance number (0 = all instances)
 Example.....: @execs c3bpu9sapxhpw 10 0
 Author......: Maicon Carneiro (dibiei.blog)
*/

@&_REPO_TYPE/&_REPO_TYPE-execs.sql &1 &2 &3