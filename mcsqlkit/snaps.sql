/*
 Script......: snaps.sql
 Description.: Matrix (day x hour) with the first snapshot id of each hour.
               Dispatches to awr/awr-snaps or sp/sp-snaps according to _REPO_TYPE.
 Syntax......: @snaps <DAYS>
 Parameters..: DAYS - number of days
 Example.....: @snaps 7
 Note........: the parameter is not passed explicitly, the called script reads the positional 1
 Author......: Maicon Carneiro (dibiei.blog)
*/

@&_REPO_TYPE/&_REPO_TYPE-snaps &1