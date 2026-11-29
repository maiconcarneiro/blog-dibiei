# Script......: get-rayx.sh
# Description.: Runs rayx.sql (full SQL_ID diagnostic set) via sqlplus / as sysdba and saves
#               the output to output-get-rayx/SQL_ID_ORACLE_SID_summary.txt
# Syntax......: ./get-rayx.sh <SQL_ID>
# Parameters..: SQL_ID - SQL identifier
# Example.....: ./get-rayx.sh c3bpu9sapxhpw
# Author......: Maicon Carneiro (dibiei.blog)

run_script(){
sqlplus -S / as sysdba <<EOF
@rayx $1
exit
EOF
}

mkdir -p output-get-rayx
cd output-get-rayx
run_script $1 > $1_${ORACLE_SID}_summary.txt