#!/bin/bash
# List all LMS (ora_lmsN_<SID> / asm_lmsN_<SID>) processes running on the current node
# and flag whether the LMS runs elevated (RT class, or TS with negative nice) or not (TS, nice 0).
# From 18c the main LMS process is always TS; the scheduling that matters is the one of the
# child THREAD named ora_lmsN_*, so this script inspects threads (ps -eL).
# For all databases/nodes of the cluster at once use check_lms_priority.py.
# Usage: lms_priority_check.sh [-i instance_filter]

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

FILTER=""
while getopts "i:h" opt; do
    case $opt in
        i) FILTER="$OPTARG" ;;
        *) echo "Usage: $0 [-i instance_name]"; exit 1 ;;
    esac
done

printf "%-8s %-10s %-10s %-22s %-5s %-5s %-5s %-6s %s\n" HOST PID LWP PROCESS CLS PRI NI RTPRIO STATUS

# Fields: pid lwp cls pri ni rtprio comm args. Keep only threads whose comm is ora_lmsN_*/asm_lmsN_*
# and whose process command line (args) is ora_lmsN_<instance>.
ps -eLo pid=,lwp=,cls=,pri=,ni=,rtprio=,comm=,args= 2>/dev/null | awk -v host="$(hostname -s)" -v f="$FILTER" \
    -v g="$GREEN" -v y="$YELLOW" -v n="$NC" '
$7 ~ /^(ora|asm)_lms[0-9]+_/ && $8 ~ /^(ora|asm)_lms[0-9]+_/ {
    if (f != "" && $8 !~ ("_" f "$")) next
    cls=$3
    if (cls=="RR" || cls=="FF") { st="RT"; c=g }
    else if (cls=="TS" && $5+0 < 0) { st="TS(nice " $5 ")"; c=g }
    else { st=cls; c=y }
    printf "%-8s %-10s %-10s %-22s %-5s %-5s %-5s %-6s %s%s%s\n", host,$1,$2,$8,cls,$4,$5,$6,c,st,n
    found=1
}
END { if (!found) print "No lms processes found on this node." }'
