#!/usr/bin/env bash
# 셀러 AI 비서 실행 (Mac / Linux)
cd "$(dirname "$0")" || exit 1
if command -v python3 >/dev/null 2>&1; then
  exec python3 server.py "$@"
elif command -v python >/dev/null 2>&1; then
  exec python server.py "$@"
else
  echo "파이썬 3이 필요합니다: https://www.python.org/downloads/"
  exit 1
fi
