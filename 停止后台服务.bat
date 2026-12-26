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
powershell -NoProfile -Command "try { Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8765/api/shutdown' -TimeoutSec 3 | Out-Null; Write-Host 'MOSFET Eval Studio 后台服务已安全停止。' -ForegroundColor Green } catch { Write-Host '未检测到正在运行的 8765 端口服务。' -ForegroundColor Yellow }"
pause
