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
"""第三阶段后端：调用未修改的 GeckoCIRCUITS 1.0 MNA 引擎运行自定义拓扑仿真并输出波形 SVG。"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from html import escape as h
from pathlib import Path
from typing import Any
import numpy as np

ENGINE_DIR = Path(__file__).resolve().parent
JAVA_DIR = ENGINE_DIR / "java"
CLASSES_DIR = JAVA_DIR / "classes"
JAVA_SRC = JAVA_DIR / "ParameterizedGeckoRunner.java"
GECKO_RELEASE_URL = "https://github.com/geckocircuits/GeckoCIRCUITS/releases/tag/v2.02"


def find_gecko_jar() -> Path:
    """定位外部获取的 GeckoCIRCUITS JAR（官方 v2.02 Release 或 Maven 源码编译产物）。"""
    candidates: list[Path] = []
    if os.environ.get("GECKO_JAR"):
        candidates.append(Path(os.environ["GECKO_JAR"]))
    candidates.extend([
        JAVA_DIR / "GeckoCIRCUITS.jar",
        JAVA_DIR / "gecko-1.0-jar-with-dependencies.jar",
        ENGINE_DIR.parent / "tools" / "gecko" / "GeckoCIRCUITS.jar",
        ENGINE_DIR.parent / "tools" / "gecko" / "GeckoCIRCUITS" / "GeckoCIRCUITS.jar",
    ])
    for pat_dir in (JAVA_DIR, ENGINE_DIR.parent / "tools" / "gecko"):
        if pat_dir.is_dir():
            for p in sorted(pat_dir.rglob("*.jar")):
                if "gecko" in p.name.lower() and p not in candidates:
                    candidates.append(p)
    for p in candidates:
        if p.is_file() and p.stat().st_size > 1_000_000:
            return p.resolve()
    raise RuntimeError(
        "未检测到 GeckoCIRCUITS 核心 JAR（本仓库不包含第三方二进制 JAR）。"
        "请双击根目录 一键配置运行环境.bat 自动从官方 Release 获取，"
        f"或手动从 {GECKO_RELEASE_URL} 下载 GeckoCIRCUITS.zip 并将其中的 GeckoCIRCUITS.jar 放入 engine/java/ 目录"
        "（亦可从源码执行 mvn package assembly:single 生成 gecko-1.0-jar-with-dependencies.jar）。"
    )

WAVE_SPECS = {
    "buck": [
        ("开关节点 (V)", [("vSW_V", "SW 电压 vSW", "#6a3ea1")]),
        ("电感与管电流 (A)", [("iL_A", "电感电流 iL", "#1565a8"), ("iQ1_A", "Q1 电流", "#0b7d5e"), ("iQ2_A", "Q2 电流", "#d15524")]),
        ("输出电压 (V)", [("vOut_V", "输出电压 VOUT", "#1565a8")]),
    ],
    "bq": [
        ("电流 (A)", [("iL_A", "电感电流 iL", "#1565a8"), ("iSys_A", "SYS 电流", "#d15524"), ("iQ1_A", "Q1 电流", "#0b7d5e")]),
        ("电压 (V)", [("vSW_V", "开关节点 vSW", "#6a3ea1"), ("vOut_V", "输出电压 VOUT", "#1565a8")]),
    ],
    "fly": [
        ("电流 (A)", [("im_A", "励磁电流 im", "#1565a8"), ("iQ1_A", "Q1 电流", "#0b7d5e"), ("iSec_A", "次级整流电流", "#d15524")]),
        ("漏极电压 (V)", [("vDrain_V", "Q1 漏极反射平台 vDS", "#6a3ea1")]),
        ("输出电压 (V)", [("vOut_V", "输出电压 VOUT", "#1565a8")]),
    ],
    "forward": [
        ("电流 (A)", [("iLo_A", "输出电感 iLo", "#1565a8"), ("iLm_A", "励磁电流 iLm", "#d15524")]),
        ("电压 (V)", [("vPriSw_V", "原边钳位电压 vPri", "#6a3ea1"), ("vSecSw_V", "次级节点 vSec", "#0b7d5e")]),
    ],
    "pfc": [
        ("交错电流 (A)", [("iPhaseA_A", "A 相 iL1", "#1565a8"), ("iPhaseB_A", "B 相 iL2 (180°)", "#d15524"), ("iSum_A", "合成电流 iL1+iL2", "#0b7d5e")]),
        ("开关节点 (V)", [("vSwA_V", "A 相 Q1 漏极 vDS", "#6a3ea1"), ("vRect_V", "线峰整流输入", "#a86b15")]),
    ],
    "pfc_line": [
        ("60 Hz 输入电流 (A)", [("iIn_A", "工频输入电流 iIN", "#1565a8")]),
        ("120 Hz 母线纹波 (V)", [("vBusRipple_V", "120 Hz 中心纹波", "#0b7d5e"), ("vBusHi_V", "含 400 kHz ESR 上包络", "#d15524"), ("vBusLo_V", "含 400 kHz ESR 下包络", "#6a3ea1")]),
    ],
    "llc": [
        ("原边电流 (A)", [("ir_A", "谐振腔电流 ir", "#1565a8"), ("im_A", "励磁电流 im", "#d15524")]),
        ("次级整流 (A)", [("iOutRect_A", "次级整流电流", "#0b7d5e")]),
        ("半桥激励 (V)", [("vHB_V", "半桥中点 vHB", "#6a3ea1"), ("vPri_V", "原边钳位 vPri", "#a86b15")]),
    ],
    "load": [
        ("电压 (V)", [("vOut_V", "输出电压 VOUT", "#1565a8"), ("vDS_V", "Q1 管压降 vDS", "#6a3ea1")]),
        ("电流与瞬时功率", [("iQ1_A", "Q1 电流 (A)", "#0b7d5e"), ("pQ1_W", "Q1 瞬时功率 (W)", "#d15524")]),
    ],
}


def find_jdk_bin() -> Path:
    root_dir = ENGINE_DIR.parent
    candidates = []
    # 0. Studio-local portable JDK installed by 一键配置运行环境.bat
    tools_jdk = root_dir / "tools" / "jdk"
    if tools_jdk.is_dir():
        candidates.append(tools_jdk / "bin")
        for sub in sorted(tools_jdk.iterdir()):
            if sub.is_dir():
                candidates.append(sub / "bin")
    if os.environ.get("JAVA_HOME"):
        candidates.append(Path(os.environ["JAVA_HOME"]) / "bin")
    jc = shutil.which("javac")
    if jc:
        candidates.append(Path(jc).parent)
    candidates.extend([
        Path(r"C:\Program Files\Keysight\EEsof_License_Tools\jre\bin"),
        Path(r"C:\Program Files\Java\jdk-21\bin"),
        Path(r"C:\Program Files\Java\jdk-17\bin"),
        Path(r"C:\Program Files\Eclipse Adoptium\jdk-21\bin"),
    ])
    for b in candidates:
        if (b / "javac.exe").is_file() and (b / "java.exe").is_file():
            return b
        if (b / "javac").is_file() and (b / "java").is_file():
            return b
    raise RuntimeError("未检测到 JDK（javac/java）。请安装 JDK 17+ 或设置 JAVA_HOME 环境变量。")


def ensure_compiled(jdk_bin: Path, jar_path: Path) -> None:
    CLASSES_DIR.mkdir(parents=True, exist_ok=True)
    cls_file = CLASSES_DIR / "ch" / "technokrat" / "gecko" / "geckocircuits" / "circuit" / "circuitcomponents" / "ParameterizedGeckoRunner.class"
    if cls_file.is_file() and cls_file.stat().st_mtime >= JAVA_SRC.stat().st_mtime:
        return
    javac = str(jdk_bin / ("javac.exe" if os.name == "nt" else "javac"))
    subprocess.run(
        [javac, "-encoding", "UTF-8", "-cp", str(jar_path), "-d", str(CLASSES_DIR), str(JAVA_SRC)],
        check=True,
        capture_output=True,
        text=True,
    )


def render_wave_svg(csv_path: Path, panels: list[tuple[str, list[tuple[str, str, str]]]], time_unit: str = "us") -> str:
    arr = np.genfromtxt(csv_path, delimiter=",", names=True)
    scale = 1e3 if time_unit == "ms" else 1e6
    unit_lbl = "ms" if time_unit == "ms" else "µs"
    t_arr = arr["t_s"] * scale
    t_max = float(t_arr[-1]) if len(t_arr) else 1.0
    stride = max(1, len(t_arr) // 320)

    w_svg, h_panel = 680, 148
    total_h = len(panels) * h_panel + 12
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w_svg} {total_h}" '
        f'style="width:100%;max-width:760px;display:block;font:12px system-ui,\'Microsoft YaHei\',sans-serif;background:transparent">'
    ]
    for p_idx, (unit, series_list) in enumerate(panels):
        y_top = p_idx * h_panel + 28
        plot_h, x_left, plot_w = 86, 60, 598
        vals = [arr[col] for col, _, _ in series_list if col in arr.dtype.names]
        lo = min(float(v.min()) for v in vals)
        hi = max(float(v.max()) for v in vals)
        if abs(hi - lo) < 1e-9:
            lo -= 1.0
            hi += 1.0
        pad = 0.06 * (hi - lo)
        lo -= pad
        hi += pad

        def yy(v: float) -> float:
            return y_top + plot_h - (v - lo) * plot_h / (hi - lo)

        parts.append(f'<rect x="{x_left}" y="{y_top}" width="{plot_w}" height="{plot_h}" fill="#fbfdfc" stroke="#c8d9d4"/>')
        for frac in (0.0, 0.5, 1.0):
            gv = lo + frac * (hi - lo)
            gy = yy(gv)
            parts.append(f'<line x1="{x_left}" y1="{gy:.1f}" x2="{x_left+plot_w}" y2="{gy:.1f}" stroke="#dfeae6" stroke-dasharray="3,3"/>')
            parts.append(f'<text x="{x_left-6}" y="{gy+4:.1f}" text-anchor="end" fill="#466064">{gv:.3g}</text>')

        parts.append(f'<text x="6" y="{y_top-10}" font-weight="700" fill="#17464b">{h(unit)}</text>')
        for s_idx, (col, label, color) in enumerate(series_list):
            if col not in arr.dtype.names:
                continue
            xs = t_arr[::stride]
            ys = arr[col][::stride]
            pts = " ".join(f"{x_left + plot_w * (float(x) / t_max):.1f},{yy(float(y)):.1f}" for x, y in zip(xs, ys))
            parts.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2"/>')
            parts.append(f'<text x="{x_left + s_idx * 185}" y="{y_top-10}" fill="{color}" font-weight="600">━ {h(label)}</text>')

        parts.append(f'<text x="{x_left}" y="{y_top+plot_h+15}" fill="#506a6e">0 {unit_lbl}</text>')
        parts.append(f'<text x="{x_left+plot_w}" y="{y_top+plot_h+15}" text-anchor="end" fill="#506a6e">{t_max:.3g} {unit_lbl}</text>')

    parts.append("</svg>")
    return "".join(parts)


def run_gecko_simulation(params: dict[str, Any], out_dir: Path) -> dict[str, Any]:
    jdk_bin = find_jdk_bin()
    jar_path = find_gecko_jar()
    ensure_compiled(jdk_bin, jar_path)
    out_dir.mkdir(parents=True, exist_ok=True)

    topo = str(params.get("topology", "buck")).lower()
    defaults = {
        "buck":    dict(vin=12, vout=1.8, iload=30, fs_kHz=600, L_uH=0.3, C_uF=700, rOn_mOhm=5.0, dead_ns=15, extra1=2.1, extra2=0.5),
        "bq":      dict(vin=10, vout=8.4, iload=1, fs_kHz=800, L_uH=2.2, C_uF=70, rOn_mOhm=4.6, dead_ns=10, extra1=0, extra2=20.3),
        "fly":     dict(vin=24, vout=5, iload=4, fs_kHz=250, L_uH=21, C_uF=560, rOn_mOhm=10.5, dead_ns=0, extra1=2.0, extra2=13.5),
        "forward": dict(vin=48, vout=12, iload=10, fs_kHz=200, L_uH=8.3, C_uF=564, rOn_mOhm=7.4, dead_ns=0, extra1=1.0, extra2=153),
        "pfc":     dict(vin=85, vout=390, iload=300/390, fs_kHz=200, L_uH=140, C_uF=200, rOn_mOhm=470, dead_ns=0, extra1=60, extra2=1.10),
        "llc":     dict(vin=390, vout=12, iload=25, fs_kHz=110, L_uH=59.5, C_uF=1330, rOn_mOhm=89, dead_ns=310.4, extra1=24, extra2=280),
        "load":    dict(vin=36, vout=36, iload=4, fs_kHz=0, L_uH=0, C_uF=200, rOn_mOhm=38, dead_ns=0, extra1=10, extra2=44.8),
    }.get(topo, {})

    def g(k: str) -> str:
        val = params.get(k)
        if val is None or val == "":
            val = defaults.get(k, 0)
        return str(float(val))

    java_exe = str(jdk_bin / ("java.exe" if os.name == "nt" else "java"))
    cp = f"{CLASSES_DIR}{os.pathsep}{jar_path}"
    cmd = [
        java_exe, "-Xmx512m", "-Djava.awt.headless=true", "-cp", cp,
        "ch.technokrat.gecko.geckocircuits.circuit.circuitcomponents.ParameterizedGeckoRunner",
        topo, g("vin"), g("vout"), g("iload"), g("fs_kHz"), g("L_uH"), g("C_uF"),
        g("rOn_mOhm"), g("dead_ns"), g("extra1"), g("extra2"), str(out_dir),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if proc.returncode != 0:
        raise RuntimeError(f"GeckoCIRCUITS 运行失败：{proc.stderr or proc.stdout}")

    res = json.loads((out_dir / "result.json").read_text(encoding="utf-8"))
    wave_csv = out_dir / "wave.csv"
    t_unit = "ms" if topo == "load" else "us"
    (out_dir / "wave.svg").write_text(render_wave_svg(wave_csv, WAVE_SPECS[topo], time_unit=t_unit), encoding="utf-8")
    res["svg"] = "wave.svg"

    if topo == "pfc" and (out_dir / "wave_line.csv").is_file():
        (out_dir / "wave_line.svg").write_text(
            render_wave_svg(out_dir / "wave_line.csv", WAVE_SPECS["pfc_line"], time_unit="ms"),
            encoding="utf-8",
        )
        res["line_svg"] = "wave_line.svg"
    return res
