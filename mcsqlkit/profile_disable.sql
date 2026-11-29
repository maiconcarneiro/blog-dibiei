/*
 Script......: profile_disable.sql
 Description.: Disables a SQL Profile (STATUS = DISABLED). Calls modify_profile_helper.sql.
 Syntax......: @profile_disable <PROFILE_NAME>
 Parameters..: PROFILE_NAME - SQL Profile name
 Example.....: @profile_disable SYS_SQLPROF_0123456789abcdef
 Author......: Maicon Carneiro (dibiei.blog)
*/

@modify_profile_helper &1 STATUS DISABLED