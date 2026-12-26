@echo off
setlocal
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
title MOSFET Eval Studio V1.11 - Auto Environment Setup (China Mirrors)
cd /d "%~dp0"

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0engine\setup_env.ps1" %*
set "EC=%ERRORLEVEL%"

if /i "%~1"=="-NoPause" exit /b %EC%
if /i "%~2"=="-NoPause" exit /b %EC%
echo.
pause
exit /b %EC%
