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
param(
    [switch]$ForceVenv,
    [switch]$SkipJdk,
    [switch]$SkipGecko,
    [switch]$CheckOnly,
    [switch]$NoPause
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 -bor [Net.SecurityProtocolType]::Tls13 } catch {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
}

$RootDir = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$VenvDir = Join-Path $RootDir '.venv'
$VenvPy  = Join-Path $VenvDir 'Scripts\python.exe'
$ToolsDir = Join-Path $RootDir 'tools'
$JdkDir   = Join-Path $ToolsDir 'jdk'
$JavaDir  = Join-Path $RootDir 'engine\java'
$GeckoJarDest = Join-Path $JavaDir 'GeckoCIRCUITS.jar'
$RuntimeJson = Join-Path $RootDir 'runtime_env.json'

# Official GeckoCIRCUITS v2.02 Release (GPL-3.0, fetched on demand instead of bundling JAR)
$GeckoReleaseUrls = @(
    @{ Name = 'GitHub 官方 Release v2.02'; Url = 'https://github.com/geckocircuits/GeckoCIRCUITS/releases/download/v2.02/GeckoCIRCUITS.zip' },
    @{ Name = '国内 GitHub 加速镜像 (ghfast)'; Url = 'https://ghfast.top/https://github.com/geckocircuits/GeckoCIRCUITS/releases/download/v2.02/GeckoCIRCUITS.zip' }
)

# Domestic China PyPI mirrors (live-verified fast mirrors + fallback)
$PyPiMirrors = @(
    @{ Name = '华为云 PyPI 镜像';     Url = 'https://repo.huaweicloud.com/repository/pypi/simple'; Host = 'repo.huaweicloud.com' },
    @{ Name = '腾讯云 PyPI 镜像';     Url = 'https://mirrors.cloud.tencent.com/pypi/simple';       Host = 'mirrors.cloud.tencent.com' },
    @{ Name = '阿里云 PyPI 镜像';     Url = 'https://mirrors.aliyun.com/pypi/simple/';             Host = 'mirrors.aliyun.com' },
    @{ Name = '清华大学 TUNA 镜像';   Url = 'https://pypi.tuna.tsinghua.edu.cn/simple';            Host = 'pypi.tuna.tsinghua.edu.cn' },
    @{ Name = 'PyPI 官方源(备用)';    Url = 'https://pypi.org/simple';                             Host = 'pypi.org' }
)

# Domestic China Python 3.11.9 x64 Windows installer mirrors
$PythonInstallerUrls = @(
    @{ Name = '华为云 Python 镜像';   Url = 'https://mirrors.huaweicloud.com/python/3.11.9/python-3.11.9-amd64.exe' },
    @{ Name = '淘宝 NPMMirror 镜像';  Url = 'https://registry.npmmirror.com/-/binary/python/3.11.9/python-3.11.9-amd64.exe' },
    @{ Name = 'Python 官方源(备用)';  Url = 'https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe' }
)

# Domestic China OpenJDK 21 portable ZIP directory mirrors
$JdkDirMirrors = @(
    @{ Name = '清华大学 TUNA Adoptium 21 镜像'; Url = 'https://mirrors.tuna.tsinghua.edu.cn/Adoptium/21/jdk/x64/windows/'; Pattern = 'href="([^"]*jdk[^"]*windows[^"]*\.zip)"' },
    @{ Name = '华为云 OpenJDK 21 镜像';         Url = 'https://mirrors.huaweicloud.com/openjdk/21/';                       Pattern = 'href="([^"]*windows-x64[^"]*\.zip)"' }
)

$RequiredPkgs = @('numpy>=1.24', 'scipy>=1.10', 'opencv-python>=4.8', 'PyMuPDF>=1.23', 'Pillow>=10.0', 'beautifulsoup4>=4.12')
$OptionalPkgs = @('rapidocr-onnxruntime>=1.3')

function Write-Step([string]$Msg) { Write-Host "`n==> $Msg" -ForegroundColor Cyan }
function Write-Ok([string]$Msg)   { Write-Host "    [OK] $Msg" -ForegroundColor Green }
function Write-Warn([string]$Msg) { Write-Host "    [WARN] $Msg" -ForegroundColor Yellow }
function Write-Err([string]$Msg)  { Write-Host "    [ERR] $Msg" -ForegroundColor Red }

function Test-PythonInfo([string]$ExePath) {
    if (-not $ExePath -or -not (Test-Path $ExePath)) { return $null }
    if ($ExePath -match 'WindowsApps') { return $null }
    try {
        $code = "import sys,json; v=sys.version_info[:3]; req=['fitz','cv2','numpy','scipy','PIL','bs4']; miss=[m for m in req if __import__('importlib.util').util.find_spec(m) is None]; ocr=__import__('importlib.util').util.find_spec('rapidocr_onnxruntime') is not None; print(json.dumps({'ver':list(v),'ver_str':'.'.join(map(str,v)),'ver_ok':(3,9)<=tuple(v[:2])<(3,15),'miss':miss,'ocr':ocr}))"
        $out = & $ExePath -c $code 2>$null
        if ($LASTEXITCODE -ne 0 -or -not $out) { return $null }
        $line = ($out | Where-Object { $_ -match '^\s*\{' } | Select-Object -Last 1)
        if (-not $line) { return $null }
        $obj = $line | ConvertFrom-Json
        return [pscustomobject]@{
            Path    = (Resolve-Path $ExePath).Path
            VerStr  = $obj.ver_str
            VerOk   = [bool]$obj.ver_ok
            Missing = @($obj.miss)
            HasOcr  = [bool]$obj.ocr
            Ready   = ([bool]$obj.ver_ok -and (@($obj.miss).Count -eq 0))
        }
    } catch { return $null }
}

function Find-AllPythons {
    $cands = New-Object System.Collections.Generic.List[string]
    if (Test-Path $RuntimeJson) {
        try {
            $saved = (Get-Content $RuntimeJson -Raw -Encoding UTF8 | ConvertFrom-Json).python
            if ($saved) { $cands.Add($saved) }
        } catch {}
    }
    if (Test-Path $VenvPy) { $cands.Add($VenvPy) }

    # py launcher
    if (Get-Command py -ErrorAction SilentlyContinue) {
        try {
            foreach ($ln in (& py -0p 2>&1)) {
                if ($ln -match '([A-Za-z]:\\[^\r\n"]+python\.exe)') { $cands.Add($Matches[1].Trim()) }
            }
        } catch {}
    }
    # PATH python
    foreach ($cmd in @('python', 'python3')) {
        foreach ($g in @(Get-Command $cmd -All -ErrorAction SilentlyContinue)) {
            if ($g.Source) { $cands.Add($g.Source) }
        }
    }
    # Common install & venv roots
    $patterns = @(
        (Join-Path $env:USERPROFILE 'CODE\runtime\venvs\*\Scripts\python.exe'),
        (Join-Path $env:USERPROFILE 'CODE\runtime\python*\python.exe'),
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python*\python.exe'),
        (Join-Path $env:USERPROFILE 'miniconda3\python.exe'),
        (Join-Path $env:USERPROFILE 'miniconda3\envs\*\python.exe'),
        (Join-Path $env:USERPROFILE 'anaconda3\python.exe'),
        'C:\Python*\python.exe'
    )
    foreach ($pat in $patterns) {
        Get-Item $pat -ErrorAction SilentlyContinue | ForEach-Object { $cands.Add($_.FullName) }
    }

    $seen = @{}
    $results = @()
    foreach ($c in $cands) {
        if (-not $c -or -not (Test-Path $c)) { continue }
        $rp = (Resolve-Path $c).Path
        $key = $rp.ToLowerInvariant()
        if ($seen.ContainsKey($key)) { continue }
        $seen[$key] = $true
        $info = Test-PythonInfo $rp
        if ($info) { $results += $info }
    }
    return $results
}

function Find-GeckoJar {
    $cands = New-Object System.Collections.Generic.List[string]
    if ($env:GECKO_JAR) { $cands.Add($env:GECKO_JAR) }
    $cands.Add((Join-Path $JavaDir 'GeckoCIRCUITS.jar'))
    $cands.Add((Join-Path $JavaDir 'gecko-1.0-jar-with-dependencies.jar'))
    if (Test-Path $JavaDir) {
        Get-ChildItem $JavaDir -Filter '*gecko*.jar' -ErrorAction SilentlyContinue | ForEach-Object { $cands.Add($_.FullName) }
    }
    foreach ($p in $cands) {
        if ($p -and (Test-Path $p) -and ((Get-Item $p).Length -gt 1MB)) {
            return (Resolve-Path $p).Path
        }
    }
    return $null
}

function Find-JdkBin {
    $cands = New-Object System.Collections.Generic.List[string]
    if (Test-Path $JdkDir) {
        $cands.Add((Join-Path $JdkDir 'bin'))
        Get-ChildItem $JdkDir -Directory -ErrorAction SilentlyContinue | ForEach-Object {
            $cands.Add((Join-Path $_.FullName 'bin'))
        }
    }
    if ($env:JAVA_HOME) { $cands.Add((Join-Path $env:JAVA_HOME 'bin')) }
    $jc = Get-Command javac -ErrorAction SilentlyContinue
    if ($jc) { $cands.Add((Split-Path $jc.Source -Parent)) }
    foreach ($fixed in @(
        'C:\Program Files\Keysight\EEsof_License_Tools\jre\bin',
        'C:\Program Files\Java\jdk-21\bin',
        'C:\Program Files\Java\jdk-17\bin',
        'C:\Program Files\Eclipse Adoptium\jdk-21\bin'
    )) { $cands.Add($fixed) }
    foreach ($glob in @(
        'C:\Program Files\Java\jdk*\bin',
        'C:\Program Files\Eclipse Adoptium\jdk*\bin',
        'C:\Program Files\Microsoft\jdk*\bin',
        'C:\Program Files\BellSoft\*\bin'
    )) {
        Get-Item $glob -ErrorAction SilentlyContinue | ForEach-Object { $cands.Add($_.FullName) }
    }

    foreach ($b in $cands) {
        if ($b -and (Test-Path (Join-Path $b 'javac.exe')) -and (Test-Path (Join-Path $b 'java.exe'))) {
            return (Resolve-Path $b).Path
        }
    }
    return $null
}

function Download-FileWithFallback([array]$Sources, [string]$DestPath) {
    foreach ($src in $Sources) {
        Write-Host "    尝试下载（$($src.Name)）：$($src.Url)"
        try {
            $ProgressPreference = 'SilentlyContinue'
            Invoke-WebRequest -Uri $src.Url -OutFile $DestPath -UseBasicParsing -TimeoutSec 180 -Headers @{ 'User-Agent' = 'Mozilla/5.0' }
            if ((Test-Path $DestPath) -and ((Get-Item $DestPath).Length -gt 1MB)) {
                Write-Ok "下载成功：$((Get-Item $DestPath).Length / 1MB -as [int]) MB"
                return $true
            }
        } catch {
            Write-Warn "$($src.Name) 下载失败：$($_.Exception.Message)"
        }
    }
    return $false
}

function Select-BestPyPiMirror {
    $ordered = @()
    foreach ($m in $PyPiMirrors) {
        $sw = [System.Diagnostics.Stopwatch]::StartNew()
        try {
            $req = [System.Net.HttpWebRequest]::Create(($m.Url.TrimEnd('/') + '/numpy/'))
            $req.Method = 'HEAD'
            $req.Timeout = 5000
            $req.UserAgent = 'pip/24.0'
            $resp = $req.GetResponse()
            $code = [int]$resp.StatusCode
            $resp.Close()
            $sw.Stop()
            if ($code -ge 200 -and $code -lt 400) {
                Write-Ok "$($m.Name) 可用（$($sw.ElapsedMilliseconds) ms）"
                $ordered += [pscustomobject]@{ Name = $m.Name; Url = $m.Url; Host = $m.Host; Ms = $sw.ElapsedMilliseconds }
            }
        } catch {
            $sw.Stop()
            Write-Warn "$($m.Name) 探测跳过：$($_.Exception.Message)"
        }
    }
    if ($ordered.Count -gt 0) {
        return ($ordered | Sort-Object Ms)
    }
    return $PyPiMirrors
}

function Install-PipPackages([string]$PyExe, [string[]]$Pkgs, [array]$Mirrors, [bool]$Required = $true) {
    foreach ($m in $Mirrors) {
        Write-Host "    使用 $($m.Name) 安装：$($Pkgs -join ', ')"
        & $PyExe -m pip install --prefer-binary --disable-pip-version-check --timeout 45 `
            -i $m.Url --trusted-host $m.Host @Pkgs
        if ($LASTEXITCODE -eq 0) {
            Write-Ok "通过 $($m.Name) 安装成功。"
            return $true
        }
        Write-Warn "$($m.Name) 安装失败，自动切换下一个国内镜像重试..."
    }
    if ($Required) {
        Write-Err "全部镜像安装失败，请检查网络连接或代理设置。"
    } else {
        Write-Warn "可选包安装未成功（不影响阶段一/二/三核心功能）。"
    }
    return $false
}

function Save-RuntimeEnv([string]$PyExe) {
    $payload = @{
        python = $PyExe
        updated_by = 'setup_env.ps1'
        version = 'V1.11'
    } | ConvertTo-Json -Depth 3
    [System.IO.File]::WriteAllText($RuntimeJson, $payload, [System.Text.UTF8Encoding]::new($false))
    Write-Ok "已保存选定 Python 路径至 runtime_env.json：$PyExe"
}

function Register-ProtocolSilent {
    $vbs = Join-Path $RootDir 'launch_studio.vbs'
    if (-not (Test-Path $vbs)) { return }
    try {
        $base = 'HKCU:\Software\Classes\mosfet-studio'
        New-Item -Path $base -Force | Out-Null
        Set-ItemProperty -Path $base -Name '(default)' -Value 'URL:MOSFET Eval Studio Protocol'
        Set-ItemProperty -Path $base -Name 'URL Protocol' -Value ''
        $cmdKey = Join-Path $base 'shell\open\command'
        New-Item -Path $cmdKey -Force | Out-Null
        Set-ItemProperty -Path $cmdKey -Name '(default)' -Value "wscript.exe `"$vbs`" `"%1`""
        Write-Ok "已注册用户态协议 mosfet-studio://（支持网页内一键唤醒服务，无需管理员权限）。"
    } catch {
        Write-Warn "注册 mosfet-studio:// 协议跳过：$($_.Exception.Message)"
    }
}

# =============================================================================
# Banner
# =============================================================================
Write-Host "============================================================================" -ForegroundColor Cyan
Write-Host "  MOSFET Eval Studio V1.11  一键自动配置运行环境（国内开源镜像加速）" -ForegroundColor Cyan
Write-Host "============================================================================" -ForegroundColor Cyan
Write-Host "  将自动完成以下配置（全程无需管理员权限）："
Write-Host "    [1] 检测本机 Python 3.9-3.14（若无则从华为云 / 淘宝镜像静默安装 3.11.9）"
Write-Host "    [2] 自动测速国内 PyPI 镜像（华为云 / 腾讯云 / 阿里云 / 清华 TUNA）并安装依赖"
Write-Host "    [3] 检测阶段三 Java JDK（若缺失则从清华 TUNA / 华为云镜像解压便携版 OpenJDK 21）"
Write-Host "    [4] 检测阶段三 GeckoCIRCUITS.jar（若缺失则从官方 GitHub Release v2.02 自动提取）"
Write-Host "    [5] 注册网页一键启动协议（mosfet-studio://）并执行最终环境校验"

# =============================================================================
# STEP 1: Discover local Python environments
# =============================================================================
Write-Step "[1/5] 扫描本机 Python 环境（要求 3.9 - 3.14）..."
$foundPys = @(Find-AllPythons)
$readyPy = $null
$basePy  = $null

foreach ($p in $foundPys) {
    $tag = if ($p.Ready) { "已就绪" } elseif ($p.VerOk) { "缺依赖: $($p.Missing -join ', ')" } else { "版本不匹配" }
    Write-Host "    发现 Python $($p.VerStr) [$tag] -> $($p.Path)"
}

if (-not $ForceVenv) {
    $readyPy = $foundPys | Where-Object { $_.Ready } | Select-Object -First 1
}
$basePy = $foundPys | Where-Object { $_.VerOk } | Select-Object -First 1

if ($CheckOnly) {
    Write-Step "[仅检测模式] 探测国内 PyPI 镜像连通性..."
    $best = Select-BestPyPiMirror
    $jdkCheck = Find-JdkBin
    if ($readyPy) { Write-Ok "已有完整 Python 环境：$($readyPy.Path) (Python $($readyPy.VerStr))" }
    elseif ($basePy) { Write-Warn "已有可用 Python $($basePy.VerStr)，尚缺依赖：$($basePy.Missing -join ', ')" }
    else { Write-Warn "未检测到 Python 3.9-3.14，正式执行时将自动从国内镜像下载安装 3.11.9。" }
    if ($jdkCheck) { Write-Ok "已有 Java JDK：$jdkCheck" }
    else { Write-Warn "未检测到 Java JDK，正式执行时将从清华 TUNA / 华为云镜像解压便携版 OpenJDK 21。" }
    $geckoCheck = Find-GeckoJar
    if ($geckoCheck) { Write-Ok "已有 GeckoCIRCUITS JAR：$geckoCheck" }
    else { Write-Warn "未检测到 GeckoCIRCUITS.jar（仓库未内置第三方二进制），正式执行时将从官方 Release v2.02 自动获取。" }
    Write-Host "`n============================================================================" -ForegroundColor Green
    Write-Host "  [完成] 仅检测模式结束。" -ForegroundColor Green
    Write-Host "============================================================================" -ForegroundColor Green
    exit 0
}

$selectedPy = $null

if ($readyPy) {
    Write-Ok "已检测到满足全部必需依赖的 Python $($readyPy.VerStr)，直接复用：$($readyPy.Path)"
    $selectedPy = $readyPy.Path
    Save-RuntimeEnv $selectedPy
} else {
    # Need to install Python if no 3.9-3.14 interpreter exists at all
    if (-not $basePy) {
        Write-Warn "本机未检测到 Python 3.9-3.14，正在从国内开源镜像下载 Python 3.11.9 (64-bit)..."
        $tmpExe = Join-Path $env:TEMP 'python-3.11.9-amd64.exe'
        $dlOk = Download-FileWithFallback -Sources $PythonInstallerUrls -DestPath $tmpExe
        if (-not $dlOk) {
            Write-Err "无法下载 Python 3.11.9 安装包，请手动安装 Python 3.11 后重新双击本脚本。"
            exit 1
        }
        Write-Host "    正在以当前用户身份静默安装 Python 3.11.9（约 30-60 秒，无需管理员权限）..."
        $proc = Start-Process -FilePath $tmpExe -ArgumentList '/quiet', 'InstallAllUsers=0', 'PrependPath=1', 'Include_test=0', 'Include_pip=1' -Wait -PassThru
        Remove-Item -Force $tmpExe -ErrorAction SilentlyContinue
        if ($proc.ExitCode -ne 0) {
            Write-Err "Python 3.11.9 静默安装返回退出码 $($proc.ExitCode)。"
            exit 1
        }
        $freshPy = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python311\python.exe'
        $basePy = Test-PythonInfo $freshPy
        if (-not $basePy) {
            $foundPys = @(Find-AllPythons)
            $basePy = $foundPys | Where-Object { $_.VerOk } | Select-Object -First 1
        }
        if (-not $basePy) {
            Write-Err "Python 安装后未定位到可执行文件，请重新打开窗口后再试。"
            exit 1
        }
        Write-Ok "Python $($basePy.VerStr) 安装完成：$($basePy.Path)"
    }

    # =========================================================================
    # STEP 2: Create project-local .venv & install deps via domestic PyPI mirror
    # =========================================================================
    Write-Step "[2/5] 创建独立虚拟环境 .venv 并从国内 PyPI 镜像安装依赖..."
    if (-not (Test-Path $VenvPy)) {
        Write-Host "    基于 $($basePy.Path) 创建独立环境：$VenvDir"
        & $basePy.Path -m venv $VenvDir
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path $VenvPy)) {
            Write-Warn "创建 .venv 失败，改用当前用户 --user 模式直接安装至 $($basePy.Path)。"
            $selectedPy = $basePy.Path
        } else {
            $selectedPy = $VenvPy
            Write-Ok "已创建独立虚拟环境：$selectedPy"
        }
    } else {
        $selectedPy = $VenvPy
        Write-Ok "复用已有项目虚拟环境：$selectedPy"
    }

    Write-Host "    正在测速国内 PyPI 开源镜像站..."
    $mirrors = @(Select-BestPyPiMirror)

    Write-Host "    正在升级 pip（如网络受限将自动跳过）..."
    & $selectedPy -m pip install --upgrade pip --disable-pip-version-check --timeout 20 -i $mirrors[0].Url --trusted-host $mirrors[0].Host 2>$null | Out-Null

    $okReq = Install-PipPackages -PyExe $selectedPy -Pkgs $RequiredPkgs -Mirrors $mirrors -Required $true
    if (-not $okReq) { exit 2 }

    Write-Host "    正在安装可选光栅刻度 OCR 组件（rapidocr-onnxruntime）..."
    Install-PipPackages -PyExe $selectedPy -Pkgs $OptionalPkgs -Mirrors $mirrors -Required $false | Out-Null

    Save-RuntimeEnv $selectedPy
}

# =============================================================================
# STEP 3: Check or install portable OpenJDK 21 from China mirror (for Stage 3)
# =============================================================================
Write-Step "[3/5] 检测阶段三 GeckoCIRCUITS 所需 Java JDK..."
$jdkBin = Find-JdkBin
if ($jdkBin) {
    Write-Ok "已检测到可用 Java JDK：$jdkBin"
} elseif ($SkipJdk) {
    Write-Warn "已按参数跳过 JDK 下载（阶段一/二完全可用，阶段三实时仿真需 JDK 17+）。"
} else {
    Write-Warn "本机未检测到 Java JDK，正在从国内开源镜像下载便携版 OpenJDK 21（解压至 tools\jdk，不改动系统环境变量）..."
    $jdkDownloaded = $false
    $tmpZip = Join-Path $env:TEMP 'openjdk21_portable.zip'
    foreach ($m in $JdkDirMirrors) {
        try {
            Write-Host "    查询目录（$($m.Name)）：$($m.Url)"
            $html = (Invoke-WebRequest -Uri $m.Url -UseBasicParsing -TimeoutSec 20 -Headers @{ 'User-Agent' = 'Mozilla/5.0' }).Content
            $matches = [regex]::Matches($html, $m.Pattern, [System.Text.RegularExpressions.RegexOptions]::IgnoreCase)
            if ($matches.Count -gt 0) {
                $href = $matches[$matches.Count - 1].Groups[1].Value
                $zipUrl = if ($href -match '^https?://') { $href } else { $m.Url.TrimEnd('/') + '/' + $href.TrimStart('/') }
                Write-Host "    下载便携 JDK：$zipUrl"
                $ProgressPreference = 'SilentlyContinue'
                Invoke-WebRequest -Uri $zipUrl -OutFile $tmpZip -UseBasicParsing -TimeoutSec 300 -Headers @{ 'User-Agent' = 'Mozilla/5.0' }
                if ((Test-Path $tmpZip) -and ((Get-Item $tmpZip).Length -gt 50MB)) {
                    $jdkDownloaded = $true
                    break
                }
            }
        } catch {
            Write-Warn "$($m.Name) 获取失败：$($_.Exception.Message)"
        }
    }

    if ($jdkDownloaded) {
        Write-Host "    正在解压便携版 OpenJDK 21 至 $JdkDir ..."
        New-Item -ItemType Directory -Path $JdkDir -Force | Out-Null
        Expand-Archive -Path $tmpZip -DestinationPath $JdkDir -Force
        Remove-Item -Force $tmpZip -ErrorAction SilentlyContinue
        $jdkBin = Find-JdkBin
        if ($jdkBin) {
            Write-Ok "便携版 OpenJDK 21 配置完成：$jdkBin"
        } else {
            Write-Warn "JDK 解压完成但未定位到 bin\javac.exe，请手动检查 $JdkDir。"
        }
    } else {
        Remove-Item -Force $tmpZip -ErrorAction SilentlyContinue
        Write-Warn "便携版 OpenJDK 21 下载未成功（阶段一规格书解析与阶段二损耗计算不受影响；阶段三实时仿真可稍后安装 JDK 17/21）。"
    }
}

# =============================================================================
# STEP 4: Fetch GeckoCIRCUITS.jar on demand from official GitHub Release v2.02
# =============================================================================
Write-Step "[4/5] 检测阶段三 GeckoCIRCUITS.jar（官方 Release v2.02，未内置于仓库）..."
$geckoJar = Find-GeckoJar
if ($geckoJar) {
    Write-Ok "已检测到 GeckoCIRCUITS JAR：$geckoJar"
} elseif ($SkipGecko) {
    Write-Warn "已按参数跳过 GeckoCIRCUITS.jar 下载（阶段一/二及阶段三离线基准波形完全可用）。"
} else {
    Write-Warn "未检测到 GeckoCIRCUITS.jar，正在从官方 Release v2.02 下载并提取核心 JAR..."
    $tmpGeckoZip = Join-Path $env:TEMP 'GeckoCIRCUITS_v202.zip'
    $dlGecko = Download-FileWithFallback -Sources $GeckoReleaseUrls -DestPath $tmpGeckoZip
    if ($dlGecko) {
        try {
            Add-Type -AssemblyName System.IO.Compression.FileSystem
            $zip = [System.IO.Compression.ZipFile]::OpenRead($tmpGeckoZip)
            try {
                $entry = $zip.Entries | Where-Object { $_.FullName -ieq 'GeckoCIRCUITS/GeckoCIRCUITS.jar' -or $_.Name -ieq 'GeckoCIRCUITS.jar' } | Select-Object -First 1
                if ($entry) {
                    New-Item -ItemType Directory -Path $JavaDir -Force | Out-Null
                    [System.IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $GeckoJarDest, $true)
                    Write-Ok "已提取官方 GeckoCIRCUITS.jar 至 $GeckoJarDest"
                } else {
                    Write-Warn "压缩包中未找到 GeckoCIRCUITS.jar，请手动从 https://github.com/geckocircuits/GeckoCIRCUITS/releases/tag/v2.02 获取。"
                }
            } finally {
                $zip.Dispose()
            }
        } catch {
            Write-Warn "提取 GeckoCIRCUITS.jar 失败：$($_.Exception.Message)"
        } finally {
            Remove-Item -Force $tmpGeckoZip -ErrorAction SilentlyContinue
        }
    } else {
        Write-Warn "GeckoCIRCUITS.zip 下载未成功（阶段一/二及阶段三离线参考波形不受影响；可手动访问 https://github.com/geckocircuits/GeckoCIRCUITS/releases/tag/v2.02 下载并提取 GeckoCIRCUITS.jar 至 engine\java\）。"
    }
}

# =============================================================================
# STEP 5: Register protocol & run final env_check.py verification
# =============================================================================
Write-Step "[5/5] 注册网页一键启动协议并执行最终环境核验..."
Register-ProtocolSilent

$envScript = Join-Path $RootDir 'engine\env_check.py'
if ($selectedPy -and (Test-Path $envScript)) {
    $resJson = & $selectedPy $envScript 2>$null
    try {
        $ev = $resJson | ConvertFrom-Json
        if ($ev.python_ok) {
            Write-Ok "Python 环境最终核验通过：$($ev.selected_python.path) (Python $($ev.selected_python.version))"
        } else {
            Write-Err "Python 环境仍有缺失项：$($ev.summary_zh)"
            exit 3
        }
        if ($ev.java.ok) {
            Write-Ok "Java JDK 最终核验通过：$($ev.java.version) ($($ev.java.bin_dir))"
        } else {
            Write-Warn "Java JDK 未就绪（阶段一/二可正常使用，阶段三实时仿真需 JDK 17+）。"
        }
    } catch {
        Write-Warn "未能解析 env_check.py JSON，但核心安装步骤已执行完毕。"
    }
}
Write-Host "`n============================================================================" -ForegroundColor Green
Write-Host "  [完成] 运行环境已就绪！现在可双击 launch_studio.vbs 或 start_studio.bat 启动。" -ForegroundColor Green
Write-Host "============================================================================" -ForegroundColor Green
exit 0
