@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo Creating the Python environment...
  py -3 -m venv .venv
  if errorlevel 1 goto :failed
)

echo Checking backend dependencies...
".venv\Scripts\python.exe" -c "import fastapi, uvicorn, scipy, folium, shapely, psycopg, cryptography, urllib3" >nul 2>&1
if errorlevel 1 (
  ".venv\Scripts\python.exe" -m pip install -r backend\requirements.txt
  if errorlevel 1 goto :failed
)

".venv\Scripts\python.exe" -c "import json,urllib.request; d=json.load(urllib.request.urlopen('http://127.0.0.1:8000/api/area',timeout=2)); assert 'blocks' in d and 'name' in d" >nul 2>&1
if not errorlevel 1 goto :already_running

where npm.cmd >nul 2>&1
if errorlevel 1 goto :prebuilt
if not exist "frontend\node_modules" (
  call npm.cmd ci --prefix frontend
  if errorlevel 1 goto :failed
)
echo Building the frontend...
call npm.cmd run build --prefix frontend
if errorlevel 1 goto :failed
goto :run

:prebuilt
if not exist "frontend\dist\index.html" (
  echo Node.js is required to build the frontend. Install Node.js 22 or later.
  goto :failed
)

:run
echo.
echo Starting SiteWise at http://127.0.0.1:8000
echo Press Ctrl+C to stop.
".venv\Scripts\python.exe" -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
if errorlevel 1 goto :failed
exit /b 0

:already_running
echo SiteWise is already running at http://127.0.0.1:8000
start "" "http://127.0.0.1:8000"
exit /b 0

:failed
echo.
echo SiteWise could not start. Check the error above.
pause
exit /b 1
