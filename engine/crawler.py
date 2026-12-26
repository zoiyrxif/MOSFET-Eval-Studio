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
"""自动爬取功率 MOSFET 规格书 PDF 模块（嵌入第一阶段工作流）。

查找优先级：
1. 若用户提供 PDF 直链，直接下载并校验 %PDF- 文件头；
2. 若未强制联网，优先命中本地 cache_pdfs/（支持离线演示与重复快速评估）；
3. 按厂商直链规则尝试官网 PDF（TI / Diodes / WeEn / SemiPower / GME / Alkaid / onsemi / Vishay 等）；
4. 通过公开网页搜索提取 PDF 链接并校验 %PDF- 文件头（遇到防爬/验证码直接停止并提示本地上传）。
"""
from __future__ import annotations

import re
import shutil
import ssl
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)


def _ssl_ctx() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    return ctx


def _http_get(url: str, timeout: int = 18, max_bytes: int = 25 * 1024 * 1024) -> tuple[bytes, str, str]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": UA,
            "Accept": "application/pdf,text/html,application/xhtml+xml,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout, context=_ssl_ctx()) as resp:
        ctype = resp.headers.get("Content-Type", "")
        final_url = resp.geturl()
        chunks = []
        total = 0
        while True:
            buf = resp.read(65536)
            if not buf:
                break
            chunks.append(buf)
            total += len(buf)
            if total > max_bytes:
                break
        return b"".join(chunks), ctype, final_url


def _is_pdf(data: bytes) -> bool:
    return len(data) > 1024 and data[:1024].lstrip().startswith(b"%PDF-")


def _vendor_direct_urls(vendor: str, part: str) -> list[str]:
    v = (vendor or "").strip().lower()
    p = part.strip()
    pl = p.lower()
    pu = p.upper()
    p_base = re.sub(r"-(7|13|T1|E3|GE3|TR|TL)$", "", pu)
    urls: list[str] = []

    if any(k in v for k in ("ti", "texas", "德州")) or pu.startswith("CSD"):
        urls.append(f"https://www.ti.com/lit/ds/symlink/{pl}.pdf")
        if p_base != pu:
            urls.append(f"https://www.ti.com/lit/ds/symlink/{p_base.lower()}.pdf")
    if any(k in v for k in ("diodes", "美台")) or pu.startswith(("DMG", "DMP", "DMN", "DMT")):
        urls.append(f"https://www.diodes.com/assets/Datasheets/{p_base}.pdf")
        urls.append(f"https://www.diodes.com/assets/Datasheets/{pu}.pdf")
    if any(k in v for k in ("ween", "瑞能")) or pu.startswith("WMS"):
        urls.append(f"https://www.ween-semi.com/datasheet/{pu}.pdf")
    if any(k in v for k in ("semipower", "芯派")) or pu.startswith("SW"):
        urls.append(f"https://www.semipower.com.cn/uploadfile/cp/mosfet/{pu}.pdf")
    if any(k in v for k in ("gme", "功成")) or pu.startswith("BL"):
        urls.append(f"https://www.gmesemi.com/pdf/products_pdf/{pu}.pdf")
    if any(k in v for k in ("alkaid", "瑶芯")) or pu.startswith("AK"):
        urls.append(f"https://www.alkaidsemi.com/upfiles/{pu}/{urllib.parse.quote(pu)}%20rev1.1.pdf")
        urls.append(f"https://www.alkaidsemi.com/upfiles/{pu}/{urllib.parse.quote(pu)}.pdf")
    if any(k in v for k in ("onsemi", "安森美", "fairchild")) or pu.startswith(("FDM", "FDP", "NTM", "NVM", "NTD")):
        urls.append(f"https://www.onsemi.com/pdf/datasheet/{pl}-d.pdf")
        urls.append(f"https://www.onsemi.com/download/data-sheet/pdf/{pl}-d.pdf")
    if any(k in v for k in ("nexperia", "安世")) or pu.startswith(("PSMN", "BUK", "PMV")):
        urls.append(f"https://assets.nexperia.com/documents/data-sheet/{pu}.pdf")
    if any(k in v for k in ("aos", "万代")) or pu.startswith(("AON", "AOT", "AOD", "AO")):
        urls.append(f"https://www.aosmd.com/res/datasheets/{pu}.pdf")
    if any(k in v for k in ("vishay", "威世")) or pu.startswith(("SI", "SUM", "SUD", "SQ")):
        urls.append(f"https://www.vishay.com/docs/search/{pl}.pdf")
    if any(k in v for k in ("infineon", "英飞凌", "ir")) or pu.startswith(("IPP", "IPD", "IPB", "IRF", "BSC", "BSZ", "IPT")):
        urls.append(f"https://www.infineon.com/dgdl/Infineon-{pu}-DataSheet-v02_00-EN.pdf")
    # Generic safe fallbacks if vendor left blank
    if not urls:
        urls.append(f"https://www.ti.com/lit/ds/symlink/{pl}.pdf")
        urls.append(f"https://www.diodes.com/assets/Datasheets/{p_base}.pdf")
        urls.append(f"https://assets.nexperia.com/documents/data-sheet/{pu}.pdf")
    return list(dict.fromkeys(urls))


def _infineon_part_page_urls(vendor: str, part: str) -> list[str]:
    """Resolve official Infineon datasheet PDF from https://www.infineon.com/part/<PART>."""
    v = (vendor or "").lower()
    pu = part.strip().upper()
    if not (any(k in v for k in ("infineon", "英飞凌", "ir")) or pu.startswith(("IPP", "IPD", "IPB", "IPW", "IPT", "IPA", "BSC", "BSZ", "BSO", "IRF", "IMW", "IMZ", "IAU"))):
        return []
    found: list[str] = []
    try:
        raw, _, _ = _http_get(f"https://www.infineon.com/part/{urllib.parse.quote(pu)}", timeout=15, max_bytes=3 * 1024 * 1024)
        html_txt = raw.decode("utf-8", errors="ignore").replace("\\/", "/").replace("\\u002F", "/").replace("\\u002D", "-")
        # Prioritize explicit DataSheet anchor hrefs
        for m in re.finditer(r'aria-label=["\']DataSheet["\'][^>]*href=["\'](https?://[^"\']+\.pdf[^"\']*)["\']', html_txt, re.I):
            u = m.group(1)
            if u not in found:
                found.append(u)
        for m in re.finditer(r'href=["\'](https?://www\.infineon\.com/assets/row/public/documents/[^"\']+\.pdf[^"\']*)["\']', html_txt, re.I):
            u = m.group(1)
            if u not in found:
                found.append(u)
        found.sort(key=lambda u: (0 if "-ds-" in u.lower() else 1, len(u)))
    except Exception:
        pass
    return found[:4]


def _omnivision_api_urls(vendor: str, part: str) -> list[str]:
    v = (vendor or "").lower()
    if not any(k in v for k in ("omni", "豪威", "韦尔", "will")):
        return []
    import json
    found: list[str] = []
    for cid in ("PowerMOSFET", "smallMOSFET", "CAR_MOSFET", "wwbzkzic"):
        api = (
            f"https://www.omnivision-group.com/server/data/open/product/list"
            f"?categoryId={cid}&keywords={urllib.parse.quote(part.strip())}&start=0&limit=10"
        )
        try:
            req = urllib.request.Request(
                api,
                headers={"User-Agent": UA, "x-tenant-id": "release:ov202410", "Referer": "https://www.omnivision-group.com/"},
            )
            with urllib.request.urlopen(req, timeout=12, context=_ssl_ctx()) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="ignore")).get("data") or []
            for item in data:
                for f in item.get("files") or []:
                    u = (f.get("url") or "").strip()
                    if u.lower().endswith(".pdf") and u not in found:
                        found.append(u)
        except Exception:
            continue
    return found


def _discover_pdf_urls_via_search(vendor: str, part: str) -> list[str]:
    """Search public web search endpoints for direct datasheet PDF URLs (no CAPTCHA bypass)."""
    query = f"{vendor} {part} datasheet pdf".strip()
    found: list[str] = []
    search_endpoints = [
        "https://html.duckduckgo.com/html/?q=" + urllib.parse.quote(query),
        "https://www.bing.com/search?q=" + urllib.parse.quote(f"{part} {vendor} filetype:pdf"),
    ]
    part_tok = re.sub(r"[^a-z0-9]", "", part.lower())

    for ep in search_endpoints:
        try:
            raw, _, _ = _http_get(ep, timeout=12, max_bytes=512 * 1024)
            text = raw.decode("utf-8", errors="ignore")
            # Detect anti-bot/CAPTCHA page and abort that endpoint cleanly
            if any(k in text.lower() for k in ("captcha", "verify you are human", "unusual traffic")):
                continue
            # Extract direct https://...pdf links and uddg= encoded links
            candidates = re.findall(r"https?://[^\s\"'<>()]+?\.pdf(?:\?[^\s\"'<>()]*)?", text, flags=re.I)
            for enc in re.findall(r"uddg=([^&\"'<>]+)", text):
                dec = urllib.parse.unquote(enc)
                if ".pdf" in dec.lower():
                    candidates.append(dec)
            for u in candidates:
                u = u.replace("&amp;", "&")
                if u not in found:
                    found.append(u)
        except Exception:
            continue

    # Prioritize URLs containing the part number token
    found.sort(key=lambda u: (0 if part_tok and part_tok in re.sub(r"[^a-z0-9]", "", u.lower()) else 1, len(u)))
    return found[:8]


def fetch_datasheet_pdf(
    vendor: str,
    part: str,
    save_dir: Path,
    cache_dir: Path | None = None,
    direct_url: str | None = None,
    force_web: bool = False,
) -> dict[str, Any]:
    """Fetch datasheet PDF by direct URL, local cache, vendor pattern, or web search."""
    save_dir.mkdir(parents=True, exist_ok=True)
    clean_part = re.sub(r"[^\w.\-]+", "_", part.strip()) or "MOSFET"
    out_pdf = save_dir / f"{clean_part}.pdf"
    tried: list[dict[str, str]] = []

    # 1. Explicit direct PDF URL
    if direct_url and direct_url.strip():
        u = direct_url.strip()
        try:
            data, ctype, final_u = _http_get(u)
            if _is_pdf(data):
                out_pdf.write_bytes(data)
                return {
                    "ok": True,
                    "source_type": "direct_url",
                    "source_url": final_u,
                    "pdf_path": str(out_pdf),
                    "size_bytes": len(data),
                    "tried": tried,
                }
            tried.append({"url": u, "result": f"非 PDF 响应 ({ctype or 'unknown'})"})
        except Exception as exc:
            tried.append({"url": u, "result": str(exc)})

    # 2. Local cache lookup (fast offline / verified copy)
    if cache_dir and cache_dir.is_dir() and not force_web:
        p_norm = re.sub(r"[^a-z0-9]", "", part.lower())
        for f in cache_dir.glob("*.pdf"):
            f_norm = re.sub(r"[^a-z0-9]", "", f.stem.lower())
            if f_norm == p_norm or (p_norm and (p_norm in f_norm or f_norm in p_norm) and abs(len(f_norm) - len(p_norm)) <= 3):
                shutil.copy2(f, out_pdf)
                return {
                    "ok": True,
                    "source_type": "local_cache",
                    "source_url": f"cache_pdfs/{f.name}",
                    "pdf_path": str(out_pdf),
                    "size_bytes": out_pdf.stat().st_size,
                    "tried": tried,
                }

    # 3. Vendor direct PDF URL patterns (+ Infineon /part/ & OmniVision open JSON API)
    candidates = _infineon_part_page_urls(vendor, part) + _omnivision_api_urls(vendor, part) + _vendor_direct_urls(vendor, part)
    for u in candidates:
        try:
            data, ctype, final_u = _http_get(u, timeout=15)
            if _is_pdf(data):
                out_pdf.write_bytes(data)
                if cache_dir and cache_dir.is_dir():
                    try:
                        shutil.copy2(out_pdf, cache_dir / f"{clean_part}.pdf")
                    except Exception:
                        pass
                return {
                    "ok": True,
                    "source_type": "vendor_direct",
                    "source_url": final_u,
                    "pdf_path": str(out_pdf),
                    "size_bytes": len(data),
                    "tried": tried,
                }
            tried.append({"url": u, "result": f"非 PDF ({ctype[:40]})"})
        except Exception as exc:
            tried.append({"url": u, "result": str(exc)[:100]})

    # 4. Web search PDF discovery fallback
    for u in _discover_pdf_urls_via_search(vendor, part):
        if any(x["url"] == u for x in tried):
            continue
        try:
            data, ctype, final_u = _http_get(u, timeout=15)
            if _is_pdf(data):
                out_pdf.write_bytes(data)
                if cache_dir and cache_dir.is_dir():
                    try:
                        shutil.copy2(out_pdf, cache_dir / f"{clean_part}.pdf")
                    except Exception:
                        pass
                return {
                    "ok": True,
                    "source_type": "web_search",
                    "source_url": final_u,
                    "pdf_path": str(out_pdf),
                    "size_bytes": len(data),
                    "tried": tried,
                }
            tried.append({"url": u, "result": f"非 PDF ({ctype[:40]})"})
        except Exception as exc:
            tried.append({"url": u, "result": str(exc)[:100]})

    return {
        "ok": False,
        "reason": f"未能自动抓取到 {vendor} {part} 的规格书 PDF（可能受官网防爬/需登录或型号拼写差异影响）。请粘贴 PDF 直链或直接上传本地规格书 PDF 继续解析。",
        "tried": tried,
    }
