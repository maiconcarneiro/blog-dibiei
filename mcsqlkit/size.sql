/*
 Script......: size.sql
 Description.: Size in MBytes of a segment from DBA_SEGMENTS, grouped by owner, segment type and segment name.
 Syntax......: @size <SEGMENT_NAME>
 Parameters..: SEGMENT_NAME - segment name (converted to upper case)
 Example.....: @size EMPLOYEES
 Author......: Maicon Carneiro (dibiei.blog)
*/

set linesize 400
SET PAGES 100
COL OWNER FORMAT A20
COL SEGMENT_TYPE FORMAT A20
COL SEGMENT_NAME FORMAT A30
COL MBYTES FORMAT 999,999,999,999.99
SELECT OWNER, SEGMENT_TYPE, SEGMENT_NAME, SUM(BYTES)/1024/1024 MBYTES
FROM DBA_SEGMENTS
WHERE SEGMENT_NAME = UPPER('&1')
GROUP BY OWNER, SEGMENT_TYPE, SEGMENT_NAME;