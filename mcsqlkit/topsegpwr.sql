/*
 Script......: topsegpwr.sql
 Description.: Top segments by Physical Write Requests between two snapshots. Defines _AWR_TOPSEG_* variables
               and calls awr/awr-topseg_helper_sysstat.sql or sp/sp-topseg_helper_sysstat.sql according to _REPO_TYPE.
 Syntax......: @topsegpwr <BEGIN_SNAP> <END_SNAP>
 Parameters..: BEGIN_SNAP - initial snapshot id
               END_SNAP   - final snapshot id
 Example.....: @topsegpwr 1200 1210
 Notes.......: AWR only (not supported with STATSPACK).
 Author......: Maicon Carneiro (dibiei.blog)
*/

define _AWR_TOPSEG_DESCRIPTION="Physical Write Requests"
define _AWR_TOPSEG_COLUMN="physical_write_requests_delta"
define _AWR_TOPSEG_STAT_NAME="physical write IO requests"
@&_REPO_TYPE/&_REPO_TYPE-topseg_helper_sysstat &1 &2
