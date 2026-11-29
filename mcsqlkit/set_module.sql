/*
 Script......: set_module.sql
 Description.: Sets MODULE and ACTION of the current session using DBMS_APPLICATION_INFO.SET_MODULE.
 Syntax......: @set_module <MODULE> <ACTION>
 Parameters..: MODULE - module name
               ACTION - action name
 Example.....: @set_module MYAPP BATCH01
 Author......: Maicon Carneiro (dibiei.blog)
*/

exec dbms_application_info.set_module('&1','&2');