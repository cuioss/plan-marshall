#!/bin/bash
# Mock Maven wrapper: a test-phase run that executed no test

LOG_FILE=""
while [[ $# -gt 0 ]]; do
    case "$1" in
        -l) LOG_FILE="$2"; shift 2 ;;
        *) shift ;;
    esac
done

if [[ -z "$LOG_FILE" ]]; then
    echo "Error: No log file specified with -l flag" >&2
    exit 1
fi

cat > "$LOG_FILE" << 'EOF'
[INFO] Scanning for projects...
[INFO] BUILD SUCCESS
EOF

exit 0
