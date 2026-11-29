/*
 Script......: hsegdpw.sql
 Description.: Matrix (day x hour) of Direct Physical Writes for an object from AWR segment statistics
               (DBA_HIST_SEG_STAT). Defines the statistic and calls hseg_helper.sql.
 Syntax......: @hsegdpw <OWNER> <OBJECT_NAME> <DAYS>
 Parameters..: OWNER       - segment owner (case sensitive)
               OBJECT_NAME - object name (case sensitive)
               DAYS        - number of days to look back (from sysdate)
 Example.....: @hsegdpw SOE CUSTOMERS 30
 Author......: Maicon Carneiro (dibiei.blog)
*/

define _AWR_TOPSEG_DESCRIPTION="Direct Physical Writes"
define _AWR_TOPSEG_COLUMN="physical_writes_direct_delta"
@hseg_helper &1 &2 &3
