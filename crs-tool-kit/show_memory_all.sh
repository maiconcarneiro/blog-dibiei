#!/bin/bash
# script: show_memory_all.sh
# Show the SGA and PGA configuration for all running instances configured on /etc/oratab file.
#
# Created by Maicon Carneiro (dibiei.blog) | 2025-08-08
#
#

# specify a suffix to be filtered in oratab.
# example: specify the instance number
FILTER_SUFFIX="1"

# when is Oracle RAC but /etc/oratab is configured without instance number suffix
APPEND_INSTANCE_SUFFIX=""

echo "SET PAGESIZE 0 FEEDBACK OFF VERIFY OFF HEADING OFF ECHO OFF
set timing off;
spool last_status.txt
SELECT status FROM v\$instance;
spool off;
EXIT;
"> get_inst_status.sql

echo "SET PAGESIZE 0 FEEDBACK OFF VERIFY OFF HEADING OFF ECHO OFF
set timing off;
set lines 100
col value format a100
spool last_params.env;
select name || '=' || display_value as value
from v\$parameter
where name in (
 'sga_target','sga_max_size',
 'memory_max_target','memory_target',
 'pga_aggregate_target', 'pga_aggregate_limit',
 'use_large_pages'
 )
order by 1;
spool off;
exit;
" > get_params.sql

ORACLE_PATH=""
ORIGINAL_PATH=$PATH

printf "%-12s %-12s %-15s %-15s %-20s %-20s %-10s\n" \
  "ORACLE_SID" "STATUS" "sga_max_size" "sga_target" "pga_aggregate_limit" "pga_aggregate_target" "use_large_pages"

IFS=$'\n'
for LINE in $(grep "$FILTER_SUFFIX:/" /etc/oratab | grep -E -v "+ASM|agent" | sort -t: -k2,2 -k1,1); do

 rm -f last_params.env
 rm -f last_status.txt

 VALUE_SID=$(echo $LINE | awk -F ":" '{print $1}')
 VALUE_HOME=$(echo $LINE | awk -F ":" '{print $2}')

 if [ ! -z "$APPEND_INSTANCE_SUFFIX" ]; then
   VALUE_SID=${VALUE_SID}${APPEND_INSTANCE_SUFFIX} 
 fi

 SID_DISPLAY=$VALUE_SID
 if [ ! -z "$FILTER_SUFFIX" ]; then
   SID_DISPLAY=${VALUE_SID%?}
 fi


 export ORACLE_SID=$VALUE_SID
 export ORACLE_HOME=$VALUE_HOME
 export PATH=$ORACLE_HOME/bin:$ORIGINAL_PATH

 sqlplus -s / as sysdba @get_inst_status.sql >> exec.log
 NOT_AVAILABLE=$(grep "ORACLE not available" last_status.txt | wc -l)
 LAST_STATUS=$(tr -s '[:space:]' ' ' < last_status.txt | sed 's/^ *//; s/ *$//')


 if [ "$NOT_AVAILABLE" -gt 0 ]; then
   LAST_STATUS="SHUTDOWN"
 fi

 if [ ! "$LAST_STATUS" == "SHUTDOWN" ]; then
   sqlplus -s / as sysdba @get_params.sql  >> exec.log
   chmod +x last_params.env
   source last_params.env
  
   #echo "DEBUG: ORACLE_SID = $VALUE_SID -> $VALUE_HOME -> $LAST_STATUS"

   printf "%-12s %-12s %-15s %-15s %-20s %-20s %-10s\n" \
     "$SID_DISPLAY" "$LAST_STATUS" "$sga_max_size" "$sga_target" "$pga_aggregate_limit" "$pga_aggregate_target" "$use_large_pages"
 
 else
   printf "%-12s %-12s %-15s %-15s %-20s %-20s %-10s\n" \
     "$SID_DISPLAY" "$LAST_STATUS" "" "" "" "" ""
 fi

done
unset IFS

rm -f last_params.env last_status.txt get_inst_status.sql get_params.sql exec.log