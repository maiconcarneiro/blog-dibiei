/*
 Script......: topsegscan.sql
 Description.: Top segments by Table Scans between two snapshots. Defines _AWR_TOPSEG_* variables
               and calls awr/awr-topseg_helper.sql or sp/sp-topseg_helper.sql according to _REPO_TYPE.
 Syntax......: @topsegscan <BEGIN_SNAP> <END_SNAP>
 Parameters..: BEGIN_SNAP - initial snapshot id
               END_SNAP   - final snapshot id
 Example.....: @topsegscan 1200 1210
 Notes.......: AWR only (not supported with STATSPACK).
 Author......: Maicon Carneiro (dibiei.blog)
*/

define _AWR_TOPSEG_DESCRIPTION="Table Scans"
define _AWR_TOPSEG_COLUMN="table_scans_delta"
@&_REPO_TYPE/&_REPO_TYPE-topseg_helper &1 &2

PROMP