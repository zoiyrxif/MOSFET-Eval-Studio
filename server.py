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
"""MOSFET Eval Studio 本地轻量 Web 后端（零第三方 Web 框架依赖）。

用法：
  python server.py --port 8765
访问：
  http://127.0.0.1:8765/index.html
"""
from __future__ import annotations

import argparse
import base64
import datetime
import json
import mimetypes
import re
import shutil
import sys
import threading
import traceback
import urllib.parse
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WEB_DIR = ROOT / "web"
ENGINE_DIR = ROOT / "engine"
RUNS_DIR = ROOT / "runs"
CACHE_DIR = ROOT / "cache_pdfs"
PRESETS_DIR = ROOT / "presets"

if str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))

from crawler import fetch_datasheet_pdf  # noqa: E402
from env_check import run_environment_check  # noqa: E402
from stage1_renderer import render_stage1_page  # noqa: E402

RUNS_DIR.mkdir(parents=True, exist_ok=True)
CACHE_DIR.mkdir(parents=True, exist_ok=True)


def _safe_resolve(base: Path, rel: str) -> Path | None:
    try:
        target = (base / rel.lstrip("/")).resolve()
        base_r = base.resolve()
        target.relative_to(base_r)
        return target
    except Exception:
        return None


def _list_runs() -> list[dict]:
    items = []
    for meta in sorted(RUNS_DIR.glob("*/meta.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            d = json.loads(meta.read_text(encoding="utf-8"))
            if d.get("kind") == "stage1":
                sp_file = meta.parent / "specs.json"
                if sp_file.is_file():
                    try:
                        d["specs"] = json.loads(sp_file.read_text(encoding="utf-8"))
                    except Exception:
                        pass
                items.append(d)
        except Exception:
            continue
    return items[:60]


class StudioHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args) -> None:
        sys.stdout.write(f"[Studio] {self.address_string()} - {fmt % args}\n")

    def _send_cors(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self._send_cors()
        self.end_headers()

    def _send_json(self, payload: dict, status: int = 200) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self._send_cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _send_file(self, path: Path) -> None:
        if not path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return
        ctype, _ = mimetypes.guess_type(str(path))
        if path.suffix.lower() == ".svg":
            ctype = "image/svg+xml"
        elif path.suffix.lower() == ".js":
            ctype = "application/javascript; charset=utf-8"
        elif path.suffix.lower() == ".css":
            ctype = "text/css; charset=utf-8"
        elif path.suffix.lower() == ".html":
            ctype = "text/html; charset=utf-8"
        elif not ctype:
            ctype = "application/octet-stream"
        data = path.read_bytes()
        self.send_response(200)
        self._send_cors()
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        path = urllib.parse.unquote(parsed.path)

        if path in ("/", "/index.html"):
            return self._send_file(ROOT / "index.html")
        if path in ("/stage2_loss.html", "/stage3_gecko.html"):
            return self._send_file(ROOT / path.lstrip("/"))
        if path == "/api/runs":
            return self._send_json({"ok": True, "runs": _list_runs()})
        if path == "/api/env-check":
            return self._send_json(run_environment_check(root_dir=ROOT, persist=True))
        if path == "/api/sample-presets":
            sp = PRESETS_DIR / "全拓扑预设评估方案_示例.json"
            if not sp.is_file():
                return self._send_json({"ok": False, "error": "sample presets missing"}, 404)
            return self._send_file(sp)
        if path.startswith("/web/"):
            f = _safe_resolve(WEB_DIR, path[5:])
            return self._send_file(f) if f else self.send_error(403)
        if path.startswith("/runs/"):
            f = _safe_resolve(RUNS_DIR, path[6:])
            return self._send_file(f) if f else self.send_error(403)
        if path.startswith("/presets/"):
            f = _safe_resolve(PRESETS_DIR, path[9:])
            return self._send_file(f) if f else self.send_error(403)
        self.send_error(HTTPStatus.NOT_FOUND, f"Not found: {path}")

    def do_POST(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        path = urllib.parse.unquote(parsed.path)
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self._send_json({"ok": False, "error": "Invalid Content-Length"}, 400)
        if length < 0 or length > 40 * 1024 * 1024:
            return self._send_json({"ok": False, "error": "请求体超过 40 MB 上限。"}, 413)
        body = self.rfile.read(length) if length > 0 else b"{}"
        try:
            payload = json.loads(body.decode("utf-8"))
        except Exception as exc:
            return self._send_json({"ok": False, "error": f"JSON 解析失败：{exc}"}, 400)

        if path == "/api/stage1/run":
            return self._handle_stage1(payload)
        if path == "/api/stage3/run":
            return self._handle_stage3(payload)
        if path == "/api/runs/clear":
            deleted = 0
            if RUNS_DIR.is_dir():
                for child in list(RUNS_DIR.iterdir()):
                    if child.is_symlink():
                        continue
                    if child.is_dir():
                        shutil.rmtree(child, ignore_errors=True)
                        if not child.exists():
                            deleted += 1
                    elif child.name != ".gitkeep":
                        child.unlink(missing_ok=True)
                        if not child.exists():
                            deleted += 1
            return self._send_json({"ok": True, "deleted": deleted})
        if path == "/api/shutdown":
            self._send_json({"ok": True, "message": "shutting down"})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        return self._send_json({"ok": False, "error": f"Unknown API: {path}"}, 404)

    def _handle_stage1(self, payload: dict) -> None:
        try:
            vendor = str(payload.get("vendor", "")).strip()
            part = str(payload.get("part", "")).strip()
            direct_url = str(payload.get("direct_url", "")).strip() or None
            force_web = bool(payload.get("force_web", False))
            enable_s2 = bool(payload.get("enable_stage2", True))
            enable_s3 = bool(payload.get("enable_stage3", True))
            pdf_b64 = payload.get("pdf_base64")
            pdf_filename = str(payload.get("pdf_filename") or "").strip()

            if not pdf_b64 and not direct_url and not part:
                return self._send_json({"ok": False, "error": "请输入规格书 PDF 链接或上传本地 PDF 文件。"}, 400)
            if direct_url:
                up = urllib.parse.urlsplit(direct_url)
                host_low = (up.hostname or "").lower()
                if up.scheme.lower() not in ("http", "https") or host_low in ("", "localhost", "127.0.0.1", "::1"):
                    return self._send_json({"ok": False, "error": "PDF 链接仅支持公网 http:// 或 https:// 地址。"}, 400)

            url_stem = ""
            if direct_url:
                url_path = urllib.parse.unquote(urllib.parse.urlsplit(direct_url).path)
                url_stem = Path(url_path).stem
            init_name = part or (Path(pdf_filename).stem if pdf_filename else "") or url_stem or "MOSFET"

            ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:18]
            slug = re.sub(r"[^\w.\-]+", "_", init_name)[:32] or "MOSFET"
            run_id = f"s1_{ts}_{slug}"
            run_dir = RUNS_DIR / run_id
            run_dir.mkdir(parents=True, exist_ok=True)
            meta_written = False
            try:
                if pdf_b64:
                    try:
                        raw_pdf = base64.b64decode(pdf_b64, validate=True)
                    except Exception:
                        return self._send_json({"ok": False, "error": "上传 PDF 编码无效。"}, 400)
                    if len(raw_pdf) > 30 * 1024 * 1024 or not raw_pdf[:1024].lstrip().startswith(b"%PDF-"):
                        return self._send_json({"ok": False, "error": "上传文件不是有效的 PDF 或超过 30 MB。"}, 400)
                    pdf_path = run_dir / f"{slug}.pdf"
                    pdf_path.write_bytes(raw_pdf)
                    crawl_info = {
                        "ok": True,
                        "source_type": "upload",
                        "source_url": pdf_filename or f"{slug}.pdf",
                        "pdf_path": str(pdf_path),
                        "size_bytes": len(raw_pdf),
                    }
                else:
                    crawl_info = fetch_datasheet_pdf(
                        vendor=vendor,
                        part=part or init_name,
                        save_dir=run_dir,
                        cache_dir=CACHE_DIR,
                        direct_url=direct_url,
                        force_web=force_web,
                    )
                    if not crawl_info.get("ok"):
                        return self._send_json({"ok": False, **crawl_info}, 422)
                    pdf_path = Path(crawl_info["pdf_path"])

                try:
                    from auto_extract import run_auto_pdf
                    from spec_parser import parse_datasheet_specs
                except ImportError as exc:
                    return self._send_json(
                        {
                            "ok": False,
                            "error": f"当前 Python 环境缺少第一阶段所需依赖（{exc}）。请点击首页“一键检测本地 Python 与环境依赖”查看缺失包或自动切换可用环境。",
                        },
                        500,
                    )
                specs = parse_datasheet_specs(
                    pdf_path,
                    vendor=vendor,
                    part=part,
                    source_url=str(crawl_info.get("source_url") or ""),
                )
                eff_vendor = str(specs.get("vendor") or vendor or "Unknown").strip()
                eff_part = str(specs.get("name") or part or init_name).strip()

                # Rename run_dir & pdf file cleanly when part was auto-detected from PDF content (e.g. 91153.pdf -> IRFI730G)
                eff_slug = re.sub(r"[^\w.\-]+", "_", eff_part)[:32] or slug
                if eff_slug != slug:
                    new_run_id = f"s1_{ts}_{eff_slug}"
                    new_run_dir = RUNS_DIR / new_run_id
                    if not new_run_dir.exists():
                        try:
                            pdf_in_run = pdf_path.resolve().parent == run_dir.resolve()
                            run_dir.rename(new_run_dir)
                            run_dir = new_run_dir
                            run_id = new_run_id
                            if pdf_in_run:
                                old_pdf = run_dir / pdf_path.name
                                new_pdf = run_dir / f"{eff_slug}.pdf"
                                if old_pdf.is_file() and old_pdf != new_pdf:
                                    old_pdf.rename(new_pdf)
                                    pdf_path = new_pdf
                                else:
                                    pdf_path = old_pdf
                                crawl_info["pdf_path"] = str(pdf_path)
                        except Exception:
                            pass

                (run_dir / "specs.json").write_text(json.dumps(specs, ensure_ascii=False, indent=2), encoding="utf-8")

                extract_res = run_auto_pdf(pdf_path, run_dir, device_name=eff_part)
                render_stage1_page(
                    run_dir=run_dir,
                    run_id=run_id,
                    vendor=eff_vendor,
                    part=eff_part,
                    crawl_info=crawl_info,
                    specs=specs,
                    extract_res=extract_res,
                    enable_stage2=enable_s2,
                    enable_stage3=enable_s3,
                )

                result_url = f"runs/{run_id}/stage1_result.html"
                meta = {
                    "kind": "stage1",
                    "run_id": run_id,
                    "vendor": eff_vendor,
                    "part": eff_part,
                    "source_type": crawl_info.get("source_type"),
                    "source_url": crawl_info.get("source_url"),
                    "plots_ok": extract_res.get("plots_ok", 0),
                    "series_count": extract_res.get("series_count", 0),
                    "result_url": result_url,
                    "created_at": datetime.datetime.now().isoformat(timespec="seconds"),
                }
                (run_dir / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
                meta_written = True
                return self._send_json({"ok": True, **meta, "specs": specs})
            finally:
                if not meta_written and run_dir.exists():
                    shutil.rmtree(run_dir, ignore_errors=True)
        except Exception as exc:
            traceback.print_exc()
            return self._send_json({"ok": False, "error": str(exc)}, 500)

    def _handle_stage3(self, payload: dict) -> None:
        try:
            topo = re.sub(r"[^a-z0-9_]", "", str(payload.get("topology", "buck")).lower()) or "buck"
            ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            sim_id = f"s3_{ts}_{topo}"
            sim_dir = RUNS_DIR / sim_id
            try:
                from gecko_runner import run_gecko_simulation
            except ImportError as exc:
                return self._send_json(
                    {"ok": False, "error": f"当前 Python 环境缺少阶段三绘图依赖（{exc}）。请点击首页“一键检测本地 Python 与环境依赖”。"},
                    500,
                )
            metrics = run_gecko_simulation(payload, sim_dir)
            resp = {
                "ok": True,
                "sim_id": sim_id,
                "metrics": metrics,
                "svg_url": f"runs/{sim_id}/{metrics['svg']}",
                "csv_url": f"runs/{sim_id}/{metrics['csv']}",
            }
            if metrics.get("line_svg"):
                resp["line_svg_url"] = f"runs/{sim_id}/{metrics['line_svg']}"
            if metrics.get("line_csv"):
                resp["line_csv_url"] = f"runs/{sim_id}/{metrics['line_csv']}"
            return self._send_json(resp)
        except Exception as exc:
            traceback.print_exc()
            return self._send_json({"ok": False, "error": str(exc)}, 500)


def main() -> None:
    parser = argparse.ArgumentParser(description="MOSFET Eval Studio Local Web Server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-open", action="store_true", help="Do not auto-open browser")
    args = parser.parse_args()

    srv = ThreadingHTTPServer((args.host, args.port), StudioHandler)
    url = f"http://{args.host}:{args.port}/index.html"
    print(f"MOSFET Eval Studio running at {url}  (Ctrl+C to stop)")
    if not args.no_open:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down MOSFET Eval Studio...")
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
