/*
 Script......: hsegdpr.sql
 Description.: Matrix (day x hour) of Direct Physical Reads for an object from AWR segment statistics
               (DBA_HIST_SEG_STAT). Defines the statistic and calls hseg_helper.sql.
 Syntax......: @hsegdpr <OWNER> <OBJECT_NAME> <DAYS>
 Parameters..: OWNER       - segment owner (case sensitive)
               OBJECT_NAME - object name (case sensitive)
               DAYS        - number of days to look back (from sysdate)
 Example.....: @hsegdpr SOE CUSTOMERS 30
 Author......: Maicon Carneiro (dibiei.blog)
*/

define _AWR_TOPSEG_DESCRIPTION="Direct Physical Reads"
define _AWR_TOPSEG_COLUMN="physical_reads_direct_delta"
@hseg_helper &1 &2 &3
