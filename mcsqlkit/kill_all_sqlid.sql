/*
 Script......: kill_all_sqlid.sql
 Description.: Kills (immediate) every non-background session in all instances (GV$SESSION)
               currently executing the given SQL_ID, printing each ALTER SYSTEM KILL SESSION command.
 Syntax......: @kill_all_sqlid <SQL_ID>
 Parameters..: SQL_ID - SQL identifier
 Example.....: @kill_all_sqlid c3bpu9sapxhpw
 Warning.....: The sessions are killed directly, no confirmation is requested.
 Author......: Maicon Carneiro (dibiei.blog)
*/

SET SERVEROUTPUT ON;
DECLARE
  vSQL varchar2(4000);
  CURSOR sessions
  IS
    SELECT inst_id, sid, serial#
    FROM gv$session
    WHERE sql_id='&1'
    AND type   <> 'BACKGROUND';
BEGIN
  FOR c1 IN sessions
  LOOP
    vSQL := 'alter system kill session'''||c1.sid||','||c1.serial# ||',@' || c1.inst_id || ''' immediate';
	dbms_output.put_line(vSQL);
	BEGIN
	  EXECUTE IMMEDIATE vSQL;
	 EXCEPTION WHEN OTHERS THEN 
	  NULL;
	END;
  END LOOP;
END;
/