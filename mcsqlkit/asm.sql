/*
 Script......: asm.sql
 Description.: ASM diskgroup capacity from V$ASM_DISKGROUP: redundancy, usable total GB, free GB and free %.
               Runs two versions: free based on USABLE_FILE_MB and free based on FREE_MB minus REQUIRED_MIRROR_FREE_MB.
 Syntax......: @asm
 Parameters..: none
 Example.....: @asm
 Author......: Maicon Carneiro (dibiei.blog)
*/

set linesize 9999
set pages 9999
COL NAME HEADING "Disksgroup"
COL TYPE HEADING "Redundancy"
COL TOTAL_GB HEADING "Total GB" FORMAT 999,999,999,999  
COL FREE_GB  HEADING "Free GB"  FORMAT 999,999,999,999 
COL PERCFREE HEADING "Free %"   FORMAT 999.99 

SELECT NAME, TYPE, TOTAL_GB, FREE_GB, ROUND(FREE_GB/TOTAL_GB*100,2) AS PERCFREE
FROM (
	SELECT NAME, 
	       TYPE,
		   ( TOTAL_MB / DECODE(TYPE,'HIGH',3,'NORMAL',2,1) ) / 1024 AS TOTAL_GB, 
		   USABLE_FILE_MB/1024 AS FREE_GB
	FROM V$ASM_DISKGROUP
);


--- new version
set linesize 9999
set pages 9999
COL NAME HEADING "Disksgroup"
COL TYPE HEADING "Redundancy"
COL TOTAL_GB HEADING "Total GB" FORMAT 999,999,999,999  
COL FREE_GB  HEADING "Free GB"  FORMAT 999,999,999,999 
COL PERCFREE HEADING "Free %"   FORMAT 999.99 

SELECT NAME, TYPE, TOTAL_GB, FREE_GB, ROUND(FREE_GB/TOTAL_GB*100,2) AS PERCFREE
FROM (
	SELECT NAME, 
	       TYPE,
		   ( TOTAL_MB / DECODE(TYPE,'HIGH',3,'NORMAL',2,1) ) / 1024 AS TOTAL_GB, 
		   ( (FREE_MB - REQUIRED_MIRROR_FREE_MB) / DECODE(TYPE,'HIGH',3,'NORMAL',2,1) ) / 1024 AS FREE_GB
	FROM V$ASM_DISKGROUP
);