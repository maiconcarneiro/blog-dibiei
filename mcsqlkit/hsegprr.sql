/*
 Script......: hsegprr.sql
 Description.: Matrix (day x hour) of Physical Read Requests for an object from AWR segment statistics
               (DBA_HIST_SEG_STAT). Defines the statistic and calls hseg_helper.sql.
 Syntax......: @hsegprr <OWNER> <OBJECT_NAME> <DAYS>
 Parameters..: OWNER       - segment owner (case sensitive)
               OBJECT_NAME - object name (case sensitive)
               DAYS        - number of days to look back (from sysdate)
 Example.....: @hsegprr SOE CUSTOMERS 30
 Author......: Maicon Carneiro (dibiei.blog)
*/

define _AWR_TOPSEG_DESCRIPTION="Physical Read Requests"
define _AWR_TOPSEG_COLUMN="physical_read_requests_delta"
@hseg_helper &1 &2 &3