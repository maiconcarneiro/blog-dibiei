/*
 Script......: hsa.sql
 Description.: History of a SQL_ID per snapshot (executions and averages per execution).
               Dispatches to awr/awr-hsa.sql or sp/sp-hsa.sql according to _REPO_TYPE.
 Syntax......: @hsa <SQL_ID> <DAYS> <INST_ID>
 Parameters..: SQL_ID  - SQL identifier
               DAYS    - number of days to look back (from trunc(sysdate))
               INST_ID - instance number (0 = all instances)
 Example.....: @hsa c3bpu9sapxhpw 2 0
 Author......: Maicon Carneiro (dibiei.blog)
*/

@&_REPO_TYPE/&_REPO_TYPE-hsa.sql &1 &2 &3