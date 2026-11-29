/*
 Script......: drop_profile.sql
 Description.: Drops a SQL Profile (DBMS_SQLTUNE.DROP_SQL_PROFILE).
 Syntax......: @drop_profile <PROFILE_NAME>
 Parameters..: PROFILE_NAME - name of the SQL Profile
 Example.....: @drop_profile SYS_SQLPROF_0123456789abcdef
 Author......: Maicon Carneiro (dibiei.blog)
*/

EXEC DBMS_SQLTUNE.DROP_SQL_PROFILE('&1');