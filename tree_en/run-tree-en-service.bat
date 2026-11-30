@echo off
setlocal
chcp 65001 >nul
title English Word Tree - lookup service (port 8002)
cd /d "%~dp0"

if not exist "tree_en.sqlite" (
  echo [ERROR] tree_en.sqlite was not found. Build the index first ^(under a minute^):
  echo         ..\nlp\.venv\Scripts\python.exe build_en_index.py
  pause
  exit /b 1
)

:run
echo Starting English word-tree service at http://127.0.0.1:8002  (API docs: http://127.0.0.1:8002/docs)
"..\nlp\.venv\Scripts\python.exe" -m uvicorn tree_en_server:app --host 127.0.0.1 --port 8002 --reload
echo.
echo [WARN] The English word-tree service stopped. Restarting in 3 seconds... (close this window to quit)
timeout /t 3 /nobreak >nul
goto run
