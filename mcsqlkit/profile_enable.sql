/*
 Script......: profile_enable.sql
 Description.: Enables a SQL Profile (STATUS = ENABLED). Calls modify_profile_helper.sql.
 Syntax......: @profile_enable <PROFILE_NAME>
 Parameters..: PROFILE_NAME - SQL Profile name
 Example.....: @profile_enable SYS_SQLPROF_0123456789abcdef
 Author......: Maicon Carneiro (dibiei.blog)
*/

@modify_profile_helper &1 STATUS ENABLED