/*
 Script......: elap.sql
 Description.: Matrix (day x hour) with the average elapsed time per execution of a SQL_ID,
               from AWR (DBA_HIST_SQLSTAT), in the time unit given by UNIT.
 Syntax......: @elap <SQL_ID> <DAYS> <INST_ID> <UNIT>
 Parameters..: SQL_ID  - SQL identifier
               DAYS    - number of days to look back (from trunc(sysdate))
               INST_ID - instance number (0 = all instances)
               UNIT    - ms, sec or min (any other value = microseconds)
 Example.....: @elap c3bpu9sapxhpw 10 1 ms
 Created.....: 11/11/2022 (Salvador-BA)
 Author......: Maicon Carneiro (dibiei.blog)
*/

set feedback off
alter session set nls_date_format='dd/mm Dy';
set pages 999 lines 400
col snap_date heading "Date" format a10
define COL_NUM_FORMAT='999.99' -- define the format used in numeric columns
col h0  format &&COL_NUM_FORMAT
col h1  format &&COL_NUM_FORMAT
col h2  format &&COL_NUM_FORMAT
col h3  format &&COL_NUM_FORMAT
col h4  format &&COL_NUM_FORMAT
col h5  format &&COL_NUM_FORMAT
col h6  format &&COL_NUM_FORMAT
col h7  format &&COL_NUM_FORMAT
col h8  format &&COL_NUM_FORMAT
col h9  format &&COL_NUM_FORMAT
col h10 format &&COL_NUM_FORMAT
col h11 format &&COL_NUM_FORMAT
col h12 format &&COL_NUM_FORMAT
col h13 format &&COL_NUM_FORMAT
col h14 format &&COL_NUM_FORMAT
col h15 format &&COL_NUM_FORMAT
col h16 format &&COL_NUM_FORMAT
col h17 format &&COL_NUM_FORMAT
col h18 format &&COL_NUM_FORMAT
col h19 format &&COL_NUM_FORMAT
col h20 format &&COL_NUM_FORMAT
col h21 format &&COL_NUM_FORMAT
col h22 format &&COL_NUM_FORMAT
col h23 format &&COL_NUM_FORMAT
set feedback ON

-- get the instance name
column NODE new_value VNODE 
column CNAME new_value VCNAME
column CDATE new_value VCDATE
SET termout off
SELECT LISTAGG(instance_name, ',') WITHIN GROUP (ORDER BY inst_id) AS NODE FROM GV$INSTANCE WHERE (&3 = 0 or inst_id = &3);
SELECT sys_context('USERENV','CON_NAME') as CNAME, to_char(sysdate,'YYYY-MM-DD HH24:MI:SS') as cdate FROM dual;
SET termout ON

DEFINE vMedida = "'&4'";

-- report summary
PROMP
PROMP Metric....: Average Elapsed Time (&vMedida)
PROMP SQL ID....: &1
PROMP Qt. Days..: &2 
PROMP Instance..: &VNODE
PROMP Sysdate...: &VCDATE
PROMP

-- query
with awr as (
 select sql_id,
        snap_id,
        begin_snap,
        hora,
        sum(elapsed_time)/greatest(sum(executions),1) as elapsed_time_avg		
 from (
   select a.sql_id,
          a.snap_id,         
          trunc(b.end_interval_time)             as begin_snap,
          to_char(b.end_interval_time, 'hh24')   as hora,
 	      sum(executions_delta)                  as executions,
		  sum(case when  &vMedida = 'ms'  then elapsed_time_delta/1000 
		           when  &vMedida = 'sec' then elapsed_time_delta/1000000 
			       when  &vMedida = 'min' then elapsed_time_delta/1000000/60
			       else elapsed_time_delta
		      end
		    ) as elapsed_time
 	 from dba_hist_sqlstat a
 	 join dba_hist_snapshot b on (a.snap_id = b.snap_id and a.dbid = b.dbid and a.instance_number = b.instance_number)
 	where 1=1
 	  and sql_id in ('&1')
 	  and executions_delta > 0
 	  and (&3 = 0 or b.instance_number = &3)
 	  and b.end_interval_time >= trunc(sysdate) - &2
 group by a.sql_id,
          a.snap_id,         
          trunc(b.end_interval_time),
          TO_CHAR (b.end_interval_time, 'hh24')
 )
 group by sql_id,
          snap_id,
          begin_snap,
          hora
)
SELECT TRUNC(begin_snap) snap_date,
       max (DECODE (hora, '00', elapsed_time_avg, null)) "h0",
       max (DECODE (hora, '01', elapsed_time_avg, null)) "h1",
       max (DECODE (hora, '02', elapsed_time_avg, null)) "h2",
       max (DECODE (hora, '03', elapsed_time_avg, null)) "h3",
       max (DECODE (hora, '04', elapsed_time_avg, null)) "h4",
       max (DECODE (hora, '05', elapsed_time_avg, null)) "h5",
       max (DECODE (hora, '06', elapsed_time_avg, null)) "h6",
       max (DECODE (hora, '07', elapsed_time_avg, null)) "h7",
       max (DECODE (hora, '08', elapsed_time_avg, null)) "h8",
       max (DECODE (hora, '09', elapsed_time_avg, null)) "h9",
       max (DECODE (hora, '10', elapsed_time_avg, null)) "h10",
       max (DECODE (hora, '11', elapsed_time_avg, null)) "h11",
       max (DECODE (hora, '12', elapsed_time_avg, null)) "h12",
       max (DECODE (hora, '13', elapsed_time_avg, null)) "h13",
       max (DECODE (hora, '14', elapsed_time_avg, null)) "h14",
       max (DECODE (hora, '15', elapsed_time_avg, null)) "h15",
       max (DECODE (hora, '16', elapsed_time_avg, null)) "h16",
       max (DECODE (hora, '17', elapsed_time_avg, null)) "h17",
       max (DECODE (hora, '18', elapsed_time_avg, null)) "h18",
       max (DECODE (hora, '19', elapsed_time_avg, null)) "h19",
       max (DECODE (hora, '20', elapsed_time_avg, null)) "h20",
       max (DECODE (hora, '21', elapsed_time_avg, null)) "h21",
       max (DECODE (hora, '22', elapsed_time_avg, null)) "h22",
       max (DECODE (hora, '23', elapsed_time_avg, null)) "h23"
 FROM awr
GROUP BY TRUNC(begin_snap)
order by 1;