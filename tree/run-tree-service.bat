@echo off
setlocal
chcp 65001 >nul
title Word Tree - lookup service (port 8001)
cd /d "%~dp0"

if not exist "tree.sqlite" (
  echo [ERROR] tree.sqlite was not found. Build the index first ^(about 18 minutes the first time^):
  echo         ..\nlp\.venv\Scripts\python.exe build_index.py
  pause
  exit /b 1
)

:run
echo Starting word-tree service at http://127.0.0.1:8001  (API docs: http://127.0.0.1:8001/docs)
"..\nlp\.venv\Scripts\python.exe" -m uvicorn tree_server:app --host 127.0.0.1 --port 8001 --reload
echo.
echo [WARN] The word-tree service stopped. Restarting in 3 seconds... (close this window to quit)
timeout /t 3 /nobreak >nul
goto run
