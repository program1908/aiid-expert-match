@echo off
rem AIID Expert Match - one-click start on Windows.
rem   run.bat          API on :8000 and the web app on :3000 (production build), then opens the browser
rem   run.bat dev      the same, but the web app runs in dev mode with hot reload
rem   run.bat rebuild  rebuild the web app before starting, needed after code changes
rem   run.bat legacy   the original hackathon Streamlit app on :8501
rem First run needs internet: Python packages, the embedding model of about 530 MB and npm packages.
rem After that everything works offline. Set AIID_SKIP_START=1 to prepare everything without starting.
setlocal
cd /d "%~dp0"
title AIID Expert Match
set "MODE=%~1"

rem ---- 1. Python virtual environment
if exist ".venv\Scripts\python.exe" goto venv_ok
echo [1/6] Creating virtual environment .venv ...
py -3 -m venv .venv
if not errorlevel 1 goto venv_ok
echo py launcher failed, trying python ...
python -m venv .venv
if not errorlevel 1 goto venv_ok
echo ERROR: Python 3 was not found. Install Python 3.12 or newer from python.org and run again.
pause
exit /b 1
:venv_ok
echo [1/6] Python environment: .venv

rem ---- 2. Python dependencies
echo [2/6] Installing Python dependencies ...
.venv\Scripts\python.exe -m pip install --disable-pip-version-check -q -r requirements.txt
if errorlevel 1 echo WARNING: pip install failed. If packages are already installed the app may still work.

rem ---- 3. Embedding model, downloaded once with resume and checksum
if exist "models\potion-multilingual-128M\model.safetensors" goto model_ok
echo [3/6] Downloading the embedding model, about 530 MB, only once ...
.venv\Scripts\python.exe -m src.download_model
if errorlevel 1 echo WARNING: the model was not downloaded. Search will run in reduced mode without embeddings.
goto model_done
:model_ok
echo [3/6] Embedding model found.
:model_done

rem ---- 4. Metrics for the Metrics page
if exist "results\metrics.json" goto metrics_ok
echo [4/6] Computing metrics, about one minute ...
.venv\Scripts\python.exe evaluate.py --quiet
goto metrics_done
:metrics_ok
echo [4/6] Metrics found.
:metrics_done

if /i "%MODE%"=="legacy" goto legacy

rem ---- 5. Web app: Node.js 20+, npm packages, production build
where node >nul 2>nul
if errorlevel 1 goto no_node
node -e "process.exit(Number(process.versions.node.split('.')[0]) >= 20 ? 0 : 1)"
if errorlevel 1 goto no_node
if exist "frontend\node_modules\next\package.json" goto npm_ok
echo [5/6] Installing npm packages for the web app ...
pushd frontend
call npm ci --no-audit --no-fund
if errorlevel 1 call npm install --no-audit --no-fund
popd
:npm_ok
if /i "%MODE%"=="dev" goto build_done
if /i "%MODE%"=="rebuild" goto build
if exist "frontend\.next\BUILD_ID" goto build_found
:build
echo [5/6] Building the web app, about one minute ...
pushd frontend
call npm run build
if errorlevel 1 (
    popd
    echo ERROR: the web app build failed, see the messages above.
    pause
    exit /b 1
)
popd
goto build_done
:build_found
echo [5/6] Web app build found. Use run.bat rebuild after code changes.
:build_done

if "%AIID_SKIP_START%"=="1" (
    echo Environment is ready. AIID_SKIP_START=1, nothing is started.
    exit /b 0
)

rem ---- 6. Start the API and the web app in their own windows, wait until both answer, open the browser
echo [6/6] Starting the API on http://localhost:8000 and the web app on http://localhost:3000 ...
start "AIID API - port 8000" cmd /k ".venv\Scripts\python.exe -m uvicorn backend.main:app --port 8000"
if /i "%MODE%"=="dev" (
    start "AIID web app - port 3000" cmd /k "cd /d frontend && npm run dev"
) else (
    start "AIID web app - port 3000" cmd /k "cd /d frontend && npm run start"
)
echo Waiting for both servers, the first start takes about 15 seconds ...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$urls = 'http://localhost:8000/api/health', 'http://localhost:3000/ru'; for ($i = 0; $i -lt 120; $i++) { $ready = 0; foreach ($u in $urls) { try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 3 $u | Out-Null; $ready++ } catch {} }; if ($ready -eq $urls.Count) { exit 0 }; Start-Sleep -Seconds 1 }; exit 1"
if errorlevel 1 (
    echo WARNING: the servers did not answer within two minutes. Check the two server windows for errors.
    pause
    exit /b 1
)
echo Ready. Opening http://localhost:3000 ...
start "" "http://localhost:3000"
echo To stop the app, close the two server windows.
endlocal
exit /b 0

:no_node
echo ERROR: Node.js 20 or newer was not found. Install the LTS version from nodejs.org and run again.
echo Or run the hackathon version without Node.js:  run.bat legacy
pause
exit /b 1

:legacy
if "%AIID_SKIP_START%"=="1" (
    echo Environment is ready. AIID_SKIP_START=1, nothing is started.
    exit /b 0
)
echo [6/6] Starting the hackathon Streamlit app at http://localhost:8501 - press Ctrl+C to stop.
start "" /b powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Seconds 10; Start-Process 'http://localhost:8501'"
echo.| .venv\Scripts\python.exe -m streamlit run legacy\app.py --server.headless true
endlocal
