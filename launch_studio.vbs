' =============================================================================
' MOSFET Eval Studio V1.11
' Copyright (C) 2026 Aaron Fang (https://github.com/zoiyrxif/)
' Initiated, authored, and developed by Aaron Fang.
' License: GNU General Public License v3.0 (GPL-3.0) - see LICENSE file.
' Integrates:
'   - GeckoCIRCUITS (https://github.com/geckocircuits/GeckoCIRCUITS, GPL-3.0)
' Inspired by & Acknowledgements (no source code copied):
'   - fetlib (https://github.com/fl4p/fetlib)
'   - transistordatabase (https://github.com/upb-lea/transistordatabase, GPL-3.0)
' Provided "AS-IS" without warranty, for engineering evaluation reference only.
' =============================================================================
' MOSFET Eval Studio silent background launcher (supports direct double-click & mosfet-studio:// protocol)
Option Explicit
Dim fso, sh, rootDir, arg0, bgMode, psCmd, i, http

Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
rootDir = fso.GetParentFolderName(WScript.ScriptFullName)
sh.CurrentDirectory = rootDir

bgMode = False
If WScript.Arguments.Count > 0 Then
    arg0 = LCase(WScript.Arguments(0))
    If InStr(arg0, "start-bg") > 0 Or arg0 = "bg" Then bgMode = True
End If

Function CheckServer()
    On Error Resume Next
    Set http = CreateObject("MSXML2.ServerXMLHTTP.6.0")
    http.setTimeouts 400, 400, 400, 400
    http.Open "GET", "http://127.0.0.1:8765/api/runs", False
    http.Send
    CheckServer = (Err.Number = 0 And http.Status = 200)
    On Error GoTo 0
End Function

If Not CheckServer() Then
    psCmd = "powershell -NoProfile -WindowStyle Hidden -Command """ & _
        "$p = $null; " & _
        "if (Test-Path 'runtime_env.json') { try { $s = (Get-Content 'runtime_env.json' -Raw | ConvertFrom-Json).python; if ($s -and (Test-Path $s)) { $p = $s } } catch {} }; " & _
        "if (-not $p) { foreach ($c in @('C:\Users\0day\CODE\runtime\venvs\codex-py311\Scripts\python.exe', (Join-Path (Get-Location) '.venv\Scripts\python.exe'), 'python')) { try { & $c -c 'import sys,fitz,cv2,numpy,scipy,PIL,bs4; assert (3,9)<=sys.version_info[:2]<(3,15)' 2>$null; if ($LASTEXITCODE -eq 0) { $p = $c; break } } catch {} } }; " & _
        "if (-not $p) { $p = 'python' }; " & _
        "Start-Process -FilePath $p -ArgumentList 'server.py','--port','8765','--no-open' -WorkingDirectory (Get-Location) -WindowStyle Hidden"""
    sh.Run psCmd, 0, False

    For i = 1 To 25
        WScript.Sleep 400
        If CheckServer() Then Exit For
    Next
End If

If Not bgMode Then
    sh.Run "http://127.0.0.1:8765/index.html", 1, False
End If
