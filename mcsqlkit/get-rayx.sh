run_script(){
sqlplus -S / as sysdba <<EOF
@rayx $1
exit
EOF
}

mkdir -p output-get-rayx
cd output-get-rayx
run_script $1 > $1_${ORACLE_SID}_summary.txt