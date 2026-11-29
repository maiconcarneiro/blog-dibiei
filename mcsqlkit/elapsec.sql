/*
 Script......: elapsec.sql
 Description.: Matrix (day x hour) with the average elapsed time per execution of a SQL_ID in seconds,
               from AWR. Shortcut that calls elap.sql with UNIT = sec.
 Syntax......: @elapsec <SQL_ID> <DAYS> <INST_ID>
 Parameters..: SQL_ID  - SQL identifier
               DAYS    - number of days to look back (from trunc(sysdate))
               INST_ID - instance number (0 = all instances)
 Example.....: @elapsec c3bpu9sapxhpw 10 0
 Author......: Maicon Carneiro (dibiei.blog)
*/

@elap &1 &2 &3 sec