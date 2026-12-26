@echo off
setlocal EnableDelayedExpansion
chcp 65001 >nul
rem =============================================================================
rem MOSFET Eval Studio V1.11
rem Copyright (C) 2026 Aaron Fang (https://github.com/zoiyrxif/)
rem Initiated, authored, and developed by Aaron Fang.
rem License: GNU General Public License v3.0 (GPL-3.0) - see LICENSE file.
rem Integrates:
rem   - GeckoCIRCUITS (https://github.com/geckocircuits/GeckoCIRCUITS, GPL-3.0)
rem Inspired by & Acknowledgements (no source code copied):
rem   - fetlib (https://github.com/fl4p/fetlib)
rem   - transistordatabase (https://github.com/upb-lea/transistordatabase, GPL-3.0)
rem Provided "AS-IS" without warranty, for engineering evaluation reference only.
rem =============================================================================
cd /d "%~dp0"

set "PY="
rem 1. Prefer previously verified environment saved in runtime_env.json
if exist "runtime_env.json" (
    for /f "usebackq delims=" %%I in (`powershell -NoProfile -Command "try { $p = (Get-Content 'runtime_env.json' -Raw | ConvertFrom-Json).python; if ($p -and (Test-Path $p)) { Write-Output $p } } catch {}"`) do set "PY=%%I"
)

rem 2. Auto-detect any qualifying local Python environment (version 3.9-3.14 + required deps)
if "%PY%"=="" (
    for %%C in (
        "C:\Users\0day\CODE\runtime\venvs\codex-py311\Scripts\python.exe"
        "%USERPROFILE%\CODE\runtime\venvs\codex-py311\Scripts\python.exe"
        "%~dp0.venv\Scripts\python.exe"
        "python"
    ) do (
        if "!PY!"=="" (
            %%~C -c "import sys,fitz,cv2,numpy,scipy,PIL,bs4; assert (3,9)<=sys.version_info[:2]<(3,15)" >nul 2>nul
            if !errorlevel! equ 0 set "PY=%%~C"
        )
    )
)

rem 3. Fallback to any available python so homepage env-check can report exact missing deps
if "%PY%"=="" set "PY=python"

echo [MOSFET Eval Studio] Using Python: %PY%
echo Starting server on http://127.0.0.1:8765/index.html ...
"%PY%" server.py --port 8765
pause
