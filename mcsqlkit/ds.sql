/*
 Script......: ds.sql
 Description.: Statistics of a SQL ID from GV$SQL with avg values per execution, grouped by SQL ID.
               Calls ds_filter (or ds_filter11 / ds_filter12 according to _VERSION_SUFFIX) and saves _LAST_SQL_ID.
 Syntax......: @ds <SQL_ID>
 Parameters..: SQL_ID     - SQL identifier
 Example.....: @ds 7h35uxf5uhmm1
 Author......: Maicon Carneiro (dibiei.blog)
*/

def _LAST_SQL_ID=&1;
@ds_filter&_VERSION_SUFFIX sql_id sql_id='&1' 1
