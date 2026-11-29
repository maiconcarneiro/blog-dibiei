/*
 Script......: toppga.sql
 Description.: TOP 20 SQL_IDs by max PGA allocated (sum per ASH sample) between two AWR snapshots,
               from DBA_HIST_ACTIVE_SESS_HISTORY.
 Syntax......: @toppga <BEGIN_SNAP> <END_SNAP> <INST_ID>
 Parameters..: BEGIN_SNAP - initial AWR snapshot id (excluded, as in the AWR report)
               END_SNAP   - final AWR snapshot id
               INST_ID    - instance number (0 = all instances)
 Example.....: @toppga 1200 1210 0
 Author......: Maicon Carneiro (dibiei.blog)
*/

set linesize 400
col sql_id format a20
col pga_max format 999,999,999.99 heading "PGA Usage |Max (MB)"

set feedback off
VAR INSTID NUMBER;
VAR SNAP1 NUMBER;
VAR SNAP2 NUMBER;

BEGIN
 :SNAP1  := &1;
 :SNAP2  := &2;
 :INSTID := &3;
END;
/
set feedback on

select *
from (select sql_id, max(pga_sum) pga_max
        from (select h.sample_time, h.sql_id, round(sum(nvl(h.pga_allocated, 0))/1024/1024,2) pga_sum
                from dba_hist_active_sess_history h
               where 1=1 
	             and (:INSTID = 0 or h.instance_number = :INSTID)
	             and h.snap_id >  :SNAP1 -- The TOP 10 in the HTML AWR report excludes the snapshot
	             and h.snap_id <= :SNAP2
            group by sample_time, sql_id
		    )
       group by sql_id
       order by pga_max desc)
where rownum <= 20;