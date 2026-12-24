#!/usr/bin/env bash

set -u

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=common.sh
source "${SCRIPT_DIR}/common.sh"

stop_pidfile "前端" "$FRONTEND_PID_FILE" "vite"
stop_pidfile "后端" "$BACKEND_PID_FILE" "uvicorn"

if [[ -f "$MYSQL_STARTED_MARKER" ]]; then
  stop_pidfile "MySQL" "$MYSQL_PID_FILE" ".local/mysql8" 15
  rm -f "$MYSQL_STARTED_MARKER"
else
  echo "MySQL 不是由启动脚本拉起的，保持运行。"
fi
