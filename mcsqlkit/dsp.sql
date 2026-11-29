/*
 Script......: dsp.sql
 Description.: Cursor cache (GV$SQL) statistics for one SQL_ID grouped by plan hash value,
               with averages per execution. Saves the SQL_ID in _LAST_SQL_ID and calls
               ds_filter.sql (version-specific variant chosen by _VERSION_SUFFIX).
 Syntax......: @dsp <SQL_ID>
 Parameters..: SQL_ID - SQL identifier
 Example.....: @dsp c3bpu9sapxhpw
 Author......: Maicon Carneiro (dibiei.blog)
*/

def _LAST_SQL_ID=&1;
@ds_filter&_VERSION_SUFFIX sql_id,plan_hash_value sql_id='&1' 1