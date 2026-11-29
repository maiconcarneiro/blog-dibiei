/*
 Script......: toplevel2.sql
 Description.: GV$SQL metrics grouped by SQL_ID for the SQL_IDs found in GV$ACTIVE_SESSION_HISTORY
               under a given top level SQL_ID. Calls ds_filter.sql.
 Syntax......: @toplevel2 <TOP_LEVEL_SQL_ID>
 Parameters..: TOP_LEVEL_SQL_ID - SQL_ID of the top level call (e.g. PL/SQL block)
 Example.....: @toplevel2 8xyz12abc34de
 Author......: Maicon Carneiro (dibiei.blog)
*/

@ds_filter sql_id "sql_id in (select distinct sql_id from GV$ACTIVE_SESSION_HISTORY where top_level_sql_id = '&1')" 2