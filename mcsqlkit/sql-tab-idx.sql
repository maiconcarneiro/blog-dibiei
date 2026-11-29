/*
 Script......: sql-tab-idx.sql
 Description.: Lists the indexes (columns and last analyzed) of all tables referenced by the execution plan
               of a SQL_ID in V$SQL_PLAN (cursor cache).
 Syntax......: @sql-tab-idx <SQL_ID>
 Parameters..: SQL_ID - SQL id
 Example.....: @sql-tab-idx 0v2k88j1m9b7c
 Author......: Maicon Carneiro (dibiei.blog)
*/

PROMP
PROMP Report..: Column list of indexes for tables in SQL_ID execution plan
PROMP SQL_ID..: &1     
PROMP

SET VERIFY OFF
SET LIN 1000
SET SERVEROUTPUT ON SIZE UNLIMITED FORMAT WRAPPED

DECLARE
    v_sql_id VARCHAR2(100) := '&1';
BEGIN
    -- 1. Loop through all distinct tables in the execution plan
    FOR t IN (
        SELECT DISTINCT object_owner AS table_owner, object_name AS table_name
        FROM v$sql_plan
        WHERE sql_id = v_sql_id
          AND object_type LIKE 'TABLE%'
          AND object_owner IS NOT NULL
        ORDER BY object_owner, object_name
    ) LOOP
        -- Print a clear header for each table
        DBMS_OUTPUT.PUT_LINE('===========================================================================================================================================');
        DBMS_OUTPUT.PUT_LINE('TABLE: ' || t.table_owner || '.' || t.table_name);
        DBMS_OUTPUT.PUT_LINE('===========================================================================================================================================');
        
        -- Print the column headers for index info
        DBMS_OUTPUT.PUT_LINE(RPAD('Index Name', 32) || ' ' || RPAD('Last Analyzed', 20) || ' ' || 'Index Columns list');
        DBMS_OUTPUT.PUT_LINE(RPAD('-', 32, '-') || ' ' || RPAD('-', 20, '-') || ' ' || RPAD('-', 75, '-'));
        
        -- 2. Loop through all indexes for the current table
        FOR i IN (
            SELECT i.index_name, 
                   to_char(max((
                       SELECT max(last_analyzed)
                       FROM dba_ind_statistics s
                       WHERE i.index_owner = s.owner 
                         AND i.index_name  = s.index_name 
                         AND i.table_owner = s.table_owner 
                         AND i.table_name  = s.table_name 
                   )) , 'YYYY-MM-DD HH24:MI:SS') as last_analyzed,
                   LISTAGG(i.column_name, ', ') WITHIN GROUP (ORDER BY i.column_position) AS index_columns
            FROM dba_ind_columns i
            WHERE i.table_owner = t.table_owner
              AND i.table_name  = t.table_name
            GROUP BY i.index_owner, i.table_owner, i.table_name, i.index_name
            ORDER BY i.index_name
        ) LOOP
            -- Print each index with RPAD for alignment
            DBMS_OUTPUT.PUT_LINE(
                RPAD(i.index_name, 32) || ' ' || 
                RPAD(NVL(i.last_analyzed, ' '), 20) || ' ' || 
                i.index_columns
            );
        END LOOP;
        
        -- Add an empty line between tables
        DBMS_OUTPUT.PUT_LINE(CHR(10));
    END LOOP;
    
    -- Final delimiter line indicating the end of the report
    DBMS_OUTPUT.PUT_LINE('===========================================================================================================================================');
END;
/

PROMP
