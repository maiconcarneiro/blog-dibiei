/*
 Script......: generate_sql_test_bind.sql
 Description.: Generates a test script for a SQL_ID (spooled to SQL_ID_CONNAME_test_bind.sql) with
               CURRENT_SCHEMA, bind variable declarations and captured values (V$SQL_BIND_CAPTURE)
               and the formatted SQL text (V$SQLAREA), executed with AUTOTRACE TRACEONLY.
 Syntax......: @generate_sql_test_bind <SQL_ID>
 Parameters..: SQL_ID - SQL identifier (must be in the cursor cache)
 Example.....: @generate_sql_test_bind c3bpu9sapxhpw
 Notes.......: SQL*Plus prompts for the SQL_ID when it is not passed as parameter
               the container name (VCNAME) is set by _query_dbid.sql
 Author......: Maicon Carneiro (dibiei.blog)
*/

SET SERVEROUTPUT ON SIZE UNLIMITED FORMAT WRAPPED
SET VERIFY OFF
SET FEEDBACK OFF
SET HEADING OFF
SET PAGESIZE 0
SET LINESIZE 32767
SET TRIMSPOOL ON

@_query_dbid
define v_sql_id = '&1'

SPOOL &v_sql_id._&VCNAME._test_bind.sql

DECLARE
    v_sql_id VARCHAR2(13) := '&v_sql_id';
    v_schema VARCHAR2(128);
    v_clob   CLOB;
    v_amount INTEGER := 8000;
    v_offset INTEGER := 1;
    v_chunk  VARCHAR2(8000);
    v_child  NUMBER;
    
BEGIN
    -- 1. Get the parsing schema and full SQL text
    BEGIN
        SELECT parsing_schema_name, sql_fulltext
        INTO v_schema, v_clob
        FROM v$sqlarea
        WHERE sql_id = v_sql_id
        AND ROWNUM = 1;
    EXCEPTION
        WHEN NO_DATA_FOUND THEN
            DBMS_OUTPUT.PUT_LINE('-- ERROR: SQL_ID ' || v_sql_id || ' not found in V$SQLAREA.');
            RETURN;
    END;

    -- =========================================================
    -- Basic SQL Formatter using Regex
    -- Injects newlines before major SQL keywords for readability
    -- =========================================================
    v_clob := REGEXP_REPLACE(v_clob, '\s+(FROM|WHERE|GROUP BY|ORDER BY|HAVING|UNION)\s+', CHR(10) || '\1 ', 1, 0, 'i');
    v_clob := REGEXP_REPLACE(v_clob, '\s+(AND|OR|INNER JOIN|LEFT JOIN|RIGHT JOIN|OUTER JOIN)\s+', CHR(10) || '  \1 ', 1, 0, 'i');
    -- Optionally break down long SELECT lists (adds a newline after every comma)
    -- v_clob := REGEXP_REPLACE(v_clob, ',\s*', ',' || CHR(10) || '  ');

    -- Write Environment Setup
    DBMS_OUTPUT.PUT_LINE('ALTER SESSION SET CURRENT_SCHEMA=' || v_schema || ';');
    DBMS_OUTPUT.PUT_LINE('');
    DBMS_OUTPUT.PUT_LINE('-- Disable terminal output of query results');
    DBMS_OUTPUT.PUT_LINE('SET TERMOUT ON');
    DBMS_OUTPUT.PUT_LINE('SET PAGESIZE 0');
    DBMS_OUTPUT.PUT_LINE('SET FEEDBACK OFF');
    DBMS_OUTPUT.PUT_LINE('SET LIN 1000');
    DBMS_OUTPUT.PUT_LINE('SET AUTOTRACE TRACEONLY;');
    DBMS_OUTPUT.PUT_LINE('');

    -- Find the child cursor with the most recently captured bind values
    BEGIN
        SELECT MIN(child_number) INTO v_child
        FROM v$sql_bind_capture
        WHERE sql_id = v_sql_id 
        AND value_string IS NOT NULL;
    EXCEPTION
        WHEN NO_DATA_FOUND THEN
            v_child := 0;
    END;

    -- Declare the bind variables
    DBMS_OUTPUT.PUT_LINE('-- 1. Declare the bind variables');
    FOR b IN (
        SELECT name, datatype_string
        FROM v$sql_bind_capture
        WHERE sql_id = v_sql_id
        AND child_number = NVL(v_child, 0)
        ORDER BY position
    ) LOOP
        DECLARE
            v_type     VARCHAR2(100);
            v_var_name VARCHAR2(100) := LTRIM(b.name, ':');
        BEGIN
            IF b.datatype_string LIKE 'NUMBER%' THEN
                v_type := 'NUMBER';
            ELSIF b.datatype_string LIKE 'NVARCHAR2%' THEN
                v_type := 'NVARCHAR2(4000)';
            ELSE
                v_type := 'VARCHAR2(4000)';
            END IF;
            DBMS_OUTPUT.PUT_LINE('variable ' || v_var_name || ' ' || v_type);
        END;
    END LOOP;
    DBMS_OUTPUT.PUT_LINE('');

    -- Assign values to the bind variables
    DBMS_OUTPUT.PUT_LINE('-- 2. Assign values to the bind variables');
    FOR b IN (
        SELECT name, datatype_string, value_string
        FROM v$sql_bind_capture
        WHERE sql_id = v_sql_id
        AND child_number = NVL(v_child, 0)
        ORDER BY position
    ) LOOP
        IF b.value_string IS NULL THEN
            DBMS_OUTPUT.PUT_LINE('exec ' || b.name || ' := NULL;');
        ELSIF b.datatype_string LIKE 'NUMBER%' THEN
            DBMS_OUTPUT.PUT_LINE('exec ' || b.name || ' := ' || b.value_string || ';');
        ELSE
            DBMS_OUTPUT.PUT_LINE('exec ' || b.name || ' := ''' || REPLACE(b.value_string, '''', '''''') || ''';');
        END IF;
    END LOOP;
    DBMS_OUTPUT.PUT_LINE('');

    DBMS_OUTPUT.PUT_LINE('SET FEEDBACK ON;');
    DBMS_OUTPUT.PUT_LINE('');
    DBMS_OUTPUT.PUT_LINE('-- 3. Execute the query (No rows will print to terminal)');
    
    -- Output the Formatted SQL text from the CLOB safely in chunks
    v_offset := 1;
    WHILE v_offset <= DBMS_LOB.GETLENGTH(v_clob) LOOP
        DBMS_LOB.READ(v_clob, v_amount, v_offset, v_chunk);
        DBMS_OUTPUT.PUT(v_chunk);
        v_offset := v_offset + v_amount;
    END LOOP;
    DBMS_OUTPUT.NEW_LINE;

    DBMS_OUTPUT.PUT_LINE('/');
    DBMS_OUTPUT.PUT_LINE('');

    -- Write Environment Teardown
    DBMS_OUTPUT.PUT_LINE('-- Restore terminal output for future commands');
    DBMS_OUTPUT.PUT_LINE('SET TERMOUT ON');
    DBMS_OUTPUT.PUT_LINE('SET FEEDBACK ON');

END;
/

SPOOL OFF
SET VERIFY ON
SET HEADING ON
SET PAGESIZE 50
PROMPT 
PROMPT >> Script &v_sql_id._&VCNAME._test_bind.sql generated successfully!
