/*
 Script......: hs.sql
 Description.: History of a SQL_ID per day (executions and averages per execution).
               Dispatches to awr/awr-hs.sql or sp/sp-hs.sql according to _REPO_TYPE.
 Syntax......: @hs <SQL_ID> <DAYS> <INST_ID>
 Parameters..: SQL_ID  - SQL identifier
               DAYS    - number of days to look back (from trunc(sysdate))
               INST_ID - instance number (0 = all instances)
 Example.....: @hs c3bpu9sapxhpw 30 0
 Author......: Maicon Carneiro (dibiei.blog)
*/

@&_REPO_TYPE/&_REPO_TYPE-hs.sql &1 &2 &3