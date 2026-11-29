/*
 Script......: hseglr.sql
 Description.: Matrix (day x hour) of Logical Reads for an object from AWR segment statistics
               (DBA_HIST_SEG_STAT). Defines the statistic and calls hseg_helper.sql.
 Syntax......: @hseglr <OWNER> <OBJECT_NAME> <DAYS>
 Parameters..: OWNER       - segment owner (case sensitive)
               OBJECT_NAME - object name (case sensitive)
               DAYS        - number of days to look back (from sysdate)
 Example.....: @hseglr SOE CUSTOMERS 30
 Author......: Maicon Carneiro (dibiei.blog)
*/

define _AWR_TOPSEG_DESCRIPTION="Logical Reads"
define _AWR_TOPSEG_COLUMN="logical_reads_delta"
@hseg_helper &1 &2 &3