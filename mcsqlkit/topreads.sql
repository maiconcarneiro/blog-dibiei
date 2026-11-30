/*
 Script......: topreads.sql
 Description.: TOP 20 SQL statements by physical (disk) reads between two snapshots.
               Dispatches to awr/awr-topreads.sql or sp/sp-topreads.sql according to _REPO_TYPE.
 Syntax......: @topreads <BEGIN_SNAP> <END_SNAP> <INST_ID>
 Parameters..: BEGIN_SNAP - initial snapshot id
               END_SNAP   - final snapshot id
               INST_ID    - instance number (0 = all instances)
 Example.....: @topreads 1200 1210 0
 Author......: Maicon Carneiro (dibiei.blog)
*/

@@&_REPO_TYPE/&_REPO_TYPE-topreads.sql &1 &2 &3