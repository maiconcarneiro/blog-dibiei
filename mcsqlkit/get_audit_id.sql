/*
 Script......: get_audit_id.sql
 Description.: Prints, column by column, the first UNIFIED_AUDIT_TRAIL record of an audit session id
               (dynamic SQL with DBMS_SQL, output via DBMS_OUTPUT).
 Syntax......: @get_audit_id
 Parameters..: none
 Example.....: @get_audit_id
 Notes.......: the AUDIT_SESSIONID is requested interactively
 Author......: Maicon Carneiro (dibiei.blog)
*/

set lines 400
set verify off;
undef AUDIT_SESSIONID

SET SERVEROUTPUT ON SIZE UNLIMITED;

DECLARE
  v_sessionid         NUMBER := &AUDIT_SESSIONID ; -- 1. Set the sessionid in a variable
  v_cursor            INTEGER;
  v_rows_fetched      INTEGER;
  v_col_count         INTEGER;
  v_desc_tab          DBMS_SQL.DESC_TAB;
  v_column_value      VARCHAR2(4000);
BEGIN
  -- Open a new cursor
  v_cursor := DBMS_SQL.OPEN_CURSOR;

  -- 2. Parse the SELECT * query
  DBMS_SQL.PARSE(v_cursor, 'SELECT * FROM unified_audit_trail WHERE sessionid = :id', DBMS_SQL.NATIVE);

  -- Bind the sessionid variable
  DBMS_SQL.BIND_VARIABLE(v_cursor, ':id', v_sessionid);

  -- Execute the query
  v_rows_fetched := DBMS_SQL.EXECUTE(v_cursor);

  -- Describe the columns to get their names and types
  DBMS_SQL.DESCRIBE_COLUMNS(v_cursor, v_col_count, v_desc_tab);

  -- Define the buffer for each column
  FOR i IN 1..v_col_count LOOP
    DBMS_SQL.DEFINE_COLUMN(v_cursor, i, v_column_value, 4000);
  END LOOP;

  -- Fetch the rows and print the column data
  IF DBMS_SQL.FETCH_ROWS(v_cursor) > 0 THEN
    DBMS_OUTPUT.PUT_LINE('--------------------------------------------------');
    DBMS_OUTPUT.PUT_LINE('Audit Record for Session ID: ' || v_sessionid);
    DBMS_OUTPUT.PUT_LINE('--------------------------------------------------');

    -- 3. Loop through columns dynamically and print them
    FOR i IN 1..v_col_count LOOP
      DBMS_SQL.COLUMN_VALUE(v_cursor, i, v_column_value);
      DBMS_OUTPUT.PUT_LINE(RPAD(v_desc_tab(i).col_name, 30) || ': ' || v_column_value);
    END LOOP;
    DBMS_OUTPUT.PUT_LINE('--------------------------------------------------');
  ELSE
    DBMS_OUTPUT.PUT_LINE('Error: No audit record found for session ID ' || v_sessionid);
  END IF;

  -- Close the cursor
  DBMS_SQL.CLOSE_CURSOR(v_cursor);

EXCEPTION
  WHEN OTHERS THEN
    -- Ensure the cursor is closed even if an error occurs
    IF DBMS_SQL.IS_OPEN(v_cursor) THEN
      DBMS_SQL.CLOSE_CURSOR(v_cursor);
    END IF;
    DBMS_OUTPUT.PUT_LINE('An unexpected error occurred: ' || SQLERRM);
END;
/
