/*
 Script......: pall.sql
 Description.: Prints the DBMS_XPLAN.DISPLAY_CURSOR plan (full format) for every distinct plan hash value
               of a SQL_ID found in GV$SQL, using the lowest child number of each plan.
 Syntax......: @pall <SQL_ID>
 Parameters..: SQL_ID - SQL identifier
 Example.....: @pall c3bpu9sapxhpw
 Author......: Maicon Carneiro (dibiei.blog)
*/

SET LINESIZE 1000
SET PAGESIZE 10000
SET SERVEROUTPUT ON SIZE UNLIMITED FORMAT WRAPPED
SET VERIFY OFF
SET FEEDBACK OFF

PROMPT ***************************************************************************************************************************************
DECLARE
    v_db_name VARCHAR2(30);
BEGIN
    -- Get current database name
    v_db_name := SYS_CONTEXT('USERENV', 'DB_NAME');

    -- Loop through each distinct plan hash value currently in memory for the given SQL_ID
    FOR r_sql IN (
        SELECT sql_id, 
               plan_hash_value, 
               MIN(child_number) AS child_number
        FROM gv$sql
        WHERE sql_id = '&1'
        GROUP BY sql_id, plan_hash_value
        ORDER BY plan_hash_value
    ) LOOP
        -- Print the custom separator and header
        DBMS_OUTPUT.PUT_LINE('=====================================================================================================================================');
        DBMS_OUTPUT.PUT_LINE('-- DB Name: ' || v_db_name || '  | SQL ID: ' || r_sql.sql_id || ' |  Plan Hash Value: ' || r_sql.plan_hash_value);
        DBMS_OUTPUT.PUT_LINE('=====================================================================================================================================');

        -- Fetch and print the execution plan for this specific child cursor
        FOR r_plan IN (
            SELECT plan_table_output 
            FROM TABLE(DBMS_XPLAN.DISPLAY_CURSOR(
                sql_id          => r_sql.sql_id, 
                cursor_child_no => r_sql.child_number, 
                format          => 'ALL ALLSTATS LAST +OUTLINE +NOTE +PEEKED_BINDS +PROJECTION +ALIAS +COST +BYTES +PARALLEL +PARTITION'
            ))
        ) LOOP
            DBMS_OUTPUT.PUT_LINE(r_plan.plan_table_output);
        END LOOP;
        
        DBMS_OUTPUT.PUT_LINE(CHR(10)); -- Add a blank line between different plans for readability
    END LOOP;
END;
/

PROMPT ***************************************************************************************************************************************

SET FEEDBACK ON
SET VERIFY ON
