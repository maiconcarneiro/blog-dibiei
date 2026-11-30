/*
 Script......: topcpu.sql
 Description.: TOP 20 SQL statements by CPU time between two snapshots.
               Dispatches to awr/awr-topcpu.sql or sp/sp-topcpu.sql according to _REPO_TYPE.
 Syntax......: @topcpu <BEGIN_SNAP> <END_SNAP> <INST_ID>
 Parameters..: BEGIN_SNAP - initial snapshot id
               END_SNAP   - final snapshot id
               INST_ID    - instance number (0 = all instances)
 Example.....: @topcpu 1200 1210 0
 Author......: Maicon Carneiro (dibiei.blog)
*/

@&_REPO_TYPE/&_REPO_TYPE-topcpu.sql &1 &2 &3
promp