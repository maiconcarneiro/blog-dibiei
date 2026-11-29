/*
 Script......: set.sql
 Description.: Switches the session to another container (ALTER SESSION SET CONTAINER) and re-runs login.sql
               to refresh the toolkit variables (prompt, DBID, repository type).
 Syntax......: @set <CON_NAME>
 Parameters..: CON_NAME - container (PDB or CDB$ROOT) name
 Example.....: @set PDB1
 Author......: Maicon Carneiro (dibiei.blog)
*/

set verify off
set termout off

ALTER SESSION SET CONTAINER = &1;
@login

PROMP
