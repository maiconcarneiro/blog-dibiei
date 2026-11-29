/*
 Script......: purge_helper.sql
 Description.: Lists the cursors of a SQL_ID in GV$SQLAREA (address, hash value per instance) and generates
               the DBMS_SHARED_POOL.PURGE commands to remove them from the shared pool (not executed).
 Syntax......: @purge_helper <SQL_ID>
 Parameters..: SQL_ID - SQL identifier
 Example.....: @purge_helper c3bpu9sapxhpw
 Author......: Maicon Carneiro (dibiei.blog)
*/

set verify off
undef SQL_ID
select INST_ID, SQL_ID,ADDRESS, HASH_VALUE from GV$SQLAREA where SQL_ID='&1' order by inst_id;
select 'EXEC SYS.DBMS_SHARED_POOL.PURGE ('''||address||','||hash_value||''',''C'');' limpar_memoria from GV$SQLAREA where SQL_ID='&1' order by inst_id;
