/*
 Script......: sql-tab-desc.sql
 Description.: Describes columns and data types (DESC style) of all tables referenced by the execution plan
               of a SQL_ID in V$SQL_PLAN (cursor cache).
 Syntax......: @sql-tab-desc <SQL_ID>
 Parameters..: SQL_ID - SQL id
 Example.....: @sql-tab-desc 0v2k88j1m9b7c
 Author......: Maicon Carneiro (dibiei.blog)
*/

PROMP
PROMP Report..: Table structures for tables in SQL_ID execution plan
PROMP SQL_ID..: &1     
PROMP

SET VERIFY OFF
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
        DBMS_OUTPUT.PUT_LINE('======================================================================');
        DBMS_OUTPUT.PUT_LINE('TABLE: ' || t.table_owner || '.' || t.table_name);
        DBMS_OUTPUT.PUT_LINE('======================================================================');
        
        -- Print the column headers (matching standard DESC format)
        DBMS_OUTPUT.PUT_LINE(RPAD('Name', 32) || ' ' || RPAD('Null?', 10) || ' ' || 'Type');
        DBMS_OUTPUT.PUT_LINE(RPAD('-', 32, '-') || ' ' || RPAD('-', 10, '-') || ' ' || RPAD('-', 25, '-'));
        
        -- 2. Loop through all columns for the current table
        FOR c IN (
            SELECT column_name,
                   DECODE(nullable, 'N', 'NOT NULL', '') AS nullable,
                   data_type || 
                   CASE 
                       WHEN data_type LIKE '%CHAR%' THEN '(' || data_length || ')'
                       WHEN data_type = 'NUMBER' AND data_precision IS NOT NULL AND data_scale > 0 THEN '(' || data_precision || ',' || data_scale || ')'
                       WHEN data_type = 'NUMBER' AND data_precision IS NOT NULL AND data_scale = 0 THEN '(' || data_precision || ')'
                       WHEN data_type = 'NUMBER' AND data_precision IS NULL THEN ''
                       ELSE '' 
                   END AS data_type
            FROM dba_tab_columns
            WHERE owner = t.table_owner
              AND table_name = t.table_name
            ORDER BY column_id
        ) LOOP
            -- Print each column with RPAD to ensure perfect alignment
            DBMS_OUTPUT.PUT_LINE(
                RPAD(c.column_name, 32) || ' ' || 
                RPAD(NVL(c.nullable, ' '), 10) || ' ' || 
                c.data_type
            );
        END LOOP;
        
        -- Add an empty line between tables
        DBMS_OUTPUT.PUT_LINE(CHR(10));
    END LOOP;
    
    -- Final delimiter line indicating the end of the report
    DBMS_OUTPUT.PUT_LINE('======================================================================');
END;
/

PROMP
