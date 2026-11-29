/*
 Script......: im_adv.sql
 Description.: In-Memory Advisor recommendations (DBA_INMEMORY_ADVISOR_RECOMMENDATION): In-Memory size,
               estimated DB time low/high (also for analytics) and recommended object list.
 Syntax......: @im_adv
 Parameters..: none
 Example.....: @im_adv
 Notes.......: the advisor TASK_ID is fixed in the script (TASK_ID = 4)
 Author......: Maicon Carneiro (dibiei.blog)
*/

set long 99999
set linesize 400
COL TASK_ID                             HEADING 'Task|ID'  FORMAT 999999
COL INMEMORY_SIZE                       HEADING 'In-Memory|Size (MB)'  FORMAT 999,999,999
COL ESTIMATED_DB_TIME_LOW               HEADING 'Low|Estimated|DB Time'  FORMAT 999999
COL ESTIMATED_DB_TIME_HIGH              HEADING 'High|Estimated|DB Time'  FORMAT 999999
COL ESTIMATED_DB_TIME_ANALYTICS_LOW     HEADING 'Low|Estimated|DB Time Analytics'  FORMAT 999999
COL ESTIMATED_DB_TIME_ANALYTICS_HIGH    HEADING 'High|Estimated|DB Time Analytics'  FORMAT 999999
COL RECOMMENDED_OBJ_LIST                HEADING 'Recommended | Object| List'  FORMAT A100
SELECT TASK_ID,
       INMEMORY_SIZE/1024/1024 INMEMORY_SIZE,
       ESTIMATED_DB_TIME_LOW,
       ESTIMATED_DB_TIME_HIGH,
       ESTIMATED_DB_TIME_ANALYTICS_LOW,
       ESTIMATED_DB_TIME_ANALYTICS_HIGH,
       RECOMMENDED_OBJ_LIST
FROM DBA_INMEMORY_ADVISOR_RECOMMENDATION
WHERE TASK_ID = 4;