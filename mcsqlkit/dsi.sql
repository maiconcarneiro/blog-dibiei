/*
 Script......: dsi.sql
 Description.: Cursor cache (GV$SQL) statistics for one SQL_ID grouped by SQL_ID and instance,
               with averages per execution. Wrapper that calls ds_filter.sql.
 Syntax......: @dsi <SQL_ID>
 Parameters..: SQL_ID - SQL identifier
 Example.....: @dsi c3bpu9sapxhpw
 Author......: Maicon Carneiro (dibiei.blog)
*/

@ds_filter sql_id,inst_id "sql_id='&1'" 1,2