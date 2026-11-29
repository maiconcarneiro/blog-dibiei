/*
 Script......: gtable.sql
 Description.: Gathers optimizer statistics for a table with DBMS_STATS.GATHER_TABLE_STATS
               (AUTO_SAMPLE_SIZE, FOR ALL COLUMNS SIZE AUTO, CASCADE, NO_INVALIDATE FALSE, DEGREE 4).
 Syntax......: @gtable <OWNER> <TABLE_NAME>
 Parameters..: OWNER      - table owner
               TABLE_NAME - table name
 Example.....: @gtable SOE CUSTOMERS
 Author......: Maicon Carneiro (dibiei.blog)
*/

SET FEEDBACK ON;
SET VERIFY OFF;
SET TIMING ON;

PROMP Gathering statistics for: OWNER = &1 TABLE_NAME = &2
BEGIN 
DBMS_STATS.GATHER_TABLE_STATS(
 OWNNAME=> upper('&1'),
 TABNAME=> upper('&2'),
 ESTIMATE_PERCENT=> DBMS_STATS.AUTO_SAMPLE_SIZE,
 method_opt => 'FOR ALL COLUMNS SIZE AUTO',
 CASCADE=>TRUE, 
 NO_INVALIDATE=>FALSE,
 DEGREE=>4
 );
END;
/

SET TIMING OFF;