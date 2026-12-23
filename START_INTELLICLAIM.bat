@echo off
title IntelliClaim Live Launcher
setlocal EnableExtensions

set "PROJECT_ROOT=%~dp0"
if "%PROJECT_ROOT:~-1%"=="\" set "PROJECT_ROOT=%PROJECT_ROOT:~0,-1%"
cd /d "%PROJECT_ROOT%"

set "PYTHON_EXE="
if exist "%PROJECT_ROOT%\.venv\Scripts\python.exe" (
    "%PROJECT_ROOT%\.venv\Scripts\python.exe" -c "import sys" >nul 2>&1
    if not errorlevel 1 set "PYTHON_EXE=%PROJECT_ROOT%\.venv\Scripts\python.exe"
)
if not defined PYTHON_EXE (
    for /f "delims=" %%I in ('where python 2^>nul') do (
        if not defined PYTHON_EXE (
            "%%~I" -c "import sys" >nul 2>&1
            if not errorlevel 1 set "PYTHON_EXE=%%~I"
        )
    )
)
if not defined PYTHON_EXE (
    py -3 -c "import sys" >nul 2>&1
    if not errorlevel 1 (
        for /f "delims=" %%I in ('py -3 -c "import sys; print(sys.executable)" 2^>nul') do set "PYTHON_EXE=%%~I"
    )
)
if not defined PYTHON_EXE if exist "%LOCALAPPDATA%\Python\bin\python.exe" set "PYTHON_EXE=%LOCALAPPDATA%\Python\bin\python.exe"
if not defined PYTHON_EXE if exist "%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe" set "PYTHON_EXE=%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe"
if not defined PYTHON_EXE set "PYTHON_EXE=python"

set "INTELLICLAIM_ROOT=%PROJECT_ROOT%"
set "INTELLICLAIM_FRONTEND=%PROJECT_ROOT%\frontend"
set "INTELLICLAIM_PY=%PYTHON_EXE%"
set "PYTHONPATH=%PROJECT_ROOT%"

echo ====================================================================
echo   INTELLICLAIM - Starting Live Backend and Multi-Page Web Portal
echo ====================================================================
echo.

"%PYTHON_EXE%" -c "import uvicorn, fastapi" >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python environment missing uvicorn or fastapi.
    echo         Checked interpreter: "%PYTHON_EXE%"
    echo.
    pause
    exit /b 1
)

if not exist "%INTELLICLAIM_FRONTEND%\node_modules" (
    echo [ERROR] Frontend dependencies are missing in "%INTELLICLAIM_FRONTEND%\node_modules".
    echo         Run "npm.cmd install" inside the frontend folder first.
    echo.
    pause
    exit /b 1
)

where npm.cmd >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Node.js / npm.cmd was not found in PATH.
    echo         Please install Node.js LTS and try again.
    echo.
    pause
    exit /b 1
)

echo [1/3] Checking / Launching FastAPI Backend Server (Port 8000)...
powershell -NoProfile -Command "$c = New-Object System.Net.Sockets.TcpClient; try { $c.Connect('127.0.0.1', 8000); $c.Close(); exit 0 } catch { exit 1 }" >nul 2>&1
if errorlevel 1 (
    start "IntelliClaim Backend API (Port 8000)" powershell -NoProfile -NoExit -Command "Set-Location -LiteralPath $env:INTELLICLAIM_ROOT; & $env:INTELLICLAIM_PY -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload"
) else (
    echo       Backend port 8000 is already active. Reusing existing server.
)

echo [2/3] Checking / Launching React Web Portal (Port 3000)...
powershell -NoProfile -Command "$c = New-Object System.Net.Sockets.TcpClient; try { $c.Connect('127.0.0.1', 3000); $c.Close(); exit 0 } catch { exit 1 }" >nul 2>&1
if errorlevel 1 (
    start "IntelliClaim Web Portal (Port 3000)" powershell -NoProfile -NoExit -Command "Set-Location -LiteralPath $env:INTELLICLAIM_FRONTEND; & npm.cmd run dev"
) else (
    echo       Frontend port 3000 is already active. Reusing existing server.
)

echo [3/3] Waiting for both servers to become ready (up to 25 seconds)...
powershell -NoProfile -Command "$deadline = (Get-Date).AddSeconds(25); $bUp = $false; $fUp = $false; while ((Get-Date) -lt $deadline) { if (-not $bUp) { $c = New-Object System.Net.Sockets.TcpClient; try { $c.Connect('127.0.0.1', 8000); $c.Close(); $bUp = $true } catch {} }; if (-not $fUp) { $c = New-Object System.Net.Sockets.TcpClient; try { $c.Connect('127.0.0.1', 3000); $c.Close(); $fUp = $true } catch {} }; if ($bUp -and $fUp) { break }; Start-Sleep -Milliseconds 500 }; if (-not $bUp -or -not $fUp) { Write-Host ('[WARN] Servers did not open in 25s (Backend=' + $bUp + ', Frontend=' + $fUp + '). Check the opened server windows.') -ForegroundColor Yellow; exit 1 }"
if errorlevel 1 (
    echo.
    echo Please check the opened Backend / Frontend server windows for details.
    pause
    exit /b 1
)

echo [OK] Both servers are live! Opening your browser...
start "" "http://localhost:3000/"
start "" "http://127.0.0.1:8000/docs"
echo.
echo Live View opened: http://localhost:3000/
echo Keep the two opened server windows running while using IntelliClaim.
echo ====================================================================
ping -n 4 127.0.0.1 >nul
