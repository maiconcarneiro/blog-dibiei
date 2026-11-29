/*
 Script......: getawr22.sql
 Description.: Generates the AWR HTML report for a single snapshot interval (END_SNAP - 1 to END_SNAP).
               Shortcut that calls getawr2.sql.
 Syntax......: @getawr22 <END_SNAP> <INST_ID>
 Parameters..: END_SNAP - final AWR snapshot id (begin snap = END_SNAP - 1)
               INST_ID  - instance number (0 = Global/RAC report)
 Example.....: @getawr22 104786 0
 Author......: Maicon Carneiro (dibiei.blog)
*/

@getawr2 (&1)-1 &1 &2