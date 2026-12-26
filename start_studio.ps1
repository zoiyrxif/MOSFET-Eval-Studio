# =============================================================================
# MOSFET Eval Studio V1.11
# Copyright (C) 2026 Aaron Fang (https://github.com/zoiyrxif/)
# 本工具由 Aaron Fang 发起、编著及开发。 / Initiated, authored, and developed by Aaron Fang.
# License: GNU General Public License v3.0 (GPL-3.0) — see LICENSE file for details.
# Integrates / 集成调用：
#   - GeckoCIRCUITS (https://github.com/geckocircuits/GeckoCIRCUITS, GPL-3.0)
# Inspired by & Acknowledgements / 设计思路参考与致谢 (no source code copied):
#   - fetlib (https://github.com/fl4p/fetlib)
#   - transistordatabase (https://github.com/upb-lea/transistordatabase, GPL-3.0)
# Provided "AS-IS" without warranty, for engineering evaluation reference only.
# =============================================================================
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

$py = $null
$cfg = Join-Path $PSScriptRoot 'runtime_env.json'
if (Test-Path $cfg) {
    try {
        $saved = (Get-Content $cfg -Raw | ConvertFrom-Json).python
        if ($saved -and (Test-Path $saved)) { $py = $saved }
    } catch {}
}

if (-not $py) {
    $candidates = @(
        'C:\Users\0day\CODE\runtime\venvs\codex-py311\Scripts\python.exe',
        (Join-Path $PSScriptRoot '.venv\Scripts\python.exe'),
        'python'
    )
    foreach ($c in $candidates) {
        try {
            & $c -c "import sys,fitz,cv2,numpy,scipy,PIL,bs4; assert (3,9)<=sys.version_info[:2]<(3,15)" 2>$null
            if ($LASTEXITCODE -eq 0) { $py = $c; break }
        } catch {}
    }
}
if (-not $py) { $py = 'python' }

Write-Host "[MOSFET Eval Studio] Using Python: $py" -ForegroundColor Cyan
& $py server.py --port 8765
