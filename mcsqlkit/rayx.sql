/*
 Script......: rayx.sql
 Description.: SQL_ID X-ray: runs in sequence dsa, hsp, execs and elapsec (last 30 days, all instances), pall,
               sql-tab-idx, sql-tab-desc and generate_sql_test for the given SQL_ID.
 Syntax......: @rayx <SQL_ID>
 Parameters..: SQL_ID - SQL id to analyze
 Example.....: @rayx a6gfw65g1ggum
 Author......: Maicon Carneiro (dibiei.blog)
*/

set verify off
def vSQLID='&1'
@dsa &&vSQLID
@hsp &&vSQLID 30 0
@execs &&vSQLID 30 0
@elapsec &&vSQLID 30 0
@pall &&vSQLID
@sql-tab-idx &&vSQLID
@sql-tab-desc &&vSQLID
@generate_sql_test &&vSQLID