/*
 Script......: use_awr.sql
 Description.: Sets _REPO_TYPE to awr, so the dynamic wrapper scripts use the AWR version
               (awr-*.sql) instead of STATSPACK (sp-*.sql).
 Syntax......: @use_awr
 Parameters..: none
 Example.....: @use_awr
 Author......: Maicon Carneiro (dibiei.blog)
*/

def _REPO_TYPE="awr"