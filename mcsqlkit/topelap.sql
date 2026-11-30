/*
 Script......: topelap.sql
 Description.: TOP 20 SQL statements by elapsed time (DB time) between two snapshots.
               Dispatches to awr/awr-topelap.sql or sp/sp-topelap.sql according to _REPO_TYPE.
 Syntax......: @topelap <BEGIN_SNAP> <END_SNAP> <INST_ID>
 Parameters..: BEGIN_SNAP - initial snapshot id
               END_SNAP   - final snapshot id
               INST_ID    - instance number (0 = all instances)
 Example.....: @topelap 1200 1210 0
 Author......: Maicon Carneiro (dibiei.blog)
*/

@&_REPO_TYPE/&_REPO_TYPE-topelap.sql &1 &2 &3