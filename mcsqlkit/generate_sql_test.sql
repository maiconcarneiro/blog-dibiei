/*
 Script......: generate_sql_test.sql
 Description.: Generates a script for a SQL_ID (spooled to SQL_ID_CONNAME_test_literal.sql) with the
               SQL text (V$SQLAREA) formatted and the bind variables replaced by the literal values
               captured in V$SQL_BIND_CAPTURE.
 Syntax......: @generate_sql_test <SQL_ID>
 Parameters..: SQL_ID - SQL identifier (must be in the cursor cache)
 Example.....: @generate_sql_test c3bpu9sapxhpw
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

SPOOL &v_sql_id._&VCNAME._test_literal.sql

DECLARE
    v_sql_id        VARCHAR2(13) := '&v_sql_id';
    v_clob          CLOB;
    v_child         NUMBER;
    v_val           VARCHAR2(4000);
    v_bind_base     VARCHAR2(100);
    
    v_amount    INTEGER := 8000;
    v_offset    INTEGER := 1;
    v_chunk     VARCHAR2(8000);
BEGIN
    -- 1. Get the original SQL text with the SYS_B binds
    BEGIN
        SELECT sql_fulltext
        INTO v_clob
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

    -- 2. Find the child cursor with the most recently captured bind values
    BEGIN
        SELECT MIN(child_number) INTO v_child
        FROM v$sql_bind_capture
        WHERE sql_id = v_sql_id 
        AND value_string IS NOT NULL;
    EXCEPTION
        WHEN NO_DATA_FOUND THEN
            v_child := 0;
    END;

    -- 3. Replace bind variables with their captured literal values
    FOR b IN (
        SELECT name, datatype_string, value_string
        FROM v$sql_bind_capture
        WHERE sql_id = v_sql_id
        AND child_number = NVL(v_child, 0)
        ORDER BY LENGTH(name) DESC, name DESC
    ) LOOP
        
        v_bind_base := LTRIM(b.name, ':');

        IF b.value_string IS NULL THEN
            v_val := 'NULL';
        ELSIF b.datatype_string LIKE 'NUMBER%' THEN
            v_val := b.value_string;
        ELSE
            v_val := '''' || REPLACE(b.value_string, '''', '''''') || '''';
        END IF;

        -- Replace the cursor-shared double-quoted format: :"SYS_B_03"
        v_clob := REPLACE(v_clob, ':"' || v_bind_base || '"', v_val);
        
        -- Also replace the standard format: :SYS_B_03
        v_clob := REPLACE(v_clob, ':' || v_bind_base, v_val);
        
    END LOOP;

    -- 4. Print the fully reconstructed and formatted SQL
    DBMS_OUTPUT.PUT_LINE('-- =========================================================');
    DBMS_OUTPUT.PUT_LINE('-- Reconstructed SQL for SQL_ID: ' || v_sql_id);
    DBMS_OUTPUT.PUT_LINE('-- (Literals injected from V$SQL_BIND_CAPTURE)');
    DBMS_OUTPUT.PUT_LINE('-- =========================================================');
    
    v_offset := 1;
    WHILE v_offset <= DBMS_LOB.GETLENGTH(v_clob) LOOP
        DBMS_LOB.READ(v_clob, v_amount, v_offset, v_chunk);
        DBMS_OUTPUT.PUT(v_chunk);
        v_offset := v_offset + v_amount;
    END LOOP;
    DBMS_OUTPUT.NEW_LINE;
    
    DBMS_OUTPUT.PUT_LINE('/');
    DBMS_OUTPUT.PUT_LINE('');
END;
/

SPOOL OFF
SET VERIFY ON
SET FEEDBACK ON
SET HEADING ON
SET PAGESIZE 50
PROMPT 
PROMPT >> Script &v_sql_id._&VCNAME._test_literal.sql generated successfully!
