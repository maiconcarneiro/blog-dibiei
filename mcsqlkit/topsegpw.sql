/*
 Script......: topsegpw.sql
 Description.: Top segments by Physical Writes between two snapshots. Defines _AWR_TOPSEG_* variables
               and calls awr/awr-topseg_helper_sysstat.sql or sp/sp-topseg_helper_sysstat.sql according to _REPO_TYPE.
 Syntax......: @topsegpw <BEGIN_SNAP> <END_SNAP>
 Parameters..: BEGIN_SNAP - initial snapshot id
               END_SNAP   - final snapshot id
 Example.....: @topsegpw 1200 1210
 Author......: Maicon Carneiro (dibiei.blog)
*/

define _AWR_TOPSEG_DESCRIPTION="Physical Writes"
define _AWR_TOPSEG_COLUMN="physical_writes_delta"
define _AWR_TOPSEG_STAT_NAME="physical writes"
@&_REPO_TYPE/&_REPO_TYPE-topseg_helper_sysstat &1 &2
