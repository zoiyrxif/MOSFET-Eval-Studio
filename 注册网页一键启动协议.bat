@echo off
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
set "VBS=%~dp0launch_studio.vbs"
echo Registering Windows per-user URL protocol mosfet-studio:// (no admin required)...
reg add "HKCU\Software\Classes\mosfet-studio" /ve /d "URL:MOSFET Eval Studio Launcher" /f >nul
reg add "HKCU\Software\Classes\mosfet-studio" /v "URL Protocol" /d "" /f >nul
reg add "HKCU\Software\Classes\mosfet-studio\shell\open\command" /ve /d "wscript.exe \"%VBS%\" \"%%1\"" /f >nul
if %errorlevel% equ 0 (
    echo [OK] mosfet-studio:// registered!
    echo You can now click "Start Local Backend" directly inside index.html.
) else (
    echo [ERR] Failed to register protocol. Please double-click launch_studio.vbs directly.
)
pause
