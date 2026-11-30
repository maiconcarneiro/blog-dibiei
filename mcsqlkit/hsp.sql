/*
 Script......: hsp.sql
 Description.: History of a SQL_ID per day and plan hash value.
               Dispatches to awr/awr-hsp.sql or sp/sp-hsp.sql according to _REPO_TYPE (not supported with Statspack).
 Syntax......: @hsp <SQL_ID> <DAYS> <INST_ID>
 Parameters..: SQL_ID  - SQL identifier
               DAYS    - number of days to look back (from trunc(sysdate))
               INST_ID - instance number (0 = all instances)
 Example.....: @hsp c3bpu9sapxhpw 30 0
 Author......: Maicon Carneiro (dibiei.blog)
*/

@&_REPO_TYPE/&_REPO_TYPE-hsp.sql &1 &2 &3