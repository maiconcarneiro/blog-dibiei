/*
 Script......: f2.sql
 Description.: Sets a colored SQLcl prompt (user at connect identifier) and shows the instance
               name, status, host, database role, open mode and startup time (V$INSTANCE, V$DATABASE).
 Syntax......: @f2
 Parameters..: none
 Example.....: @f2
 Author......: Maicon Carneiro (dibiei.blog)
*/

set sqlprompt "@|blue _USER|@@@|green _CONNECT_IDENTIFIER|@@|blue > |@"
SELECT INSTANCE_NAME, STATUS, HOST_NAME, DATABASE_ROLE, OPEN_MODE, TO_CHAR(STARTUP_TIME,'YYYY-MM-DD HH24:MI:SS') AS STARTUP_TIME
FROM V$INSTANCE, V$DATABASE;
