@echo off
setlocal
chcp 65001 >nul
title Word Tree - dev server

rem Starts the word-tree lookup service (port 8001), the web server (port 3000) and opens /tree in the browser.
rem Always run from the folder this file lives in (works with non-ASCII paths).
cd /d "%~dp0"

where node >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Node.js was not found. Install it from https://nodejs.org and try again.
  pause
  exit /b 1
)

if not exist "node_modules\" (
  echo Installing web dependencies...
  call npm install
  if errorlevel 1 (
    echo [ERROR] npm install failed.
    pause
    exit /b 1
  )
)

rem The lookup service runs on the same Python environment as the NLP service (run.bat creates it).
if not exist "nlp\.venv\Scripts\python.exe" (
  echo [ERROR] The Python environment nlp\.venv was not found. Run run.bat once first - it creates it.
  pause
  exit /b 1
)

if not exist "tree\tree.sqlite" (
  echo [ERROR] tree\tree.sqlite was not found. Build the index first ^(about 18 minutes the first time^):
  echo         nlp\.venv\Scripts\python.exe tree\build_index.py
  pause
  exit /b 1
)

rem Start the lookup service in its own window.
start "Word Tree service" cmd /c ""%~dp0tree\run-tree-service.bat""

rem Open the browser a few seconds after the servers start.
start "" /b cmd /c "timeout /t 8 /nobreak >nul & start "" http://localhost:3000/tree"

echo Starting web server at http://localhost:3000/tree
echo Code changes (web and Python) are applied instantly - no restart needed.
echo Press Ctrl+C to stop the web server. Close the "Word Tree service" window to stop the lookup service.
echo.

:run
call npm run dev
echo.
echo [WARN] The dev server stopped. Restarting in 3 seconds... (close this window to quit)
timeout /t 3 /nobreak >nul
goto run
