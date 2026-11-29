/*
 Script......: pgawa.sql
 Description.: Day x hour matrix of PGA workarea executions (optimal, one-pass, multi-pass or total)
               from DBA_HIST_SQL_WORKAREA_HSTGRM. Defines the variables and calls pgawa_helper.sql.
 Syntax......: @pgawa <DAYS> <INST_ID> <TYPE>
 Parameters..: DAYS    - number of days back from today
               INST_ID - instance number (0 = all instances)
               TYPE    - 0 = optimal (in thousands), 1 = one-pass, 2 = multi-pass, other = total (in thousands)
 Example.....: @pgawa 7 0 2
 Author......: Maicon Carneiro (dibiei.blog)
*/

DEF _COLUMN_ALIAS='VALUE'
DEF _COL_NUM_FORMAT='999,999'

set termout off;
COLUMN PGA_PASS_HELPER_COLUMN NEW_VALUE _PGA_PASS_HELPER_COLUMN
COLUMN DIVISOR NEW_VALUE _DIVISOR
select (case when &3 = 0 then 'OPTIMAL_EXECUTIONS'
            when &3 = 1 then 'ONEPASS_EXECUTIONS'
            when &3 = 2 then 'MULTIPASSES_EXECUTIONS'
            else 'TOTAL_EXECUTIONS'
       end) as PGA_PASS_HELPER_COLUMN,

      (case when &3 = 0 then 1000
            when &3 = 1 then 1
            when &3 = 2 then 1
            else 1000
       end) as DIVISOR

from dual;
set termout on;

@pgawa_helper &1 &2