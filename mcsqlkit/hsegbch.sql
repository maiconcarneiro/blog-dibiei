/*
 Script......: hsegbch.sql
 Description.: Matrix (day x hour) of DB Block Changes for an object from AWR segment statistics
               (DBA_HIST_SEG_STAT). Defines the statistic and calls hseg_helper.sql.
 Syntax......: @hsegbch <OWNER> <OBJECT_NAME> <DAYS>
 Parameters..: OWNER       - segment owner (case sensitive)
               OBJECT_NAME - object name (case sensitive)
               DAYS        - number of days to look back (from sysdate)
 Example.....: @hsegbch SOE CUSTOMERS 30
 Author......: Maicon Carneiro (dibiei.blog)
*/

define _AWR_TOPSEG_DESCRIPTION="DB Block Changes"
define _AWR_TOPSEG_COLUMN="db_block_changes_delta"
@hseg_helper &1 &2 &3