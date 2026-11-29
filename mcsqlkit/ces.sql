/*
 Script......: ces.sql
 Description.: Count of active user sessions of a SQL ID grouped by wait event from GV$SESSION.
 Syntax......: @ces <SQL_ID>
 Parameters..: SQL_ID     - SQL identifier
 Example.....: @ces 7h35uxf5uhmm1
 Author......: Maicon Carneiro (dibiei.blog)
*/

set verify off
set lin 1000
col event format a40 trunc
select * from (
select s.sql_id, s.event, count(*) as qtde
from gv$session s
where 1=1
and s.type <>'BACKGROUND'
and s.status = 'ACTIVE'
and s.sql_id='&1'
--and s.program not like 'sqlplus%'
group by s.sql_id, s.event
order by 1,3 desc
);
--where rownum <=10;
