/*
 Script......: adv3.sql
 Description.: Shared Pool advisor from V$SHARED_POOL_ADVICE: pool size, size factor and
               estimated library cache time saved.
 Syntax......: @adv3
 Parameters..: none
 Example.....: @adv3
 Author......: Maicon Carneiro (dibiei.blog)
*/

SELECT shared_pool_size_for_estimate AS "Pool Size (MB)",
       shared_pool_size_factor AS "Size Factor",
       estd_lc_time_saved AS "Est. Time Saved (sec)"
FROM v$shared_pool_advice;