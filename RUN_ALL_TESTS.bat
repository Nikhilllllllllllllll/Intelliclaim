@echo off
title IntelliClaim - Automated Verification Runner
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

set "PYTHONPATH=%PROJECT_ROOT%"
set "INTELLICLAIM_PY=%PYTHON_EXE%"

echo ====================================================================
echo   INTELLICLAIM - Running All 12 Automated Verification Suites
echo ====================================================================
echo   Python: "%PYTHON_EXE%"
echo.

powershell -NoProfile -Command "$py=$env:INTELLICLAIM_PY; $tests=@('tests/test_statutory_adjudication.py','tests/test_table_ocr.py','tests/test_forensics_demo.py','tests/test_multi_modal_forensics.py','tests/test_module_d_validators.py','tests/test_pdf_and_clinical_correlation.py','tests/test_hcx_pipeline.py','tests/test_inbox_and_settlement_pdf.py','tests/test_api_endpoints.py','tests/test_edge_cases_and_gaps.py','tests/test_ocr_and_normalized_db.py','tests/test_redteam_regressions.py'); $failed=0; foreach($t in $tests){ Write-Host ('Running ' + $t + '...') -ForegroundColor Cyan; & $py $t; if($LASTEXITCODE -ne 0){ $failed++ } }; $portUp = { param($h,$p) $c = New-Object System.Net.Sockets.TcpClient; try { $c.Connect($h,$p); $c.Close(); $true } catch { $false } }; if ((& $portUp '127.0.0.1' 8000) -and ((& $portUp 'localhost' 3000) -or (& $portUp '127.0.0.1' 3000)) -and $env:INTELLICLAIM_TEST_EMAIL -and $env:INTELLICLAIM_TEST_PASSWORD) { Write-Host 'Running tests/test_e2e_workbench.py (live server detected)...' -ForegroundColor Cyan; & $py tests/test_e2e_workbench.py; if($LASTEXITCODE -ne 0){ $failed++ } } else { Write-Host '[SKIP] tests/test_e2e_workbench.py (requires live servers on :8000 & :3000 plus INTELLICLAIM_TEST_EMAIL / INTELLICLAIM_TEST_PASSWORD)' -ForegroundColor Yellow }; Write-Host ''; if($failed -eq 0){ Write-Host 'ALL AUTOMATED VERIFICATION SUITES PASSED SUCCESSFULLY!' -ForegroundColor Green } else { Write-Host ($failed.ToString() + ' suite(s) failed.') -ForegroundColor Red; exit 1 }"
set "TEST_EXIT=%ERRORLEVEL%"

echo.
if "%~1"=="" if not defined CI pause
exit /b %TEST_EXIT%
