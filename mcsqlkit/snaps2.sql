/*
 Script......: snaps2.sql
 Description.: Lists the snapshot ids with their times.
               Dispatches to awr/awr-snaps2 or sp/sp-snaps2 according to _REPO_TYPE.
 Syntax......: @snaps2 <PERIOD>
 Parameters..: PERIOD - AWR = number of days, Statspack = number of hours
 Example.....: @snaps2 1
 Author......: Maicon Carneiro (dibiei.blog)
*/

@&_REPO_TYPE/&_REPO_TYPE-snaps2.sql &1