/*
 Script......: kill_sid.sql
 Description.: Generates the ALTER SYSTEM KILL SESSION command for a given SID and instance.
               Calls kill.sql with the filter sid and inst_id.
 Syntax......: @kill_sid <SID> <INST_ID>
 Parameters..: SID     - session id
               INST_ID - instance number of the session
 Example.....: @kill_sid 1234 1
 Author......: Maicon Carneiro (dibiei.blog)
*/

@kill "sid=&1 and inst_id=&2"