/*
 Script......: topsegbch.sql
 Description.: Top segments by DB Block Changes between two snapshots. Defines _AWR_TOPSEG_* variables
               and calls awr/awr-topseg_helper.sql or sp/sp-topseg_helper.sql according to _REPO_TYPE.
 Syntax......: @topsegbch <BEGIN_SNAP> <END_SNAP>
 Parameters..: BEGIN_SNAP - initial snapshot id
               END_SNAP   - final snapshot id
 Example.....: @topsegbch 1200 1210
 Author......: Maicon Carneiro (dibiei.blog)
*/

define _AWR_TOPSEG_DESCRIPTION="DB Block Changes"
define _AWR_TOPSEG_COLUMN="db_block_changes_delta"
@&_REPO_TYPE/&_REPO_TYPE-topseg_helper &1 &2