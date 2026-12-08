@echo off
setlocal
chcp 65001 >nul
title Split verdict service (8003)

rem Starts only the split-verdict service on port 8003 (run.bat starts it together with everything else).
rem Uses the same Python environment as the NLP service: nlp\.venv
cd /d "%~dp0"

if not exist "..\nlp\.venv\Scripts\python.exe" (
  echo [ERROR] nlp\.venv was not found. Run run.bat once first - it creates the Python environment.
  pause
  exit /b 1
)

"..\nlp\.venv\Scripts\python.exe" -m uvicorn verify_server:app --host 127.0.0.1 --port 8003 --reload
