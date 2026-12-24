@echo off
rem ==========================================================================
rem  agy-prompt-patcher (Vietnamese Edition) -- ONE-CLICK DEPLOY
rem
rem  1. Auto-detects Antigravity & applies L3 patch (--from-factory)
rem  2. Updates L0 UserRules across global + current + all recent workspaces
rem  3. Runs 6-layer doctor + independent byte-exact verification
rem
rem  ASCII ONLY (CRLF) on purpose so Windows cmd.exe never mis-parses UTF-8.
rem  All Vietnamese UI output is printed by Python (chcp 65001).
rem ==========================================================================
chcp 65001 >nul 2>&1
setlocal enableextensions
title Antigravity Prompt Patcher - Cai Dat Nhanh

rem ---------------------------- CONFIG --------------------------------------
set "PYTHON=auto"
set "AGY_EXE="
set "AGY_RECIPES=auto"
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
    echo     va tick "Add python.exe to PATH", sau do chay lai file nay.
    pause
    exit /b 2
)

:have_python
echo [1/3] Kiem tra nhi phan va ap dung tang L3 (%AGY_RECIPES%)...
%PYTHON% agy_patcher.py quick --from-factory --recipes "%AGY_RECIPES%" %*
set "RC=%errorlevel%"
if not "%RC%"=="0" (
    echo.
    pause
    endlocal & exit /b %RC%
)

echo.
echo [2/3] Cap nhat tang L0 UserRules cho toan bo workspace...
%PYTHON% agy_patcher.py inject --all-workspaces --workspace "%~dp0." --yes
set "RC=%errorlevel%"
if not "%RC%"=="0" (
    echo [X] Tiem tang L0 that bai ^(ma thoat %RC%^).
    pause
    endlocal & exit /b %RC%
)

echo.
echo [3/3] Chay kiem tra 6 lop va xac minh tung byte...
set "FAIL=0"
%PYTHON% agy_patcher.py doctor --recipes "%AGY_RECIPES%"
if errorlevel 1 set "FAIL=1"
%PYTHON% agy_patcher.py verify --workspace "%~dp0."
if errorlevel 1 set "FAIL=1"
echo.
if not "%FAIL%"=="0" echo [!] Kiem tra bao canh bao hoac loi ^(xem chi tiet o tren^).
pause
endlocal & exit /b %FAIL%
