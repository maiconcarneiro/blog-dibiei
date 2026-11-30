/*
 Script......: topsegbusy.sql
 Description.: Top segments by Buffer Busy Waits between two snapshots. Defines _AWR_TOPSEG_* variables
               and calls awr/awr-topseg_helper.sql or sp/sp-topseg_helper.sql according to _REPO_TYPE.
 Syntax......: @topsegbusy <BEGIN_SNAP> <END_SNAP>
 Parameters..: BEGIN_SNAP - initial snapshot id
               END_SNAP   - final snapshot id
 Example.....: @topsegbusy 1200 1210
 Author......: Maicon Carneiro (dibiei.blog)
*/

define _AWR_TOPSEG_DESCRIPTION="Buffer Busy Waits"
define _AWR_TOPSEG_COLUMN="buffer_busy_waits_delta"
@&_REPO_TYPE/&_REPO_TYPE-topseg_helper &1 &2