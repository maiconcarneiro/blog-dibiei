/*
 Script......: length.sql
 Description.: Returns the length of a given string.
 Syntax......: @length <STRING>
 Parameters..: STRING - text to be measured
 Example.....: @length c3bpu9sapxhpw
 Author......: Maicon Carneiro (dibiei.blog)
*/

select length('&1') as string_length from dual;