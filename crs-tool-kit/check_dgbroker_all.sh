#!/bin/bash
# check_dgbroker_all.sh
# Check Data Guard Broker status for all databases of the cluster.
# Default: databases, ORACLE_HOME and running instances are discovered from CRS (srvctl).
#          Can be executed from any node; dgmgrl runs (via ssh) on a node where an instance is running.
# Local mode (-l): discover instances from ps (ora_pmon) on the local server and use /etc/oratab.
# Created by Maicon Carneiro (dibiei.blog)

VERBOSE="N"
SHOW_ALL="N"
LOCAL_MODE="N"
NAME_FILTER=""
HOME_FILTER=""

usage() {
    echo "Usage: $0 [-d db_name_pattern] [-h oracle_home_pattern] [-l] [-v] [-a]"
    echo "  -d : Filter by database (db_unique_name) pattern, e.g. -d 'mars|venus' or -d '^c3g' (egrep)."
    echo "  -h : Filter by database home pattern/version, e.g. -h 19 or -h 23.26 (egrep over ORACLE_HOME path)."
    echo "  -l : Local mode: discover instances from ps output on this server (default is discovery from CRS)."
    echo "  -v : Verbose mode (show broker error descriptions)."
    echo "  -a : Show all databases (including with no Data Guard config)."
    exit 1
}

while getopts "d:h:lva" opt; do
    case $opt in
        d) NAME_FILTER="$OPTARG" ;;
        h) HOME_FILTER="$OPTARG" ;;
        l) LOCAL_MODE="Y" ;;
        v) VERBOSE="Y" ;;
        a) SHOW_ALL="Y" ;;
        *) usage ;;
    esac
done

GREEN=$'\e[1;32m'
YELLOW=$'\e[1;33m'
RED=$'\e[1;31m'
BOLD=$'\e[1m'
NC=$'\e[0m'

LOCAL_NODE=$(hostname -s)
TMP_OUT=$(mktemp /tmp/dgb_status.XXXXXX)
trap 'rm -f "$TMP_OUT"' EXIT

SSH_OPTS="-n -o BatchMode=yes -o ConnectTimeout=10 -o StrictHostKeyChecking=no -o LogLevel=ERROR"

# Locate the Grid Infrastructure home (srvctl)
find_grid_home() {
    local gh
    gh=$(awk -F= '/^crs_home=/{print $2}' /etc/oracle/olr.loc 2>/dev/null)
    [ -z "$gh" ] && gh=$(ps -ef | awk '/[o]hasd.bin/{print $8}' | sed 's#/bin/ohasd.bin##' | head -1)
    [ -z "$gh" ] && gh=$(grep -E '^\+ASM[0-9]*:' /etc/oratab 2>/dev/null | head -1 | cut -d: -f2)
    echo "$gh"
}

# Run dgmgrl for a given home/instance on a given node (local or via ssh)
run_broker() {
    local node="$1" oh="$2" sid="$3"
    local cmd="export ORACLE_HOME='$oh' ORACLE_SID='$sid'; export PATH=\"\$ORACLE_HOME/bin:\$PATH\"; dgmgrl / 'show configuration lag'"
    if [ "$node" == "$LOCAL_NODE" ]; then
        bash -c "$cmd" < /dev/null
    else
        ssh $SSH_OPTS "$node" "$cmd"
    fi
}

# Parse $TMP_OUT, fill globals and print the result line
report() {
    local sid="$1"
    CONNECTED_DATABASE=$(grep "Connected to" "$TMP_OUT" | awk '{print $3}' | xargs)
    PRIMARY_NAME=$(grep "Primary" "$TMP_OUT" | awk '{print $1}' | xargs)
    STANDBY_NAME=$(grep "Physical" "$TMP_OUT" | awk '{print $1}' | xargs)
    CONFIG_STATUS=$(grep -A1 "Configuration Status" "$TMP_OUT" | tail -1 | awk '{print $1}' | xargs)
    [ -z "$CONNECTED_DATABASE" ] && CONNECTED_DATABASE="NOT FOUND"
    [ -z "$CONFIG_STATUS" ] && CONFIG_STATUS="N/A"

    local color=$NC
    case "$CONFIG_STATUS" in
        SUCCESS) color=$GREEN ;;
        WARNING) color=$YELLOW ;;
        ERROR)   color=$RED ;;
    esac

    if [ "$CONFIG_STATUS" != "N/A" ] || [ "$SHOW_ALL" == "Y" ]; then
        printf "%-14s %-14s %-20s %-20s %-20s %s%-12s%s\n" \
            "$sid" "$2" "$CONNECTED_DATABASE" "$PRIMARY_NAME" "$STANDBY_NAME" "$color" "$CONFIG_STATUS" "$NC"
        if [ "$VERBOSE" == "Y" ] && [ "$CONFIG_STATUS" != "SUCCESS" ] && [ "$CONFIG_STATUS" != "N/A" ]; then
            sed -n '/Members:/,/Fast-Start/p' "$TMP_OUT" | grep -v -E "^$|Fast-Start|Members:" | sed 's/^/      /'
        fi
    fi
}

echo ""
echo "Status for all Data Guard Brokers | $(date)"
echo ""
LINE="======================================================================================================="
echo "$LINE"
printf "${BOLD}%-14s %-14s %-20s %-20s %-20s %-12s${NC}\n" "Database/SID" "Node" "Unique Name" "Primary" "Standby" "Status"
echo "$LINE"

if [ "$LOCAL_MODE" == "Y" ]; then
    # ---- Local discovery: ps + oratab ----
    for SID in $(ps -eo args= | awk '$1 ~ /^ora_pmon_/ {sub(/^ora_pmon_/,"",$1); print $1}' | sort -u); do
        OH=$(grep "^$SID:" /etc/oratab | head -1 | cut -d: -f2)
        [ -n "$NAME_FILTER" ] && ! echo "$SID" | grep -Eq "$NAME_FILTER" && continue
        [ -n "$HOME_FILTER" ] && ! echo "$OH" | grep -Eq "$HOME_FILTER" && continue
        : > "$TMP_OUT"
        [ -n "$OH" ] && run_broker "$LOCAL_NODE" "$OH" "$SID" > "$TMP_OUT" 2>&1
        report "$SID" "$LOCAL_NODE"
    done
else
    # ---- CRS discovery ----
    GRID_HOME=$(find_grid_home)
    SRVCTL="$GRID_HOME/bin/srvctl"
    if [ -z "$GRID_HOME" ] || [ ! -x "$SRVCTL" ]; then
        echo "ERROR: could not locate Grid Infrastructure home / srvctl. Use -l for local discovery."
        exit 2
    fi

    for DB in $("$SRVCTL" config database | sort); do
        [ -n "$NAME_FILTER" ] && ! echo "$DB" | grep -Eq "$NAME_FILTER" && continue

        CFG=$("$SRVCTL" config database -d "$DB" 2>/dev/null)
        OH=$(echo "$CFG" | awk -F': ' '/^Oracle home:/{print $2}')
        [ -n "$HOME_FILTER" ] && ! echo "$OH" | grep -Eq "$HOME_FILTER" && continue

        # Running instances: "Instance <inst> is running on node <node>"
        RUNNING=$("$SRVCTL" status database -d "$DB" 2>/dev/null | awk '/ is running on node /{print $2" "$NF}')
        if [ -z "$RUNNING" ]; then
            [ "$SHOW_ALL" == "Y" ] && printf "%-14s %-14s %-20s %-20s %-20s %s%-12s%s\n" "$DB" "-" "NOT RUNNING" "" "" "$NC" "N/A" "$NC"
            continue
        fi

        # Prefer the instance on the local node, otherwise the first running one
        PICK=$(echo "$RUNNING" | awk -v n="$LOCAL_NODE" '$2==n{print; exit}')
        [ -z "$PICK" ] && PICK=$(echo "$RUNNING" | head -1)
        INST=${PICK% *}
        NODE=${PICK#* }

        run_broker "$NODE" "$OH" "$INST" > "$TMP_OUT" 2>&1
        report "$DB" "$NODE"
    done
fi

echo "$LINE"
echo ""
