/*
 Script......: topevent.sql
 Description.: TOP 20 foreground wait events between two snapshots.
               Dispatches to awr/awr-topevent.sql or sp/sp-topevent.sql according to _REPO_TYPE.
 Syntax......: @topevent <BEGIN_SNAP> <END_SNAP> <INST_ID>
 Parameters..: BEGIN_SNAP - initial snapshot id
               END_SNAP   - final snapshot id
               INST_ID    - instance number (0 = all instances)
 Example.....: @topevent 1200 1210 0
 Author......: Maicon Carneiro (dibiei.blog)
*/

@&_REPO_TYPE/&_REPO_TYPE-topevent.sql &1 &2 &3