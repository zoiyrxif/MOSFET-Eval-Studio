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
"""本地 Python 与依赖环境自动发现、版本校验与择优选择模块。

检测规则：
- Python 版本要求：3.9 <= version < 3.15
- 必需 Python 依赖：pymupdf (fitz), opencv-python (cv2), numpy, scipy, Pillow (PIL), beautifulsoup4 (bs4)
- 可选增强依赖：rapidocr-onnxruntime (用于纯扫描光栅图的坐标刻度 OCR)
- 第三阶段依赖：Java JDK (javac + java, 用于实时编译/运行 GeckoCIRCUITS 1.0 MNA)

如检测到多个本地 Python 环境，自动选定任意一个完全满足版本与必需依赖要求的环境（若当前运行环境已满足则优先沿用），
并将结果写入 runtime_env.json 供启动脚本复用。
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

MIN_PY = (3, 9)
MAX_PY_EXCL = (3, 15)

# (import_name, pip_name, required, purpose_zh)
DEPS: list[tuple[str, str, bool, str]] = [
    ("fitz", "pymupdf", True, "PDF 规格书文本/表格/矢量解析"),
    ("cv2", "opencv-python", True, "曲线图框检测与轨迹提取"),
    ("numpy", "numpy", True, "坐标标定与数值数组运算"),
    ("scipy", "scipy", True, "曲线平滑与单调插值"),
    ("PIL", "Pillow", True, "曲线核对叠加图渲染"),
    ("bs4", "beautifulsoup4", True, "网页抓取与 HTML 链接解析"),
    ("rapidocr_onnxruntime", "rapidocr-onnxruntime", False, "光栅刻度 OCR（可选增强）"),
]

PROBE_CODE = r"""
import importlib, importlib.metadata, json, sys
deps = %DEPS%
vi = list(sys.version_info[:3])
pkgs = {}
for imp, pip_name, req, _ in deps:
    try:
        mod = importlib.import_module(imp)
        ver = getattr(mod, "__version__", None)
        if not ver:
            try:
                ver = importlib.metadata.version(pip_name)
            except Exception:
                ver = "installed"
        pkgs[pip_name] = {"ok": True, "version": str(ver), "required": req}
    except Exception as exc:
        pkgs[pip_name] = {"ok": False, "version": None, "required": req, "error": type(exc).__name__}
print(json.dumps({"version_tuple": vi, "version": ".".join(map(str, vi)), "executable": sys.executable, "packages": pkgs}))
""".replace("%DEPS%", repr(DEPS))


def _norm_key(p: Path) -> str:
    try:
        return str(p.resolve()).lower()
    except Exception:
        return str(p).lower()


def discover_python_candidates(root_dir: Path | None = None) -> list[Path]:
    """扫描本机常见可用的 Python 解释器路径并去重。"""
    raw: list[Path] = []

    # 1. Current running interpreter first
    if sys.executable:
        raw.append(Path(sys.executable))

    # 2. Previously saved selected interpreter
    if root_dir:
        cfg = root_dir / "runtime_env.json"
        if cfg.is_file():
            try:
                saved = json.loads(cfg.read_text(encoding="utf-8")).get("python")
                if saved:
                    raw.append(Path(saved))
            except Exception:
                pass

    # 3. Windows py launcher (`py -0p`)
    if os.name == "nt" and shutil.which("py"):
        try:
            r = subprocess.run(["py", "-0p"], capture_output=True, text=True, timeout=5)
            for line in (r.stdout + "\n" + r.stderr).splitlines():
                line = line.strip()
                if not line or "python" not in line.lower():
                    continue
                idx = line.lower().find(":\\")
                if idx > 0:
                    cand = line[idx - 1 :].strip().strip('"').rstrip("*").strip()
                    if cand.lower().endswith(".exe"):
                        raw.append(Path(cand))
        except Exception:
            pass

    # 4. PATH lookup (`where python` / `which -a python3`)
    for cmd in (["where", "python"], ["where", "python3"]) if os.name == "nt" else (["which", "-a", "python3"], ["which", "-a", "python"]):
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
            if r.returncode == 0:
                for line in r.stdout.splitlines():
                    p = Path(line.strip())
                    # Skip Windows Store stub
                    if "windowsapps" in str(p).lower():
                        continue
                    raw.append(p)
        except Exception:
            pass

    # 5. Common Windows/Linux venv & conda directories
    home = Path.home()
    globs: list[Path] = []
    for pattern_base, pattern in [
        (home / "CODE" / "runtime" / "venvs", "*/Scripts/python.exe"),
        (home / "CODE" / "runtime", "python*/python.exe"),
        (home / "CODE" / "miniconda3", "python.exe"),
        (home / "CODE" / "miniconda3" / "envs", "*/python.exe"),
        (home / "miniconda3", "python.exe"),
        (home / "miniconda3" / "envs", "*/python.exe"),
        (home / "anaconda3", "python.exe"),
        (home / "AppData" / "Local" / "Programs" / "Python", "Python*/python.exe"),
        (Path("C:/"), "Python*/python.exe"),
    ]:
        if pattern_base.is_dir():
            try:
                globs.extend(pattern_base.glob(pattern))
            except Exception:
                pass
    if root_dir:
        for local_venv in (root_dir / ".venv" / "Scripts" / "python.exe", root_dir / "venv" / "Scripts" / "python.exe", root_dir / ".venv" / "bin" / "python"):
            globs.append(local_venv)
    raw.extend(globs)

    # Deduplicate existing executables
    seen: set[str] = set()
    out: list[Path] = []
    for p in raw:
        if not p or not p.is_file():
            continue
        if "windowsapps" in str(p).lower():
            continue
        k = _norm_key(p)
        if k not in seen:
            seen.add(k)
            out.append(p.resolve())
    return out


def probe_python(exe: Path) -> dict[str, Any]:
    """检测单个 Python 解释器的版本号和所需依赖状态。"""
    is_current = _norm_key(exe) == _norm_key(Path(sys.executable))
    try:
        r = subprocess.run(
            [str(exe), "-c", PROBE_CODE],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if r.returncode != 0 or not r.stdout.strip():
            return {
                "path": str(exe),
                "is_current": is_current,
                "usable": False,
                "version": None,
                "version_ok": False,
                "status": "probe_failed",
                "status_zh": "无法执行检测",
                "error": (r.stderr or r.stdout or f"exit {r.returncode}").strip()[:200],
                "packages": {},
                "missing_required": [p for _, p, req, _ in DEPS if req],
                "missing_optional": [p for _, p, req, _ in DEPS if not req],
            }
        # Parse last JSON line in case interpreter prints startup banner
        last_line = [ln for ln in r.stdout.splitlines() if ln.strip().startswith("{")][-1]
        info = json.loads(last_line)
        vt = tuple(info["version_tuple"][:2])
        ver_ok = MIN_PY <= vt < MAX_PY_EXCL
        pkgs = info["packages"]
        miss_req = [p for _, p, req, _ in DEPS if req and not pkgs.get(p, {}).get("ok")]
        miss_opt = [p for _, p, req, _ in DEPS if not req and not pkgs.get(p, {}).get("ok")]
        usable = ver_ok and len(miss_req) == 0

        if usable:
            status = "ready"
            status_zh = "满足全部要求" + ("（缺可选 OCR）" if miss_opt else "")
        elif not ver_ok and miss_req:
            status = "version_and_deps_issue"
            status_zh = f"版本不匹配（需 3.9–3.14）且缺 {len(miss_req)} 项依赖"
        elif not ver_ok:
            status = "version_mismatch"
            status_zh = "Python 版本不匹配（要求 3.9–3.14）"
        else:
            status = "missing_deps"
            status_zh = f"缺少 {len(miss_req)} 项必需依赖"

        return {
            "path": str(exe),
            "is_current": is_current,
            "usable": usable,
            "version": info["version"],
            "version_ok": ver_ok,
            "status": status,
            "status_zh": status_zh,
            "packages": pkgs,
            "missing_required": miss_req,
            "missing_optional": miss_opt,
        }
    except Exception as exc:
        return {
            "path": str(exe),
            "is_current": is_current,
            "usable": False,
            "version": None,
            "version_ok": False,
            "status": "probe_failed",
            "status_zh": "检测超时或异常",
            "error": str(exc)[:200],
            "packages": {},
            "missing_required": [p for _, p, req, _ in DEPS if req],
            "missing_optional": [p for _, p, req, _ in DEPS if not req],
        }


def _find_jdk_bin_stdlib() -> Path:
    root_dir = Path(__file__).resolve().parent.parent
    candidates: list[Path] = []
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


def check_gecko_jar(root_dir: Path | None = None) -> dict[str, Any]:
    """检测外部获取的 GeckoCIRCUITS JAR（官方 v2.02 Release 或源码编译产物）。"""
    base = root_dir or Path(__file__).resolve().parent.parent
    cands: list[Path] = []
    if os.environ.get("GECKO_JAR"):
        cands.append(Path(os.environ["GECKO_JAR"]))
    cands.extend([
        base / "engine" / "java" / "GeckoCIRCUITS.jar",
        base / "engine" / "java" / "gecko-1.0-jar-with-dependencies.jar",
        base / "tools" / "gecko" / "GeckoCIRCUITS.jar",
    ])
    for d in (base / "engine" / "java", base / "tools" / "gecko"):
        if d.is_dir():
            for p in sorted(d.rglob("*.jar")):
                if "gecko" in p.name.lower() and p not in cands:
                    cands.append(p)
    for p in cands:
        if p.is_file() and p.stat().st_size > 1_000_000:
            return {
                "ok": True,
                "path": str(p.resolve()),
                "size_mb": round(p.stat().st_size / (1024 * 1024), 2),
                "status_zh": f"已就绪（{p.name}）",
            }
    return {
        "ok": False,
        "path": None,
        "size_mb": 0,
        "release_url": "https://github.com/geckocircuits/GeckoCIRCUITS/releases/tag/v2.02",
        "status_zh": "未检测到 GeckoCIRCUITS.jar（可双击 一键配置运行环境.bat 自动从官方 Release v2.02 获取，不影响阶段一/二）",
    }


def check_java_env(root_dir: Path | None = None) -> dict[str, Any]:
    """检测第三阶段 GeckoCIRCUITS 所需的 Java JDK（javac + java）及外部 JAR。"""
    gecko_info = check_gecko_jar(root_dir)
    try:
        jdk_bin = _find_jdk_bin_stdlib()
        javac_p = jdk_bin / ("javac.exe" if os.name == "nt" else "javac")
        java_p = jdk_bin / ("java.exe" if os.name == "nt" else "java")
        r = subprocess.run([str(java_p), "-version"], capture_output=True, text=True, timeout=6)
        ver_line = (r.stderr or r.stdout or "").splitlines()[0] if (r.stderr or r.stdout) else "unknown"
        st_zh = (
            "JDK 与 GeckoCIRCUITS.jar 均就绪（支持阶段三实时仿真）"
            if gecko_info["ok"]
            else "JDK 就绪，但缺少 GeckoCIRCUITS.jar（请运行 一键配置运行环境.bat 从官方 Release 获取）"
        )
        return {
            "ok": True,
            "javac": str(javac_p),
            "java": str(java_p),
            "bin_dir": str(jdk_bin),
            "version": ver_line.strip(),
            "gecko_jar": gecko_info,
            "status_zh": st_zh,
        }
    except Exception as exc:
        return {
            "ok": False,
            "javac": None,
            "java": None,
            "bin_dir": None,
            "version": None,
            "gecko_jar": gecko_info,
            "status_zh": "未检测到 Java JDK（javac / java）",
            "error": str(exc),
        }


def run_environment_check(root_dir: Path | None = None, persist: bool = True) -> dict[str, Any]:
    """扫描所有本地 Python 环境与 Java JDK，自动选定任意满足条件的环境。"""
    candidates = discover_python_candidates(root_dir)
    results = [probe_python(p) for p in candidates]

    # Prefer: usable + current -> usable (with fewer missing optional) -> highest-matching version_ok
    usable_list = [r for r in results if r["usable"]]
    selected: dict[str, Any] | None = None
    if usable_list:
        usable_list.sort(key=lambda r: (0 if r["is_current"] else 1, len(r["missing_optional"])))
        selected = usable_list[0]
        for r in results:
            r["selected"] = (r["path"] == selected["path"])
    else:
        for r in results:
            r["selected"] = False

    # Suggest best install target if none is ready
    install_cmd = None
    if not selected:
        ver_ok_list = [r for r in results if r["version_ok"]]
        target = min(ver_ok_list, key=lambda r: len(r["missing_required"])) if ver_ok_list else (results[0] if results else None)
        if target:
            miss = target["missing_required"]
            install_cmd = f'"{target["path"]}" -m pip install ' + (" ".join(miss) if miss else "-r requirements.txt")

    if persist and root_dir and selected:
        try:
            (root_dir / "runtime_env.json").write_text(
                json.dumps({"python": selected["path"], "version": selected["version"]}, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception:
            pass

    java_info = check_java_env(root_dir)
    req_specs = [
        {"import": imp, "package": pip_n, "required": req, "purpose": desc}
        for imp, pip_n, req, desc in DEPS
    ]

    if selected:
        summary_zh = (
            f"检测到 {len(results)} 个本地 Python 环境，其中 {len(usable_list)} 个满足全部必需条件，"
            f"已自动选定 Python {selected['version']}（{selected['path']}）。"
        )
        if not selected["is_current"]:
            summary_zh += " 提示：当前后端进程未运行在该环境上，下次通过 start_studio.bat 启动将自动切换至已选定环境。"
    else:
        summary_zh = (
            f"共扫描 {len(results)} 个本地 Python 环境，均存在版本不匹配或必需依赖缺失，请按下方提示安装缺失依赖。"
        )

    return {
        "ok": True,
        "all_ok": bool(selected) and java_info["ok"],
        "python_ok": bool(selected),
        "requirement": f"Python {MIN_PY[0]}.{MIN_PY[1]} – {MAX_PY_EXCL[0]}.{MAX_PY_EXCL[1] - 1}",
        "dependencies": req_specs,
        "selected_python": selected,
        "usable_count": len(usable_list),
        "total_count": len(results),
        "environments": results,
        "java": java_info,
        "install_cmd": install_cmd,
        "summary_zh": summary_zh,
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="MOSFET Eval Studio Environment Checker")
    ap.add_argument("--pick-path", action="store_true", help="Print only the auto-selected qualifying Python path")
    args = ap.parse_args()
    root = Path(__file__).resolve().parent.parent
    report = run_environment_check(root_dir=root, persist=True)
    if args.pick_path:
        if report["selected_python"]:
            print(report["selected_python"]["path"])
            sys.exit(0)
        sys.exit(1)
    print(json.dumps(report, ensure_ascii=False, indent=2))
