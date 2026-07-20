#!/bin/bash
# NewsParser cron runner — called by crontab every 30 minutes
# Usage: crontab -e  →  add:
#   */30 * * * * /home/dev/NewsParser/scripts/run_pipeline.sh

cd /home/dev/NewsParser || exit 1
LOG_DIR="/home/dev/NewsParser/logs"
mkdir -p "$LOG_DIR"

TIMESTAMP=$(date +"%Y-%m-%d_%H:%M:%S")
LOG_FILE="${LOG_DIR}/pipeline_${TIMESTAMP}.log"

{
  echo "[${TIMESTAMP}] NewsParser pipeline start"
  echo "---"
  docker compose run --rm app python3 src/main.py --pipeline
  echo "[${TIMESTAMP}] NewsParser pipeline end"
} >> "$LOG_FILE" 2>&1

# Keep only last 7 days of logs
find "$LOG_DIR" -name "pipeline_*.log" -mtime +7 -delete
