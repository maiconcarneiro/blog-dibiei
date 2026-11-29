/*
 Script......: hseglock.sql
 Description.: Matrix (day x hour) of Row Lock Waits for an object from AWR segment statistics
               (DBA_HIST_SEG_STAT). Defines the statistic and calls hseg_helper.sql.
 Syntax......: @hseglock <OWNER> <OBJECT_NAME> <DAYS>
 Parameters..: OWNER       - segment owner (case sensitive)
               OBJECT_NAME - object name (case sensitive)
               DAYS        - number of days to look back (from sysdate)
 Example.....: @hseglock SOE CUSTOMERS 30
 Author......: Maicon Carneiro (dibiei.blog)
*/

define _AWR_TOPSEG_DESCRIPTION="Row Lock Waits"
define _AWR_TOPSEG_COLUMN="row_lock_waits_delta"
@hseg_helper &1 &2 &3