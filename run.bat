@echo off
setlocal
chcp 65001 >nul
title German Compound Clinic - dev server

rem One launcher, one window: NLP service (8000) + split verdict service (8003) + web server (3000), all run by dev-all.mjs.
rem   http://localhost:3000          compound clinic (split + verdict: are all parts real German words? + evaluation panel)
rem The word trees (/tree 8001, /tree-en 8002) are paused: not started here, and their pages redirect to the main page.
rem   To bring the German tree back: set TREE_ENABLED = true in dev-all.mjs and in next.config.mjs.
rem Anything that is already running is left alone (no second copy, so no endless restart loop).
rem Always run from the folder this file lives in (works with non-ASCII paths).
cd /d "%~dp0"

where node >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Node.js was not found. Install it from https://nodejs.org and try again.
  pause
  exit /b 1
)

where python >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Python was not found. Install Python 3.10+ from https://www.python.org and try again.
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

if not exist "nlp\.venv\Scripts\python.exe" (
  echo Creating Python environment and installing NLP libraries... (first run only, a few minutes)
  python -m venv nlp\.venv
  if errorlevel 1 (
    echo [ERROR] Could not create the Python virtual environment.
    pause
    exit /b 1
  )
  nlp\.venv\Scripts\python.exe -m pip install --upgrade pip
  nlp\.venv\Scripts\python.exe -m pip install -r nlp\requirements.txt
  if errorlevel 1 (
    echo [ERROR] pip install failed.
    pause
    exit /b 1
  )
)

rem Browser: open now if the web server is already up, otherwise a few seconds after it starts.
call :listening 3000
if not errorlevel 1 (
  start "" http://localhost:3000
) else (
  start "" /b cmd /c "timeout /t 8 /nobreak >nul & start "" http://localhost:3000"
)

echo All servers run in this one window. Logs are tagged [nlp] [verify] [web].
echo Code changes (web and Python) are applied instantly - no restart needed.
echo Press Ctrl+C or close this window to stop everything.
echo.
node "%~dp0dev-all.mjs"
exit /b 0

rem errorlevel 0 = something is listening on the port, 1 = free
:listening
netstat -ano -p tcp | findstr /r /c:":%~1 .*LISTENING" >nul
exit /b %errorlevel%
