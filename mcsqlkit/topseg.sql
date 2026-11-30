/*
 Script......: topseg.sql
 Description.: Shows the menu of available Top Segments scripts (topseglr, topsegpr, etc.).
               Dispatches to awr/awr-topseg.sql or sp/sp-topseg.sql according to _REPO_TYPE.
 Syntax......: @topseg
 Parameters..: none
 Example.....: @topseg
 Author......: Maicon Carneiro (dibiei.blog)
*/

@&_REPO_TYPE/&_REPO_TYPE-topseg.sql