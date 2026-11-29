/*
 Script......: modify_profile_helper.sql
 Description.: Changes an attribute of a SQL Profile using DBMS_SQLTUNE.ALTER_SQL_PROFILE.
               Helper called by profile_enable.sql and profile_disable.sql.
 Syntax......: @modify_profile_helper <PROFILE_NAME> <ATTR_NAME> <ATTR_VALUE>
 Parameters..: PROFILE_NAME - SQL Profile name
               ATTR_NAME    - attribute name (STATUS, NAME, DESCRIPTION, CATEGORY)
               ATTR_VALUE   - new attribute value
 Example.....: @modify_profile_helper SYS_SQLPROF_0123456789abcdef STATUS DISABLED
 Author......: Maicon Carneiro (dibiei.blog)
*/

BEGIN 
 DBMS_SQLTUNE.ALTER_SQL_PROFILE(name =>'&1', attribute_name=>'&2', value=>'&3');
END;
/