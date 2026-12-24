@echo off
rem ==========================================================================
rem  agy-prompt-patcher (Vietnamese Edition) -- ONE-CLICK FACTORY RESTORE
rem
rem  Restores Antigravity back to shipping state:
rem    L3  rebuilds language_server.exe from permanent factory baseline
rem    L0  strips injected prompt matrix from all AGENTS.md channels
rem
rem  ASCII ONLY (CRLF) on purpose so Windows cmd.exe never mis-parses UTF-8.
rem ==========================================================================
chcp 65001 >nul 2>&1
setlocal enableextensions
title Antigravity Prompt Patcher - Khoi Phuc Goc

rem ---------------------------- CONFIG --------------------------------------
set "PYTHON=auto"
set "AGY_EXE="
rem --------------------------------------------------------------------------

cd /d "%~dp0"
if errorlevel 1 (
    echo [X] Khong the truy cap thu muc du an: %~dp0
    pause
    exit /b 2
)

if not "%AGY_EXE%"=="" set "AGY_LANGUAGE_SERVER=%AGY_EXE%"

if /I not "%PYTHON%"=="auto" goto have_python

set "PYTHON="
for %%C in ("py -3" "python" "python3") do (
    if not defined PYTHON (
        %%~C -c "import sys; sys.exit(0 if sys.version_info>=(3,9) else 1)" >nul 2>&1
        if not errorlevel 1 set "PYTHON=%%~C"
    )
)
if not defined PYTHON (
    echo [X] Khong tim thay Python 3.9 tro len ^(da thu: py -3, python, python3^).
    echo     Tai tai https://www.python.org/downloads/windows/
    pause
    exit /b 2
)

:have_python
%PYTHON% agy_patcher.py undo --workspace "%~dp0." --all-workspaces --include-gemini %*
set "RC=%errorlevel%"
echo.
pause
endlocal & exit /b %RC%
