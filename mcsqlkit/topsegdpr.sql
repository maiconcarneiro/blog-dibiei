/*
 Script......: topsegdpr.sql
 Description.: Top segments by Direct Physical Reads between two snapshots. Defines _AWR_TOPSEG_* variables
               and calls awr/awr-topseg_helper_sysstat.sql or sp/sp-topseg_helper_sysstat.sql according to _REPO_TYPE.
 Syntax......: @topsegdpr <BEGIN_SNAP> <END_SNAP>
 Parameters..: BEGIN_SNAP - initial snapshot id
               END_SNAP   - final snapshot id
 Example.....: @topsegdpr 1200 1210
 Notes.......: AWR only (not supported with STATSPACK).
 Author......: Maicon Carneiro (dibiei.blog)
*/

define _AWR_TOPSEG_DESCRIPTION="Direct Physical Reads"
define _AWR_TOPSEG_COLUMN="physical_reads_direct_delta"
define _AWR_TOPSEG_STAT_NAME="physical reads direct"
@&_REPO_TYPE/&_REPO_TYPE-topseg_helper_sysstat &1 &2
