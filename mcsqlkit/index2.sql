/*
 Script......: index2.sql
 Description.: Lists the indexes of a table with their column list (ordered by column position)
               and last analyzed date, from DBA_IND_COLUMNS and DBA_IND_STATISTICS.
               Same as index.sql, but receives the table as a single OWNER.TABLE argument.
 Syntax......: @index2 <OWNER.TABLE>
 Parameters..: OWNER.TABLE - table owner and name separated by a dot
 Example.....: @index2 SOE.ORDERS
 Author......: Maicon Carneiro (dibiei.blog)
*/

  PROMP
  PROMP Report..: Column list of indexes
  PROMP Table...: &1

  set feedback off;
  var ownName varchar2(30);
  var tabName varchar2(30);
  exec :ownName := upper(substr('&1',1,instr('&1','.',1)-1));
  exec :tabName := upper(substr('&1',instr('&1','.',1)+1));
  set feedback on;

  SET LIN 1000
  COL INDEX_NAME    heading 'Index|Name'         FORMAT A30
  COL LAST_ANALYZED heading 'Last|Analyzed'      FORMAT a20
  COL INDEX_COLUMNS heading 'Index|Columns list' FORMAT A130
  SELECT i.index_name, 
         to_char(max((
          select max(last_analyzed)
            from dba_ind_statistics s
           where i.index_owner = s.owner 
	         and i.index_name  = s.index_name 
	         and i.table_owner = s.table_owner 
	         and i.table_name  = s.table_name 
         )) , 'YYYY-MM-DD HH24:MI:SS') as last_analyzed,
         LISTAGG(i.column_name, ', ') WITHIN GROUP (ORDER BY i.column_position) AS INDEX_COLUMNS
    FROM dba_ind_columns i
   WHERE 1=1 
     AND i.table_owner = :ownName
     AND i.table_name  = :tabName
GROUP BY i.index_name
ORDER BY i.index_name;
PROMP