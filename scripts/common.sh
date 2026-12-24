#!/usr/bin/env bash

# Shared paths and helpers for RoboVision start/stop scripts.

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

VENV_PY="$ROOT/.venv/bin/python"
ENV_FILE="$ROOT/backend/.env"
FRONTEND_VITE="$ROOT/frontend/node_modules/.bin/vite"

RUN_DIR="$ROOT/.run"
LOG_DIR="$ROOT/logs"
BACKEND_LOG="$LOG_DIR/backend.log"
FRONTEND_LOG="$LOG_DIR/frontend.log"
MYSQL_LOG="$LOG_DIR/mysql-local.log"

BACKEND_PID_FILE="$RUN_DIR/backend.pid"
FRONTEND_PID_FILE="$RUN_DIR/frontend.pid"
MYSQL_STARTED_MARKER="$RUN_DIR/mysql.started-by-script"

MYSQLD="$ROOT/.local/mysql8/usr/sbin/mysqld"
MYSQL_DATA="$ROOT/runtime/mysql-data"
MYSQL_SOCKET="$ROOT/runtime/mysqld.sock"
MYSQL_PID_FILE="$ROOT/runtime/mysqld.pid"

BACKEND_PORT=8000
FRONTEND_PORT=5173

fail() {
  echo "错误：$*" >&2
  exit 1
}

port_open() {
  local port="${1:?port is required}"
  (exec 3<>"/dev/tcp/127.0.0.1/${port}") >/dev/null 2>&1
}

read_db_settings() {
  [[ -f "$ENV_FILE" ]] || fail "未找到 backend/.env，请先按 README 准备环境配置。"

  local line url
  line="$(grep -E '^DATABASE_URL=' "$ENV_FILE" | tail -n1 || true)"
  [[ -n "$line" ]] || fail "backend/.env 中缺少 DATABASE_URL。"

  url="${line#DATABASE_URL=}"
  url="${url%\"}"
  url="${url#\"}"
  url="${url%\'}"
  url="${url#\'}"

  DB_HOST="$(printf '%s' "$url" | sed -nE 's#^[^@]*@([^:/]+)(:[0-9]+)?/.*#\1#p')"
  DB_PORT="$(printf '%s' "$url" | sed -nE 's#^[^@]*@[^:/]+:([0-9]+)/.*#\1#p')"
  DB_HOST="${DB_HOST:-127.0.0.1}"
  DB_PORT="${DB_PORT:-3306}"
}

wait_for_port() {
  local port="$1"
  local seconds="${2:-60}"
  local i

  for ((i = 1; i <= seconds; i++)); do
    if port_open "$port"; then
      return 0
    fi
    sleep 1
  done
  return 1
}

wait_for_http() {
  local url="$1"
  local seconds="${2:-60}"
  local pid="${3:-}"
  local i

  for ((i = 1; i <= seconds; i++)); do
    if curl -fsS --max-time 2 "$url" >/dev/null 2>&1; then
      return 0
    fi
    if [[ -n "$pid" ]] && ! kill -0 "$pid" 2>/dev/null; then
      return 2
    fi
    sleep 1
  done
  return 1
}

show_log_tail() {
  local file="$1"
  [[ -f "$file" ]] || return 0
  echo "--- ${file} 末尾 ---" >&2
  tail -n 30 "$file" >&2
}

terminate_pid() {
  local pid="${1:-}"
  local wait_seconds="${2:-5}"
  local deadline=$((SECONDS + wait_seconds))

  [[ -n "$pid" ]] || return 0
  if ! kill -0 "$pid" 2>/dev/null; then
    return 0
  fi

  kill "$pid" 2>/dev/null || true
  while kill -0 "$pid" 2>/dev/null && ((SECONDS < deadline)); do
    sleep 0.25
  done
  if kill -0 "$pid" 2>/dev/null; then
    kill -9 "$pid" 2>/dev/null || true
  fi
}

stop_pidfile() {
  local name="$1"
  local pidfile="$2"
  local pattern="${3:-}"
  local wait_seconds="${4:-5}"
  local pid

  if [[ ! -f "$pidfile" ]]; then
    echo "${name}：未找到 PID 文件，跳过"
    return 0
  fi

  pid="$(cat "$pidfile" 2>/dev/null || true)"
  if [[ -z "$pid" ]] || ! kill -0 "$pid" 2>/dev/null; then
    echo "${name}：进程未运行，清理 PID 文件"
    rm -f "$pidfile"
    return 0
  fi

  if [[ -n "$pattern" && -r "/proc/${pid}/cmdline" ]]; then
    if ! tr '\0' ' ' < "/proc/${pid}/cmdline" | grep -Fq -- "$pattern"; then
      echo "跳过 ${name}：PID ${pid} 与预期命令不匹配" >&2
      return 1
    fi
  fi

  echo "停止 ${name}（PID ${pid}）..."
  terminate_pid "$pid" "$wait_seconds"
  rm -f "$pidfile"
  echo "${name} 已停止"
}
