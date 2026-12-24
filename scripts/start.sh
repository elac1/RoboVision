#!/usr/bin/env bash

set -u

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=common.sh
source "${SCRIPT_DIR}/common.sh"

STARTED_MYSQL=0
STARTED_BACKEND=0
STARTED_FRONTEND=0
BACKEND_PID=""
FRONTEND_PID=""
SUCCESS=0

stop_started_mysql() {
  if command -v mysqladmin >/dev/null 2>&1; then
    mysqladmin --protocol=tcp -h 127.0.0.1 -P "$DB_PORT" -u root \
      shutdown >/dev/null 2>&1 || true
  fi

  local i
  for ((i = 1; i <= 15; i++)); do
    port_open "$DB_PORT" || break
    sleep 1
  done

  if port_open "$DB_PORT" && [[ -f "$MYSQL_PID_FILE" ]]; then
    terminate_pid "$(cat "$MYSQL_PID_FILE" 2>/dev/null || true)" 15
  fi
  rm -f "$MYSQL_STARTED_MARKER"
}

cleanup() {
  if [[ "$SUCCESS" -eq 1 ]]; then
    return 0
  fi

  echo "正在清理本次启动的服务..." >&2

  if [[ "$STARTED_FRONTEND" -eq 1 ]]; then
    terminate_pid "$FRONTEND_PID"
    rm -f "$FRONTEND_PID_FILE"
  fi
  if [[ "$STARTED_BACKEND" -eq 1 ]]; then
    terminate_pid "$BACKEND_PID"
    rm -f "$BACKEND_PID_FILE"
  fi
  if [[ "$STARTED_MYSQL" -eq 1 ]]; then
    stop_started_mysql
  fi
}

trap cleanup EXIT
trap 'exit 130' HUP INT TERM

[[ -x "$VENV_PY" ]] || fail "未找到 .venv，请先按 README 的“快速开始”安装后端依赖。"
[[ -x "$FRONTEND_VITE" ]] || fail "未找到前端依赖，请先在 frontend 目录执行 npm install。"
command -v curl >/dev/null 2>&1 || fail "未找到 curl，无法检查服务健康状态。"
command -v nohup >/dev/null 2>&1 || fail "未找到 nohup，无法在后台启动服务。"

mkdir -p "$LOG_DIR" "$RUN_DIR" "$ROOT/runtime"
read_db_settings

if ! command -v ffmpeg >/dev/null 2>&1; then
  echo "提示：未找到 ffmpeg，部分视频预览和转码功能可能失败。" >&2
fi

if [[ -f "$MYSQL_STARTED_MARKER" ]] && ! port_open "$DB_PORT"; then
  rm -f "$MYSQL_STARTED_MARKER"
fi

echo "检查 RoboVision 启动环境..."

if port_open "$DB_PORT"; then
  echo "MySQL 已在 127.0.0.1:${DB_PORT} 运行，复用现有实例。"
else
  if [[ "$DB_HOST" != "127.0.0.1" && "$DB_HOST" != "localhost" ]]; then
    fail "无法连接 MySQL（${DB_HOST}:${DB_PORT}），请先启动该数据库。"
  fi
  [[ -x "$MYSQLD" ]] || fail "MySQL 未运行，且未找到项目本地 MySQL。请先启动 MySQL。"
  [[ -d "$MYSQL_DATA" ]] || fail "MySQL 未运行，且未找到 runtime/mysql-data 数据目录。请先启动 MySQL。"

  if [[ -f "$MYSQL_PID_FILE" ]]; then
    old_pid="$(cat "$MYSQL_PID_FILE" 2>/dev/null || true)"
    if [[ -n "$old_pid" ]] && kill -0 "$old_pid" 2>/dev/null; then
      fail "检测到 MySQL 进程 ${old_pid}，但端口 ${DB_PORT} 未监听。请先处理该进程。"
    fi
    rm -f "$MYSQL_PID_FILE"
  fi
  rm -f "$MYSQL_SOCKET" "${MYSQL_SOCKET}.lock"

  echo "启动本地 MySQL（127.0.0.1:${DB_PORT}）..."
  if ! "$MYSQLD" --no-defaults \
    --datadir="$MYSQL_DATA" \
    --socket="$MYSQL_SOCKET" \
    --pid-file="$MYSQL_PID_FILE" \
    --port="$DB_PORT" \
    --bind-address=127.0.0.1 \
    --mysqlx=OFF \
    --log-error="$MYSQL_LOG" \
    --daemonize; then
    show_log_tail "$MYSQL_LOG"
    fail "MySQL 启动失败。"
  fi
  STARTED_MYSQL=1

  if ! wait_for_port "$DB_PORT" 60; then
    show_log_tail "$MYSQL_LOG"
    fail "MySQL 在 60 秒内未就绪。"
  fi
  touch "$MYSQL_STARTED_MARKER"
  echo "MySQL 已启动。"
fi

if port_open "$BACKEND_PORT"; then
  echo "检测到端口 ${BACKEND_PORT} 已有服务，等待后端健康检查..."
  if ! wait_for_http "http://127.0.0.1:${BACKEND_PORT}/api/health" 15; then
    fail "端口 ${BACKEND_PORT} 已被占用，但后端健康检查未通过。"
  fi
  echo "后端已在运行，复用现有进程。"
else
  echo "启动后端..."
  (
    cd "$ROOT/backend" || exit 1
    exec nohup "$VENV_PY" -m uvicorn app.main:app \
      --host 127.0.0.1 --port "$BACKEND_PORT" \
      </dev/null >"$BACKEND_LOG" 2>&1
  ) &
  BACKEND_PID=$!
  STARTED_BACKEND=1
  echo "$BACKEND_PID" > "$BACKEND_PID_FILE"

  if ! wait_for_http "http://127.0.0.1:${BACKEND_PORT}/api/health" 90 "$BACKEND_PID"; then
    show_log_tail "$BACKEND_LOG"
    fail "后端启动失败，请查看上面的日志。"
  fi
  echo "后端已启动。"
fi

if port_open "$FRONTEND_PORT"; then
  echo "检测到端口 ${FRONTEND_PORT} 已有服务，等待前端就绪..."
  if ! wait_for_http "http://127.0.0.1:${FRONTEND_PORT}/" 15; then
    fail "端口 ${FRONTEND_PORT} 已被占用，但前端页面无法访问。"
  fi
  echo "前端已在运行，复用现有进程。"
else
  echo "启动前端..."
  (
    cd "$ROOT/frontend" || exit 1
    exec nohup "$FRONTEND_VITE" \
      --host 127.0.0.1 --port "$FRONTEND_PORT" \
      </dev/null >"$FRONTEND_LOG" 2>&1
  ) &
  FRONTEND_PID=$!
  STARTED_FRONTEND=1
  echo "$FRONTEND_PID" > "$FRONTEND_PID_FILE"

  if ! wait_for_http "http://127.0.0.1:${FRONTEND_PORT}/" 60 "$FRONTEND_PID"; then
    show_log_tail "$FRONTEND_LOG"
    fail "前端启动失败，请查看上面的日志。"
  fi
  echo "前端已启动。"
fi

if [[ "${ROBOVISION_NO_BROWSER:-0}" != "1" ]]; then
  if command -v xdg-open >/dev/null 2>&1 &&
    [[ -n "${DISPLAY:-}" || -n "${WAYLAND_DISPLAY:-}" ]]; then
    (xdg-open "http://127.0.0.1:${FRONTEND_PORT}" >/dev/null 2>&1 &)
  elif command -v open >/dev/null 2>&1 && [[ "$(uname -s)" == "Darwin" ]]; then
    (open "http://127.0.0.1:${FRONTEND_PORT}" >/dev/null 2>&1 &)
  fi
fi

echo
echo "RoboVision 已就绪"
echo "  前端:     http://127.0.0.1:${FRONTEND_PORT}"
echo "  后端:     http://127.0.0.1:${BACKEND_PORT}"
echo "  API 文档: http://127.0.0.1:${BACKEND_PORT}/docs"
echo "  日志目录: ${LOG_DIR}"
echo "  演示账号: admin / Admin@12345，demo / Demo@12345"
echo "  兜底停止: cd \"${ROOT}\" && ./scripts/stop.sh"

if [[ "$STARTED_BACKEND" -eq 1 || "$STARTED_FRONTEND" -eq 1 ]]; then
  echo
  echo "服务运行中，按 Ctrl+C 停止本次启动的服务。"
  wait
  echo "本次启动的服务已退出。"
  exit 0
fi

SUCCESS=1
