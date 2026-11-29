/*
 Script......: whoami.sql
 Description.: Shows the database name and the current session identity (session user,
               authenticated identity, authentication method, LDAP server type, enterprise identity).
 Syntax......: @whoami
 Parameters..: none
 Example.....: @whoami
 Author......: Maicon Carneiro (dibiei.blog)
*/

set heading off
select 'DB_NAME (from v$database) : '||name,
       'SESSION_USER              : '||sys_context('USERENV','SESSION_USER'),
       'AUTHENTICATED_IDENTITY    : '||sys_context('USERENV','AUTHENTICATED_IDENTITY'),
       'AUTHENTICATION_METHOD     : '||sys_context('USERENV','AUTHENTICATION_METHOD'),
       'LDAP_SERVER_TYPE          : '||sys_context('USERENV','LDAP_SERVER_TYPE'),
       'ENTERPRISE_IDENTITY       : '||sys_context('USERENV','ENTERPRISE_IDENTITY')
from v$database;
set heading on;

