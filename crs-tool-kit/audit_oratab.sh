#!/bin/bash

# Created and extensivelly tested by Maicon Carneiro with Oracle Restart and Oracle Clusterware environments
# This script will check the current ORACLE_HOME for databases registered in Grid and generate the commands to update oratab across all nodes.

# Define Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

NODE_FILE=""
NAME_FORMAT="db" # Default format

# Parse arguments
while getopts "g:t:" opt; do
    case $opt in
        g) NODE_FILE="$OPTARG" ;;
        t) NAME_FORMAT="$OPTARG" ;;
        *) 
            echo "Usage: $0 [-g node_group_file] [-t db|inst]"
            echo "  -g : Path to a file containing a list of nodes."
            echo "  -t : Format for oratab entry. 'db' for db_unique_name (default), 'inst' for instance_name."
            exit 1 
            ;;
    esac
done

if [[ "$NAME_FORMAT" != "db" && "$NAME_FORMAT" != "inst" ]]; then
    echo "Error: Format type (-t) must be either 'db' or 'inst'."
    exit 1
fi

if [ -f "/etc/oracle/olr.loc" ]; then
 source /etc/oracle/olr.loc
 export ORACLE_HOME=$crs_home
 export ORACLE_BASE=$($crs_home/bin/orabase)
 export PATH=$ORACLE_HOME/bin:$PATH
else
    echo "Error: /etc/oracle/olr.loc not found. Cannot determine ORACLE_HOME and ORACLE_BASE."
    exit 1
fi

# Detect Oracle Restart (single instance): olsnodes returns no nodes
IS_RESTART=0
if [ -z "$(olsnodes 2>/dev/null)" ]; then
    IS_RESTART=1
fi

# Determine the list of nodes
if [ $IS_RESTART -eq 1 ]; then
    # Oracle Restart: every DB resource belongs to the local server
    NODES=$(hostname -s)
elif [ -n "$NODE_FILE" ]; then
    if [ ! -f "$NODE_FILE" ]; then 
        echo "Error: Group file $NODE_FILE not found."
        exit 1
    fi
    NODES=$(cat "$NODE_FILE")
else
    # Dynamically fetch nodes from clusterware if no file is provided
    if ! command -v olsnodes &> /dev/null; then
        echo "Error: 'olsnodes' command not found. Run this from an Oracle Grid environment or use -g."
        exit 1
    fi
    NODES=$(olsnodes)
fi


echo "Retrieving CRS Database Configuration..."
# Run crsctl once and store it in memory for performance
CRS_OUTPUT=$(crsctl stat res -p -w "TYPE = ora.database.type")

# Create a temporary file to store fixup commands
FIXUP_SCRIPT=$(mktemp)

# Audit each node
for TARGET_NODE in $NODES; do
    echo -e "\n========================================================"
    echo -e " Auditing Node: $TARGET_NODE (Format: $NAME_FORMAT)"
    echo -e "========================================================"
    
    # Process the AWK script against the CRS output for the current TARGET_NODE
    NODE_EXPECTED=$(echo "$CRS_OUTPUT" | awk -v RS="" -v node="$TARGET_NODE" -v name_type="$NAME_FORMAT" -v restart="$IS_RESTART" '
    $0 ~ "USR_ORA_INST_NAME@SERVERNAME\\(" node "\\)" || (restart == 1 && $0 ~ /(^|\n)NAME=ora\./) {
        entry_name = ""; oh = ""; db_unique = ""; res_name = "";
        n = split($0, lines, "\n");
        for(i=1; i<=n; i++) {
            
            if (name_type == "inst") {
                # Extract Instance Name for this specific node
                if (lines[i] ~ "^USR_ORA_INST_NAME@SERVERNAME\\(" node "\\)=") {
                    entry_name = lines[i];
                    sub(/^[^=]+=[ \t]*/, "", entry_name);
                } else if (restart == 1 && lines[i] ~ /^USR_ORA_INST_NAME=/) {
                    # Oracle Restart has no per-server instance name
                    entry_name = lines[i];
                    sub(/^USR_ORA_INST_NAME=[ \t]*/, "", entry_name);
                }
            } else {
                # Extract DB unique name (DB_UNIQUE_NAME keeps the original case,
                # the resource NAME is always lowercase)
                if (lines[i] ~ /^DB_UNIQUE_NAME=./) {
                    db_unique = lines[i];
                    sub(/^DB_UNIQUE_NAME=/, "", db_unique);
                } else if (lines[i] ~ /^NAME=ora\./) {
                    res_name = lines[i];
                    sub(/^NAME=ora\./, "", res_name);
                    sub(/\.db$/, "", res_name);
                }
            }
            
            # Extract ORACLE_HOME
            if (lines[i] ~ /^ORACLE_HOME=/) { 
                oh = lines[i]; 
                sub(/^ORACLE_HOME=/, "", oh); 
            }
        }
        if (name_type == "db") entry_name = (db_unique != "") ? db_unique : res_name;
        if (entry_name != "" && oh != "") {
            print entry_name ":" oh ":N"
        }
    }' | sort -u)
    
    if [ -z "$NODE_EXPECTED" ]; then
        echo "No databases are configured in CRS to run on this node."
        continue
    fi
    
    # Retrieve the raw oratab (locally on Oracle Restart, via SSH on RAC)
    if [ $IS_RESTART -eq 1 ]; then
        RAW_ORATAB=$(cat /etc/oratab 2>/dev/null)
        SSH_STATUS=$?
        RUN_PREFIX="sh -c "
    else
        RAW_ORATAB=$(ssh -q -o BatchMode=yes -o ConnectTimeout=5 "$TARGET_NODE" "cat /etc/oratab 2>/dev/null")
        SSH_STATUS=$?
        RUN_PREFIX="ssh $TARGET_NODE "
    fi
    
    if [ $SSH_STATUS -ne 0 ]; then
        echo -e "[ ${RED}ERROR${NC} ] Unable to connect to $TARGET_NODE or read /etc/oratab via SSH."
        continue
    fi
    
    # Filter out comments and blank lines locally
    ACTUAL_ORATAB=$(echo "$RAW_ORATAB" | grep -v '^#' | grep -v '^$')
    
    # Compare expected vs actual
    echo "$NODE_EXPECTED" | while IFS=":" read -r exp_name exp_oh exp_rest; do
        # Skip empty lines
        [ -z "$exp_name" ] && continue
        
        # Count how many times the entry_name appears at the start of a line
        match_count=$(echo "$ACTUAL_ORATAB" | grep -c -E "^${exp_name}:")
        
        if [ "$match_count" -eq 0 ]; then
            echo -e "[ ${RED}MISSING${NC} ]  ${exp_name} is missing. Expected ORACLE_HOME: ${exp_oh}"
            echo "${RUN_PREFIX}\"echo '${exp_name}:${exp_oh}:N' >> /etc/oratab\"" >> "$FIXUP_SCRIPT"
            
        elif [ "$match_count" -gt 1 ]; then
            echo -e "[ ${YELLOW}DUPLICATED${NC}] ${exp_name} appears $match_count times. Expected ORACLE_HOME: ${exp_oh}"
            # Fixup: delete all occurrences, then append the single correct one
            echo "${RUN_PREFIX}\"sed -i '/^${exp_name}:/d' /etc/oratab && echo '${exp_name}:${exp_oh}:N' >> /etc/oratab\"" >> "$FIXUP_SCRIPT"
            
        else
            # Exactly 1 match found, check if ORACLE_HOME is correct
            actual_line=$(echo "$ACTUAL_ORATAB" | grep -E "^${exp_name}:")
            actual_oh=$(echo "$actual_line" | cut -d: -f2)
            
            if [ "$actual_oh" == "$exp_oh" ]; then
                echo -e "[ ${GREEN}OK${NC} ]       ${exp_name}:${exp_oh}:N"
            else
                echo -e "[ ${YELLOW}OBSOLETE${NC} ] ${exp_name} points to ${actual_oh}"
                echo -e "               Expected: ${exp_oh}"
                echo "${RUN_PREFIX}\"sed -i 's|^${exp_name}:.*|${exp_name}:${exp_oh}:N|g' /etc/oratab\"" >> "$FIXUP_SCRIPT"
            fi
        fi
    done
done

# Display Fixup Commands
echo -e "\n\n========================================================"
echo -e " FIXUP COMMANDS"
echo -e "========================================================"
if [ -s "$FIXUP_SCRIPT" ]; then
    cat "$FIXUP_SCRIPT"
    echo -e "\n# Please review the commands above and execute them manually as root."
else
    echo -e "${GREEN}All expected databases are perfectly configured across all nodes. No fixups required!${NC}"
fi

# Cleanup
rm -f "$FIXUP_SCRIPT"