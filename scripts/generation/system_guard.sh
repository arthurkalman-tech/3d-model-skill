#!/bin/bash
# Second guard for local generation on macOS: kills the command if the memory AVAILABLE to the whole system
# (free + inactive + speculative pages) falls under a threshold. It watches the system, not the process: MLX memory
# is not in the process's RSS.
#   ./system_guard.sh <min_available_gb> <log_file> -- <command...>
MIN_GB=$1; LOG=$2; shift 3
"$@" > "$LOG" 2>&1 &
PID=$!
LOWEST=999
PAGE=$(sysctl -n hw.pagesize)
while kill -0 "$PID" 2>/dev/null; do
  AVAIL=$(vm_stat | awk -v p="$PAGE" '/Pages free|Pages inactive|Pages speculative/ {gsub(/\./,"",$NF); s+=$NF} END {print int(s*p/1073741824)}')
  [ "$AVAIL" -lt "$LOWEST" ] && LOWEST=$AVAIL
  if [ "$AVAIL" -lt "$MIN_GB" ]; then
    kill -9 "$PID"; echo "SYSTEM_GUARD stopped: ${AVAIL} GB available < ${MIN_GB} GB" | tee -a "$LOG"; break
  fi
  sleep 0.5
done
wait "$PID" 2>/dev/null; CODE=$?
echo "SYSTEM_GUARD done, exit ${CODE}, lowest available ${LOWEST} GB" | tee -a "$LOG"
exit $CODE
