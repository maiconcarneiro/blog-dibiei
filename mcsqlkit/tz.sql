/*
 Script......: tz.sql
 Description.: Shows the database time zone (DBTIMEZONE).
 Syntax......: @tz
 Parameters..: none
 Example.....: @tz
 Author......: Maicon Carneiro (dibiei.blog)
*/

col DB_TIMEZONE format a15
select dbtimezone as DB_TIMEZONE from dual;