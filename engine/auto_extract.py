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
"""Automatic vector + color-separated raster curve extractor with RapidOCR axis calibration.

Supplements digitize.py for new / mixed-layout datasheets by solving three gaps:
1. Unnumbered & numbered plot title discovery + automatic frame detection (no Fig. X lock-in).
2. RapidOCR tick-label calibration for pure-raster embedded plots (no per-device axis hardcoding).
3. HSV/RGB color-channel-separated raster curve tracing with monochrome multi-curve fallback.
"""

from __future__ import annotations

import base64
import html
import io
import json
import math
import re
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pymupdf as pdf
from PIL import Image, ImageDraw
try:
    from . import vendor_rules as _vr
except ImportError:
    import vendor_rules as _vr

_OCR_ENGINE = None


def _get_ocr():
    global _OCR_ENGINE
    if _OCR_ENGINE is None:
        from rapidocr_onnxruntime import RapidOCR

        _OCR_ENGINE = RapidOCR()
    return _OCR_ENGINE


# ---------------------------------------------------------------------------
# 1. Category classification (works with BOTH numbered and unnumbered titles)
# ---------------------------------------------------------------------------
HARD_NEGATIVE_RE = re.compile(
    r"(?:\b(?:package\s+outline|dimensions?|recommended\s+land|ordering\s+information|"
    r"pin\s+configuration|marking|tape\s+and\s+reel|test\s+circuits?|waveforms?|"
    r"switching\s+times?\s+definition|clamped\s+inductive\s+switching\s+waveform|"
    r"absolute\s+maximum\s+ratings?|product\s+summary)\b|"
    r"测试电路|波形图|封装外形|编带|印字)",
    re.I,
)

NEGATIVE_RE = re.compile(
    r"\b(electronics?\s+characteristics?|electrical\s+characteristics?|thermal\s+resistance\s+ratings?)\b",
    re.I,
)

_DASH_TRANS = str.maketrans({
    "−": "-",
    "–": "-",
    "—": "-",
    "‐": "-",
    "‑": "-",
})

FAMILY_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("EOSS", re.compile(r"(?:\b(?:output\s+capacit(?:ance|or)\s+stored\s+energy|Coss\s+stored\s+energy|Eoss)\b|输出电容储能)", re.I)),
    ("SOA", re.compile(r"(?:\b(?:safe\s+operat(?:ing|ion)\s+(?:area|power)|maximum\s+safe\s+operating|SOA)\b|安全工作区)", re.I)),
    ("ZTH", re.compile(r"(?:\b(?:transient\s+thermal\s+(?:response|impedance|resistance)|effective\s+transient\s+thermal|normalized.*thermal\s+impedance|thermal\s+response|Zth)\b|瞬态热阻)", re.I)),
    ("UIS", re.compile(r"(?:\b(?:single\s+pulse\s+(?:avalanche|power)|avalanche\s+(?:energy|characteristics?|rating|current)|peak\s+current\s+capability|UIS)\b|I\s*AS\s*=\s*f\s*\(|雪崩能量|雪崩特性)", re.I)),
    ("RONVG", re.compile(r"(?:\b(?:on[- ]?(?:state\s+)?resistance(?:\s+variation)?\s*(?:vs\.?|versus|as\s+a\s+function\s+of|-)\s*gate|RDS\(?on\)?\s*(?:vs\.?|as\s+a\s+function\s+of|-)\s*(?:VGS|gate)|RDS\(?on\)?\s*=\s*f\s*\(\s*VGS)\b|导通电阻.*栅)", re.I)),
    ("RONID", re.compile(r"(?:\b(?:on[- ]?(?:state\s+)?resistance(?:\s+variation)?\s*(?:vs\.?|versus|as\s+a\s+function\s+of|-)\s*drain\s*current|RDS\(?on\)?\s*(?:vs\.?|as\s+a\s+function\s+of|-)\s*ID|RDS\(?on\)?\s*=\s*f\s*\(\s*ID)\b|导通电阻.*漏极电流)", re.I)),
    ("Rnorm", re.compile(r"(?:\b(?:normalized.*on[- ]?(?:state\s+)?resistance|on[- ]?(?:state\s+)?resistance(?:\s+variation)?\s*(?:vs\.?|versus|with|as\s+a\s+function\s+of|-)\s*(?:junction\s+)?temp(?:erature)?|RDS\(?on\)?.*normalized|drain[- ]?source\s+on[- ]?state\s+resistance.*(?:temp|factor)|RDS\(?on\)?\s*=\s*f\s*\(\s*Tj)\b|导通电阻.*温度)", re.I)),
    ("VTH_TEMP", re.compile(r"(?:\b(?:threshold\s+voltage(?:\s*(?:vs\.?|versus|as\s+a\s+function\s+of|-)\s*(?:junction\s+)?temp(?:erature)?)?|normalized.*threshold\s+voltage|gate(?:[- ]?source)?\s+threshold\s+voltage|V(?:GS)?\(?th\)?\s*(?:vs\.?|=f\(|-)\s*(?:T[ja]|temp(?:erature)?))\b|阈值电压)", re.I)),
    ("BV_TEMP", re.compile(r"(?:\b(?:breakdown\s+voltage(?:\s+variation)?|normalized.*breakdown\s+voltage|drain[- ]?source\s+breakdown\s+voltage|V\s*BR\s*\(\s*DSS\s*\)\s*=\s*f\s*\()\b|击穿电压)", re.I)),
    ("LEAKAGE", re.compile(r"(?:\b(?:drain[- ]?(?:to[- ]?)?source\s+leakage\s+current|zero\s+gate\s+voltage\s+drain\s+current|IDSS.*(?:vs\.?|voltage|temp(?:erature)?))\b|漏电流)", re.I)),
    ("SW_TIME", re.compile(r"(?:\b(?:(?:resistive\s+)?switching\s+time(?:\s+variation)?)\b|开关时间)", re.I)),
    ("CV", re.compile(r"(?:\b(?:capacitances?|Ciss|Coss|Crss)\b|电容特性)", re.I)),
    ("Qg", re.compile(r"(?:\b(?:gate[- ]?charge|QG\s*-\s*VGS|VGS\s*-\s*QG|gate[- ]?source\s+voltage\s+as\s+a\s+function\s+of\s+gate|VGS\s*=\s*f\s*\(\s*Q)\b|栅极电荷)", re.I)),
    ("VFSD_TEMP", re.compile(r"(?:\b(?:body[- ]?diode|3rd\s+quadrant|third\s+quadrant|source[- ]?drain\s+(?:\(diode\s+forward\)\s+)?(?:diode|current)|diode\s+forward|forward\s+characteristics\s+of\s+reverse\s+diode|on\s+state\s+current\s+vs\.?\s*diode|ISD\s*-\s*VSD|VSD\s*-\s*ISD|IF\s*=\s*f\s*\(\s*VSD)\b|体二极管|源极电流)", re.I)),
    ("GFS", re.compile(r"(?:\b(?:forward\s+transconductance|transconductance\s*(?:vs\.?|as\s+a\s+function\s+of|-)|g\s*fs\s*=\s*f\s*\()\b|跨导)", re.I)),
    ("IDVG_TEMP", re.compile(r"(?:\b(?:transfer\s+characteristics?|sub[- ]?threshold\s+drain\s+current|ID\s*(?:-|vs\.?|=f\()\s*VGS)\b|传输特性)", re.I)),
    ("IDVDVG", re.compile(r"(?:\b(?:output\s+characteristics?|on[- ]?(?:region|state)\s+characteristics?|ID\s*(?:-|vs\.?|=f\()\s*VDS)\b|输出特性)", re.I)),
    ("DERATING", re.compile(r"(?:\b(?:power\s+de[- ]?rating|current\s+de[- ]?rating|power\s+dissipation|power,\s*junction[- ]?to[- ]?(?:case|ambient)|(?:maximum\s+|continuous\s+)?drain\s+current(?:\s+(?:(?:vs\.?|as\s+a\s+function\s+of|-)\s*(?:case|mounting|ambient|junction|T[cCmMjJaA])|I\s*D\s*=\s*f\s*\(\s*T|T\s*[cCmM]|V\s*GS)|$)|I\s*D\s*=\s*f\s*\(\s*T\s*[cCmM]|P\s*tot\s*=\s*f\s*\()\b|最大漏极电流|功耗降额)", re.I)),
]

DEFAULT_XY = {
    "IDVDVG": ("VDS_V", "ID_A"),
    "IDVG_TEMP": ("VGS_V", "ID_A"),
    "RONID": ("ID_A", "Rds_mohm"),
    "RONVG": ("VGS_V", "Rds_mohm"),
    "Rnorm": ("Tj_degC", "Rds_normalized"),
    "Rabs": ("Tj_degC", "Rds_mohm"),
    "VTH_TEMP": ("Tj_degC", "Vth_V"),
    "BV_TEMP": ("Tj_degC", "BVDSS_V"),
    "LEAKAGE": ("VDS_V", "IDSS_nA"),
    "SW_TIME": ("RG_ohm", "time_ns"),
    "CV": ("VDS_V", "C_pF"),
    "VFSD_TEMP": ("VSD_V", "ISD_A"),
    "Qg": ("Qg_nC", "VGS_V"),
    "EOSS": ("VDS_V", "Eoss_uJ"),
    "SOA": ("VDS_V", "ID_A"),
    "UIS": ("pulse_width_s", "IAS_A"),
    "ZTH": ("pulse_width_s", "Zth_K_W"),
    "DERATING": ("Tc_degC", "Limit"),
    "GFS": ("ID_A", "gfs_S"),
}


def classify_plot(title_text: str, axis_text: str) -> str | None:
    title_norm = _clean_text(title_text)
    axis_norm = _clean_text(axis_text)
    combined = f"{title_norm} {axis_norm}".strip()
    if not combined:
        return None
    # Hard negatives (test circuits, waveforms, package outlines) always win over curve keywords
    if HARD_NEGATIVE_RE.search(title_norm):
        return None
    if NEGATIVE_RE.search(title_norm) and not any(rx.search(title_norm) for _, rx in FAMILY_RULES):
        return None

    # Disambiguate generic 'drain-source on-state resistance' / 'drain-source on resistance' titles by axis/function
    if re.search(r"drain[- ]?source\s+on(?:[- ]?state)?\s+resistance", title_norm, re.I) and not re.search(r"normal|factor|vs\.?|as\s+a\s+function", title_norm, re.I):
        if re.search(r"=\s*f\s*\(\s*I\s*D\s*\)|\bID\s*[\[\(]\s*A\s*[\]\)]", combined, re.I):
            return "RONID"
        if re.search(r"=\s*f\s*\(\s*V\s*GS\s*\)|\bVGS\s*[\[\(]\s*V\s*[\]\)]", combined, re.I):
            return "RONVG"
        if re.search(r"=\s*f\s*\(\s*T\s*j\s*\)|\bT\s*j\s*[\[\(]\s*°?C\s*[\]\)]", combined, re.I):
            if re.search(r"\b(m[ΩΩRW]|ohm)\b|Ω|m\s*W", combined, re.I) and not re.search(r"normal|标准", combined, re.I):
                return "Rabs"
            return "Rnorm"

    # Check title first (highest precision), then combined title + axis text
    for text_src in (title_norm, combined):
        for fam, rx in FAMILY_RULES:
            if rx.search(text_src):
                if fam == "Rnorm" and re.search(r"\b(m[ΩΩRW]|ohm)\b|Ω|m\s*W", axis_norm, re.I) and not re.search(r"normal|factor|标准", combined, re.I):
                    return "Rabs"
                return fam
    return None


def _clean_text(s: str) -> str:
    return " ".join(s.translate(_DASH_TRANS).replace("\n", " ").split())


def _iou(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    ix0, iy0 = max(a[0], b[0]), max(a[1], b[1])
    ix1, iy1 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, ix1 - ix0) * max(0.0, iy1 - iy0)
    ua = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    ub = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    return inter / (ua + ub - inter) if (ua + ub - inter) > 0 else 0.0


# ---------------------------------------------------------------------------
# 2. Automatic frame discovery (vector frames + embedded raster PNGs)
# ---------------------------------------------------------------------------
def _detect_raster_plot_box(arr_rgb: np.ndarray) -> tuple[int, int, int, int] | None:
    """Detect inner plot axis box inside an embedded raster image using morphological line opening (rejects vertical Y-label text!)."""
    h, w, _ = arr_rgb.shape
    gray = arr_rgb.mean(axis=2)
    mx, my = max(5, int(w * 0.015)), max(5, int(h * 0.015))
    # Morphological kernels eliminate vertical/horizontal text glyphs while preserving genuine continuous axis/grid lines
    k_h = cv2.getStructuringElement(cv2.MORPH_RECT, (max(35, w // 6), 1))
    k_v = cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(35, h // 6)))

    for thr in (95.0, 155.0, 205.0):
        m = (gray < thr).astype(np.uint8) * 255
        mh = cv2.morphologyEx(m, cv2.MORPH_OPEN, k_h) > 0
        mv = cv2.morphologyEx(m, cv2.MORPH_OPEN, k_v) > 0
        h_lines = np.where(mh.sum(axis=1) > w * 0.36)[0]
        v_lines = np.where(mv.sum(axis=0) > h * 0.36)[0]
        h_in = h_lines[(h_lines >= my) & (h_lines <= h - 1 - my)]
        v_in = v_lines[(v_lines >= mx) & (v_lines <= w - 1 - mx)]
        if len(h_in) >= 2 and len(v_in) >= 2:
            x0, x1 = int(v_in[0]), int(v_in[-1])
            y0, y1 = int(h_in[0]), int(h_in[-1])
            if (x1 - x0) >= w * 0.35 and (y1 - y0) >= h * 0.35:
                return (x0, y0, x1, y1)
        # L-shaped raster plot (horizontal gridlines + left vertical wall only, no solid right border)
        if len(h_in) >= 2 and len(v_in) == 1:
            y0, y1 = int(h_in[0]), int(h_in[-1])
            x0 = int(v_in[0])
            row_band = mh[max(0, y1 - 1):min(h, y1 + 2), mx:w - mx].any(axis=0)
            xs_span = np.where(row_band)[0] + mx
            if len(xs_span) >= 20:
                x1 = int(xs_span[-1])
                if (x1 - x0) >= w * 0.35 and (y1 - y0) >= h * 0.35:
                    return (x0, y0, x1, y1)
        # Inverted L-shape (vertical gridlines + bottom horizontal wall only, no solid top border)
        if len(v_in) >= 2 and len(h_in) == 1:
            x0, x1 = int(v_in[0]), int(v_in[-1])
            y1 = int(h_in[0])
            col_band = mv[my:h - my, max(0, x0 - 1):min(w, x0 + 2)].any(axis=1)
            ys_span = np.where(col_band)[0] + my
            if len(ys_span) >= 20:
                y0 = int(ys_span[0])
                if (x1 - x0) >= w * 0.35 and (y1 - y0) >= h * 0.35:
                    return (x0, y0, x1, y1)

    # Final fallback: accept outer edge lines only if they form a plausible box
    m = gray < 95.0
    h_lines = np.where(m.sum(axis=1) > w * 0.42)[0]
    v_lines = np.where(m.sum(axis=0) > h * 0.42)[0]
    if len(h_lines) < 2 or len(v_lines) < 2:
        return None
    x0, x1 = int(v_lines[0]), int(v_lines[-1])
    y0, y1 = int(h_lines[0]), int(h_lines[-1])
    if (x1 - x0) < w * 0.35 or (y1 - y0) < h * 0.35:
        return None
    return (x0, y0, x1, y1)


def _cluster_1d(vals: list[float], tol: float = 2.0) -> list[float]:
    if not vals:
        return []
    s = sorted(vals)
    groups = [[s[0]]]
    for v in s[1:]:
        if abs(v - groups[-1][-1]) <= tol:
            groups[-1].append(v)
        else:
            groups.append([v])
    return [float(np.mean(g)) for g in groups]


_TABLE_WORD_RE = re.compile(r"\b(Min\.?|Typ\.?|Max\.?|Unit|Symbol|Parameter|Test\s+Condition|Limiting|Values)\b|参数|符号|测试条件|单位", re.I)


def _has_axis_ticks_outside(page, left: float, top: float, right: float, bot: float) -> bool:
    """Return True if at least 2 numeric tick tokens appear along an X-edge and 2 along a Y-edge (with bottom or left present)."""
    pw, ph = page.rect.width, page.rect.height
    xb = _merge_pdf_tick_words(page.get_text("words", clip=pdf.Rect(max(0, left - 6), bot + 0.5, min(pw, right + 14), min(ph, bot + 22))))
    xt = _merge_pdf_tick_words(page.get_text("words", clip=pdf.Rect(max(0, left - 6), max(0, top - 22), min(pw, right + 14), max(0, top - 0.5))))
    yl = _merge_pdf_tick_words(page.get_text("words", clip=pdf.Rect(max(0, left - 46), max(0, top - 6), max(0, left - 0.5), min(ph, bot + 4))))
    yr = _merge_pdf_tick_words(page.get_text("words", clip=pdf.Rect(min(pw, right + 0.5), max(0, top - 6), min(pw, right + 46), min(ph, bot + 4))))
    return (len(xb) >= 2 or len(xt) >= 2) and (len(yl) >= 2 or len(yr) >= 2) and (len(xb) >= 2 or len(yl) >= 2)


_TABLE_HEADER_STRONG_RE = re.compile(r"\b(Unit|Symbol|Parameter|Test\s+Condition|Limiting|Values)\b|参数|符号|测试条件|单位", re.I)


def _is_table_box(page, left: float, top: float, right: float, bot: float) -> bool:
    in_words = page.get_text("words", clip=pdf.Rect(left + 2, top + 2, right - 2, bot - 2))
    pw, ph = page.rect.width, page.rect.height
    if len(in_words) >= 6:
        joined = " ".join(str(w[4]) for w in in_words)
        if len(_TABLE_HEADER_STRONG_RE.findall(joined)) >= 2:
            return True
        if len(_TABLE_WORD_RE.findall(joined)) >= 2:
            # Preserve plots whose interior legend contains 'typ'/'max' (e.g. Infineon Diagram 12 '25°C, typ / max')
            if not _has_axis_ticks_outside(page, left, top, right, bot):
                return True
        # Reject electrical-table Test-Conditions column boxes (multiple '=' conditions & zero left Y-axis ticks)
        if joined.count("=") >= 2 and re.search(r"\b(?:VDS|VGS|ID|MHz)\s*=", joined):
            yl = _merge_pdf_tick_words(page.get_text("words", clip=pdf.Rect(max(0, left - 46), max(0, top - 6), max(0, left - 0.5), min(ph, bot + 4))))
            if len(yl) < 2:
                return True
    if len(in_words) > 40:
        # Preserve plots with rich interior legends/notes (e.g. onsemi Zth) if they have real outer axis ticks
        if not _has_axis_ticks_outside(page, left, top, right, bot):
            return True
    return False


def _discover_vector_frames(page) -> list[tuple[float, float, float, float]]:
    drawings = page.get_drawings()
    h_segs: list[tuple[float, float, float]] = []  # (x0, x1, y)
    v_segs: list[tuple[float, float, float]] = []  # (y0, y1, x)
    direct_boxes: list[tuple[float, float, float, float]] = []
    for d in drawings:
        dtype = d.get("type")
        col = d.get("color") if dtype in {"s", "fs"} else d.get("fill")
        is_white_bg = (col is not None and min(col[:3]) > 0.92)
        for it in d.get("items", []):
            op = it[0]
            pairs = []
            if op == "l":
                pairs.append(((float(it[1].x), float(it[1].y)), (float(it[2].x), float(it[2].y))))
            elif op == "re":
                r = it[1]
                # Skip white filled background cards that wrap chart + titles + ticks!
                if dtype == "f" and is_white_bg:
                    continue
                if dtype in {"s", "fs"} and not is_white_bg and 75 <= r.width <= page.rect.width * 0.82 and 55 <= r.height <= page.rect.height * 0.45:
                    direct_boxes.append((float(r.x0), float(r.y0), float(r.x1), float(r.y1)))
                cs = [(r.x0, r.y0), (r.x1, r.y0), (r.x1, r.y1), (r.x0, r.y1), (r.x0, r.y0)]
                pairs.extend(zip(cs, cs[1:]))
            for (x0, y0), (x1, y1) in pairs:
                if abs(y1 - y0) <= 0.9 and abs(x1 - x0) >= 60:
                    h_segs.append((min(x0, x1), max(x0, x1), 0.5 * (y0 + y1)))
                if abs(x1 - x0) <= 0.9 and abs(y1 - y0) >= 50:
                    v_segs.append((min(y0, y1), max(y0, y1), 0.5 * (x0 + x1)))

    # Also collect thin horizontal/vertical image-strip gridlines/frames (e.g. Infineon OptiMOS 5 FrameMaker PDFs)
    # Use single-pass get_image_info(xrefs=True) (~20ms) instead of O(N) get_image_rects(xref) display-list rescans!
    for it in page.get_image_info(xrefs=True):
        bx0, by0, bx1, by1 = it["bbox"]
        bw_i, bh_i = float(bx1 - bx0), float(by1 - by0)
        if bh_i <= 3.0 and bw_i >= 60.0:
            h_segs.append((float(bx0), float(bx1), 0.5 * (float(by0) + float(by1))))
        elif bw_i <= 3.0 and bh_i >= 50.0:
            v_segs.append((float(by0), float(by1), 0.5 * (float(bx0) + float(bx1))))

    # Deduplicate overlapping horizontal/vertical segments on a 1pt grid to prevent O(N^2) blowups on 400+ gridline pages
    if len(h_segs) > 40:
        seen_h: set[tuple[int, int, int]] = set()
        h_ded: list[tuple[float, float, float]] = []
        for a, b, c in h_segs:
            k = (int(round(a)), int(round(b)), int(round(c)))
            if k not in seen_h:
                seen_h.add(k)
                h_ded.append((a, b, c))
        h_segs = h_ded
    if len(v_segs) > 40:
        seen_v: set[tuple[int, int, int]] = set()
        v_ded: list[tuple[float, float, float]] = []
        for a, b, c in v_segs:
            k = (int(round(a)), int(round(b)), int(round(c)))
            if k not in seen_v:
                seen_v.add(k)
                v_ded.append((a, b, c))
        v_segs = v_ded

    raw: list[tuple[float, tuple[float, float, float, float]]] = []
    # Also add direct stroked axis rectangles (important for dashed-grid plots with only an outer frame)
    for left, top, right, bot in direct_boxes:
        w, h = right - left, bot - top
        if not (0.55 <= w / h <= 3.6):
            continue
        if _is_table_box(page, left, top, right, bot):
            continue
        raw.append((3.0 + w * 0.01, (left, top, right, bot)))

    # Group h_segs into chart candidates (allow len(ys) >= 2 for dashed-grid charts!)
    seen_h_keys: set[tuple[int, int, int]] = set()
    for sx0, sx1, sy in sorted(h_segs, key=lambda s: s[1] - s[0], reverse=True):
        sw = sx1 - sx0
        if sw < 75 or sw > page.rect.width * 0.85:
            continue
        hk = (int(round(sx0 / 8)), int(round(sx1 / 8)), int(round(sy / 40)))
        if hk in seen_h_keys:
            continue
        seen_h_keys.add(hk)
        grp_h = [
            h for h in h_segs
            if abs(h[0] - sx0) <= 6.5 and abs(h[1] - sx1) <= 6.5
        ]
        ys_all = _cluster_1d([h[2] for h in grp_h], 2.0)
        if len(ys_all) < 2:
            continue
        # Split vertically stacked charts in the same column whenever gap > 45 pt (or match pair-wise via vertical walls)
        y_blocks: list[list[float]] = [[ys_all[0]]]
        for yv in ys_all[1:]:
            if yv - y_blocks[-1][-1] > 45.0:
                y_blocks.append([yv])
            else:
                y_blocks[-1].append(yv)

        # If a chart has dashed interior gridlines, its top & bottom borders are separated by 70..260 pt -> pair adjacent 1-element blocks if connected by v_segs!
        merged_blocks: list[list[float]] = []
        i = 0
        while i < len(y_blocks):
            if len(y_blocks[i]) == 1 and i + 1 < len(y_blocks) and len(y_blocks[i + 1]) == 1:
                y_t, y_b = y_blocks[i][0], y_blocks[i + 1][0]
                if 55 <= (y_b - y_t) <= page.rect.height * 0.42:
                    has_wall = any(
                        sx0 - 6 <= v[2] <= sx1 + 6
                        and abs(v[0] - y_t) <= 8 and abs(v[1] - y_b) <= 8
                        for v in v_segs
                    )
                    if has_wall:
                        merged_blocks.append([y_t, y_b])
                        i += 2
                        continue
            merged_blocks.append(y_blocks[i])
            i += 1

        # Also recover sparse-grid / 3-decade log-Y charts (e.g. Infineon diode forward with 72pt decade spacing > 45pt)
        # by grouping horizontal segments spanned by matching vertical grid walls (v[0]..v[1]).
        wall_spans: list[tuple[float, float]] = []
        for v in v_segs:
            if sx0 - 6 <= v[2] <= sx1 + 6 and 55 <= (v[1] - v[0]) <= page.rect.height * 0.45:
                if not any(abs(v[0] - ws[0]) <= 6 and abs(v[1] - ws[1]) <= 6 for ws in wall_spans):
                    wall_spans.append((v[0], v[1]))
        for wy0, wy1 in wall_spans:
            ys_in = [y for y in ys_all if wy0 - 6 <= y <= wy1 + 6]
            if len(ys_in) >= 2 and (ys_in[-1] - ys_in[0]) >= 55:
                if not any(abs(mb[0] - ys_in[0]) <= 8 and abs(mb[-1] - ys_in[-1]) <= 8 for mb in merged_blocks):
                    merged_blocks.append(ys_in)

        for ys in merged_blocks:
            if len(ys) < 2:
                continue
            sub_h = [h for h in grp_h if ys[0] - 3 <= h[2] <= ys[-1] + 3]
            left = float(np.median([h[0] for h in sub_h]))
            right = float(np.median([h[1] for h in sub_h]))
            top, bot = min(ys), max(ys)
            grp_v = [
                v for v in v_segs
                if left - 4 <= v[2] <= right + 4
                and max(0.0, min(bot + 25, v[1]) - max(top - 25, v[0])) / max(1.0, bot - top) >= 0.55
                and (v[1] - v[0]) <= page.rect.height * 0.45
            ]
            xs = _cluster_1d([v[2] for v in grp_v], 2.0)
            if len(xs) < 2:
                continue
            # Snap outer top/bottom to vertical gridline extents (interior h_segs sit 1 step inside frame)
            v_top = float(np.median([v[0] for v in grp_v]))
            v_bot = float(np.median([v[1] for v in grp_v]))
            if 0 <= top - v_top <= 35:
                top = v_top
            if 0 <= v_bot - bot <= 35:
                bot = v_bot
            if abs(min(xs) - left) < 12:
                left = min(xs)
            if abs(max(xs) - right) < 12:
                right = max(xs)
            w, h = right - left, bot - top
            if not (75 <= w <= page.rect.width * 0.82 and 55 <= h <= page.rect.height * 0.45):
                continue
            if not (0.55 <= w / h <= 3.6):
                continue
            if _is_table_box(page, left, top, right, bot):
                continue
            score = len(ys) * 3.0 + len(xs) * 3.0 + w * 0.02
            raw.append((score, (left, top, right, bot)))

    # Also detect L-shaped open vector axes (1 bottom horizontal axis + 1 left vertical axis meeting at corner)
    # Deduplicate candidate boxes on a 2pt grid before expensive text checks so dense grid pages stay sub-second
    seen_cand: set[tuple[int, int, int, int]] = {
        (int(round(b[0] / 2)), int(round(b[1] / 2)), int(round(b[2] / 2)), int(round(b[3] / 2)))
        for _, b in raw
    }
    for hx0, hx1, hy in h_segs:
        hw = hx1 - hx0
        if not (75 <= hw <= page.rect.width * 0.80):
            continue
        for vy0, vy1, vx in v_segs:
            vh = vy1 - vy0
            if not (55 <= vh <= page.rect.height * 0.42):
                continue
            if abs(vx - hx0) <= 3.5 and abs(vy1 - hy) <= 3.5 and (0.55 <= hw / vh <= 3.6):
                cand = (min(hx0, vx), vy0, hx1, max(hy, vy1))
                ck = (int(round(cand[0] / 2)), int(round(cand[1] / 2)), int(round(cand[2] / 2)), int(round(cand[3] / 2)))
                if ck in seen_cand:
                    continue
                seen_cand.add(ck)
                if not _is_table_box(page, *cand):
                    raw.append((2.5 + hw * 0.005, cand))

    # Deduplicate raw boxes on a 2pt grid before _has_axis_ticks_outside checks
    ded_raw_map: dict[tuple[int, int, int, int], tuple[float, tuple[float, float, float, float]]] = {}
    for sc, b in raw:
        bk = (int(round(b[0] / 2)), int(round(b[1] / 2)), int(round(b[2] / 2)), int(round(b[3] / 2)))
        if bk not in ded_raw_map or sc > ded_raw_map[bk][0]:
            ded_raw_map[bk] = (sc, b)
    raw = list(ded_raw_map.values())

    # Drop outer table/card wrapper boxes that strictly enclose a higher-grid inner plot box
    page_words_count = len(page.get_text("words"))
    any_box_has_ticks = any(_has_axis_ticks_outside(page, *b) for _, b in raw)
    filtered: list[tuple[float, tuple[float, float, float, float]]] = []
    for sc, b in raw:
        is_wrapper = any(
            (ob[0] >= b[0] + 5 and ob[2] <= b[2] - 5 and ob[1] >= b[1] + 5 and ob[3] <= b[3] - 5 and osc >= 10.0)
            for osc, ob in raw
        )
        if is_wrapper:
            continue
        # Reject empty outer card / schematic / table-column borders that lack external axis ticks on text-bearing pages
        if not _has_axis_ticks_outside(page, *b):
            if any_box_has_ticks or page_words_count > 35:
                continue
        filtered.append((sc, b))

    filtered.sort(key=lambda t: t[0], reverse=True)
    chosen: list[tuple[float, float, float, float]] = []
    for _, b in filtered:
        if any(_iou(b, prev) >= 0.35 for prev in chosen):
            continue
        # Suppress inner sub-cells (e.g. SOA log-decade sub-boxes) strictly enclosed inside an already chosen full plot box
        ba = max(1.0, (b[2] - b[0]) * (b[3] - b[1]))
        is_subcell = False
        for prev in chosen:
            ix0, iy0 = max(b[0], prev[0]), max(b[1], prev[1])
            ix1, iy1 = min(b[2], prev[2]), min(b[3], prev[3])
            inter = max(0.0, ix1 - ix0) * max(0.0, iy1 - iy0)
            if inter / ba >= 0.85:
                is_subcell = True
                break
        if not is_subcell:
            chosen.append(b)
    return chosen


def discover_plots(doc, page_index: int, vendor_profile: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Discover both embedded raster plots and vector plots on a page without requiring Fig. X numbers."""
    page = doc[page_index]
    if vendor_profile is None:
        p0_txt = doc[0].get_text("text") if len(doc) > 0 else ""
        vendor_profile = _vr.get_vendor_profile(_vr.detect_vendor_key(p0_txt))
    plots: list[dict[str, Any]] = []
    vframes = _discover_vector_frames(page)

    # Count image xref occurrences across pages to filter repeated watermarks / full-page stamps (e.g. onsemi OBSOLETE)
    xref_page_counts: dict[int, int] = {}
    for p_i in range(len(doc)):
        seen_on_p: set[int] = set()
        for im in doc[p_i].get_images(full=False):
            seen_on_p.add(im[0])
        for xr in seen_on_p:
            xref_page_counts[xr] = xref_page_counts.get(xr, 0) + 1
    page_area = max(1.0, float(page.rect.width * page.rect.height))

    # 1. Embedded raster charts (single-pass get_image_info avoids O(N) display-list rescans on 400+ image-strip pages)
    seen_raster_xrefs: set[int] = set()
    for it in page.get_image_info(xrefs=True):
        xref = int(it.get("xref") or 0)
        if xref <= 0 or xref in seen_raster_xrefs:
            continue
        r = pdf.Rect(it["bbox"])
        if r.width < 110 or r.height < 80:
            continue
        seen_raster_xrefs.add(xref)
        area_frac = (r.width * r.height) / page_area
        rep_cnt = xref_page_counts.get(xref, 1)
        if rep_cnt >= 3 or (rep_cnt >= 2 and area_frac >= 0.40):
            continue
        if area_frac >= 0.85 and vframes:
            continue
        try:
            raw_img = doc.extract_image(xref)
            if not raw_img:
                continue
            pil_im = Image.open(io.BytesIO(raw_img["image"])).convert("RGB")
        except Exception:
            continue
        arr = np.array(pil_im)
        box_px = _detect_raster_plot_box(arr)
        if box_px is None:
            continue
        ih, iw, _ = arr.shape
        bx0, by0, bx1, by1 = box_px
        axis_pt = (
            r.x0 + (bx0 / iw) * r.width,
            r.y0 + (by0 / ih) * r.height,
            r.x0 + (bx1 / iw) * r.width,
            r.y0 + (by1 / ih) * r.height,
        )
        plots.append({
            "source": "raster_img",
            "axis": axis_pt,
            "img_rect": (r.x0, r.y0, r.x1, r.y1),
            "img_box_px": box_px,
            "img_arr": arr,
            "xref": xref,
        })

    # 2. Vector frames (skip any overlapping an embedded raster plot)
    for vb in vframes:
        if any(_iou(vb, p["axis"]) >= 0.35 for p in plots):
            continue
        plots.append({"source": "vector", "axis": vb})

    # 3. Global 1-to-1 caption assignment (handles Fig./Figure/Diagram/图 AND Infineon '1 Power dissipation' numbered titles)
    out: list[dict[str, Any]] = []
    ordered_plots = sorted(plots, key=lambda z: (round(z["axis"][1] / 40), z["axis"][0]))
    fig_cap_re = re.compile(r"^(?:fig(?:ure)?\.?\s*\d+[a-z]?|diagram\s*\d+|图\s*\d+)\b", re.I)
    num_cap_re = re.compile(r"^(\d{1,2})\s+([A-Z][a-zA-Z]{2,}(?:\.|\s))")

    # Detect 2-column midpoint if plots are arranged side-by-side
    pw = float(page.rect.width)
    left_plots = [p for p in ordered_plots if 0.5 * (p["axis"][0] + p["axis"][2]) < pw * 0.48]
    right_plots = [p for p in ordered_plots if 0.5 * (p["axis"][0] + p["axis"][2]) > pw * 0.52]
    col_mid = (
        0.5 * (max(p["axis"][2] for p in left_plots) + min(p["axis"][0] for p in right_plots))
        if (left_plots and right_plots)
        else pw * 0.50
    )
    has_two_cols = bool(left_plots and right_plots)

    assigned_cap: dict[int, tuple[int, float, str]] = {}  # idx -> (priority, dist, text)
    cap_items: list[tuple[float, float, float, float, str, bool]] = []  # (x0,y0,x1,y1,txt,is_explicit_fig)
    fig_start_re = re.compile(r"^(?:fig(?:ure)?\.?|diagram|图)$", re.I)
    fig_inline_re = re.compile(r"^(?:fig(?:ure)?\.?\d+|diagram\d+|图\d+)", re.I)

    page_words = page.get_text("words")
    row_groups: list[list[tuple]] = []
    for w in sorted(page_words, key=lambda z: (round(z[1] / 4.0), z[0])):
        if row_groups and abs(w[1] - row_groups[-1][0][1]) <= 4.5:
            row_groups[-1].append(w)
        else:
            row_groups.append([w])

    for rwords in row_groups:
        rwords.sort(key=lambda z: z[0])
        seg_starts = [0]
        for wi in range(1, len(rwords)):
            tok = str(rwords[wi][4]).strip()
            prev_tok = str(rwords[wi - 1][4]).strip()
            gap = float(rwords[wi][0]) - float(rwords[wi - 1][2])
            is_cap_tok = bool(fig_start_re.match(tok) or fig_inline_re.match(tok))
            # Also split Infineon numbered titles like '1 Power dissipation   2 Drain current'
            is_num_title = (
                re.fullmatch(r"\d{1,2}", tok)
                and wi + 1 < len(rwords)
                and bool(re.match(r"^[A-Z][a-zA-Z]{2,}", str(rwords[wi + 1][4]).strip()))
                and gap > 12.0
            )
            crosses_col = has_two_cols and float(rwords[wi - 1][2]) < col_mid - 6.0 and float(rwords[wi][0]) > col_mid - 14.0 and gap > 14.0
            if gap > 36.0 or (is_cap_tok and gap > 8.0 and prev_tok.lower() != "see") or is_num_title or crosses_col:
                seg_starts.append(wi)
        seg_starts.append(len(rwords))
        for si in range(len(seg_starts) - 1):
            seg = rwords[seg_starts[si]:seg_starts[si + 1]]
            txt = _clean_text(" ".join(str(w[4]) for w in seg))
            if not txt:
                continue
            sx0 = min(float(w[0]) for w in seg)
            sy0 = min(float(w[1]) for w in seg)
            sx1 = max(float(w[2]) for w in seg)
            sy1 = max(float(w[3]) for w in seg)
            # Reject text sitting INSIDE an existing plot box
            inside_any = any(
                (sx0 >= p["axis"][0] + 2 and sx1 <= p["axis"][2] - 2 and sy0 >= p["axis"][1] + 2 and sy1 <= p["axis"][3] - 2)
                for p in ordered_plots
            )
            if inside_any:
                continue
            if fig_cap_re.match(txt):
                # Reject table cross-references like 'Fig. 17 - 68 - nC', NOT real titles like 'Fig. 4 Capacitance (pF)'
                if re.search(r"-\s*[\d.]+\s*(?:-\s*)?(?:nC|pF|mΩ|kV|μs|ns|mJ|K/W|°C/W)\b", txt):
                    continue
                cap_items.append((sx0, sy0, sx1, sy1, txt, True))
            elif num_cap_re.match(txt) and not re.search(r"\b(?:Rev\.|page|Table|Section|Notes?|Document)\b", txt, re.I) and not NEGATIVE_RE.search(txt):
                # Exclude bullet/table/axis numbers and section headings; require >= 2 alphabetic words
                if len(re.findall(r"[A-Za-z]{3,}", txt)) >= 2:
                    cap_items.append((sx0, sy0, sx1, sy1, txt, False))

    # Detect page-wide caption polarity (above-plot vs below-plot) from top-most / bottom-most plots
    polarity = "auto"
    if ordered_plots and cap_items:
        min_y0 = min(p["axis"][1] for p in ordered_plots)
        max_y1 = max(p["axis"][3] for p in ordered_plots)
        above_hits = sum(1 for _, _, _, cy1, _, _ in cap_items if 0 <= (min_y0 - cy1) <= 84.0)
        below_hits = sum(1 for _, cy0, _, _, _, _ in cap_items if 0 <= (cy0 - max_y1) <= 82.0)
        if above_hits > 0 and below_hits == 0:
            polarity = "above"
        elif below_hits > 0 and above_hits == 0:
            polarity = "below"
        elif above_hits > 0 and below_hits > 0:
            # Prefer explicit Fig./Diagram captions if mixed with numbered headings
            exp_abv = sum(1 for _, _, _, cy1, _, ex in cap_items if ex and 0 <= (min_y0 - cy1) <= 84.0)
            exp_bel = sum(1 for _, cy0, _, _, _, ex in cap_items if ex and 0 <= (cy0 - max_y1) <= 82.0)
            if exp_bel > exp_abv:
                polarity = "below"
            elif exp_abv > exp_bel:
                polarity = "above"
    elif ordered_plots and not cap_items:
        # Unnumbered plot pages (e.g. Vishay Siliconix): infer polarity from top-row plots
        min_y0 = min(p["axis"][1] for p in ordered_plots)
        top_abv = 0
        top_bel = 0
        for pl in ordered_plots:
            if pl["axis"][1] > min_y0 + 25.0:
                continue
            x0, y0, x1, y1 = pl["axis"]
            ta = _clean_text(page.get_text("text", clip=pdf.Rect(max(0, x0 - 45), max(0, y0 - 55), min(pw, x1 + 35), max(1, y0 - 4))))
            tb = _clean_text(page.get_text("text", clip=pdf.Rect(max(0, x0 - 45), y1 + 10, min(pw, x1 + 35), min(page.rect.height, y1 + 58))))
            if any(rx.search(ta) for _, rx in FAMILY_RULES):
                top_abv += 1
            if any(rx.search(tb) for _, rx in FAMILY_RULES):
                top_bel += 1
        if top_bel > 0 and top_abv == 0:
            polarity = "below"
        elif top_abv > 0 and top_bel == 0:
            polarity = "above"

    # Merge 2-line wrapped captions / subtitles (clamped to the caption's own column; never clamp page-centered captions)
    for bx0, by0, bx1, by1, btxt, is_exp in cap_items:
        bcx = 0.5 * (bx0 + bx1)
        cap_centered = (bx0 < col_mid - 12.0 and bx1 > col_mid + 12.0)
        c_left = max(0.0, bx0 - 15.0)
        c_right = min(pw, bx1 + 45.0)
        if has_two_cols and not cap_centered:
            if bcx < col_mid:
                c_right = min(c_right, col_mid - 2.0)
            else:
                c_left = max(c_left, (col_mid + 1.0) if bx0 >= col_mid - 2.0 else (bx0 - 4.0))
        next_plot_y0 = min(
            [page.rect.height]
            + [p["axis"][1] - 4.0 for p in ordered_plots if p["axis"][1] > by1 + 2.0 and not (p["axis"][2] < c_left or p["axis"][0] > c_right)]
        )
        cont_y1 = min(page.rect.height, by1 + 26.0, next_plot_y0)
        cont_rect = pdf.Rect(c_left, by1 + 0.5, max(c_left + 1.0, c_right), max(by1 + 1.0, cont_y1))
        cont_txt = _clean_text(page.get_text("text", clip=cont_rect))
        full_txt = (
            f"{btxt} {cont_txt}".strip()
            if (cont_txt and not fig_cap_re.match(cont_txt) and not num_cap_re.match(cont_txt) and len(cont_txt) > 3)
            else btxt
        )
        best_idx = -1
        best_dist = 999.0
        for idx, pl in enumerate(ordered_plots):
            x0, y0, x1, y1 = pl["axis"]
            pcx = 0.5 * (x0 + x1)
            is_centered = (x0 < col_mid - 12.0 and x1 > col_mid + 12.0)
            # In 2-column layouts, captions must belong to the same column as non-centered plots
            if has_two_cols and not is_centered and (x1 - x0) < pw * 0.55:
                if (pcx < col_mid) != (bcx < col_mid):
                    continue
            if bx1 < x0 - 75 or bx0 > x1 + 75:
                continue
            if abs(bcx - pcx) > max(145.0, 0.85 * (x1 - x0)):
                continue
            if polarity != "below" and by1 <= y0 + 4.0 and (y0 - by1) <= 84.0:
                dist = max(0.0, y0 - by1)
            elif polarity != "above" and by0 >= y1 - 4.0 and (by0 - y1) <= 84.0:
                dist = abs((by0 - y1) - 18.0) + 4.0
            else:
                continue
            if dist < best_dist:
                best_dist = dist
                best_idx = idx
        if best_idx >= 0:
            prio = 0 if is_exp else 1
            prev = assigned_cap.get(best_idx)
            if prev is None or (prio, best_dist) < (prev[0], prev[1]):
                assigned_cap[best_idx] = (prio, best_dist, full_txt)

    for idx, pl in enumerate(ordered_plots):
        x0, y0, x1, y1 = pl["axis"]
        cx = 0.5 * (x0 + x1)
        col_l = max(10.0, x0 - 60.0)
        col_r = min(pw - 10.0, x1 + 45.0)
        is_centered = (x0 < col_mid - 12.0 and x1 > col_mid + 12.0)
        if has_two_cols and not is_centered and (x1 - x0) < pw * 0.55:
            if cx < col_mid:
                col_r = min(col_r, col_mid - 4.0)
            else:
                col_l = max(col_l, col_mid - 12.0)

        same_col = [o["axis"] for o in ordered_plots if o is not pl and not (o["axis"][2] < col_l or o["axis"][0] > col_r)]
        above_pad = 42.0 if polarity == "below" else 36.0
        above_lim = max([20.0] + [o[3] + above_pad for o in same_col if o[3] < y0])
        below_lim = min([page.rect.height - 18.0] + [o[1] - 18.0 for o in same_col if o[1] > y1])

        below_y0 = y1 + 10.0
        below_y1 = min(below_lim, y1 + 65.0)
        above_y0 = max(above_lim, y0 - 82.0)
        above_y1 = max(above_y0 + 1.0, y0 - 4.0)

        below_rect = pdf.Rect(col_l, below_y0, max(col_l + 1.0, col_r), max(below_y0 + 1.0, below_y1))
        above_rect = pdf.Rect(col_l, above_y0, max(col_l + 1.0, col_r), above_y1)
        axis_rect = pdf.Rect(max(0, x0 - 55), max(0, y0 - 12), min(pw, x1 + 20), min(page.rect.height, y1 + 32))

        t_below = _clean_text(page.get_text("text", clip=below_rect))
        t_above = _clean_text(page.get_text("text", clip=above_rect))
        t_axis = _clean_text(page.get_text("text", clip=axis_rect))

        own_cap = assigned_cap[idx][2] if idx in assigned_cap else ""
        if own_cap and HARD_NEGATIVE_RE.search(own_cap):
            continue
        if not own_cap and (
            (polarity != "below" and fig_cap_re.search(t_above) and HARD_NEGATIVE_RE.search(t_above))
            or (polarity != "above" and fig_cap_re.search(t_below) and HARD_NEGATIVE_RE.search(t_below))
        ):
            continue

        order: list[tuple[str, str]] = []
        if own_cap:
            # Own matched caption is authoritative — NEVER steal neighbor's title from opposite side!
            order.append((own_cap, own_cap))
            order.append((f"{own_cap} {t_axis}", own_cap))
        elif polarity == "above":
            order.extend([(t_above, t_above), (t_axis, t_above or t_axis)])
        elif polarity == "below":
            order.extend([(t_below, t_below), (t_axis, t_below or t_axis)])
        else:
            order.extend([(t_below, t_below), (t_above, t_above), (t_axis, t_below or t_above or t_axis)])

        fam = None
        title_used = ""
        for cand, label_src in order:
            if not cand:
                continue
            fam = classify_plot(cand, t_axis)
            if fam is not None:
                title_used = label_src
                break
        if fam is None:
            continue

        # Also check OCR axis title inside raster image if PDF text around raster image was blank
        if pl["source"] == "raster_img" and not title_used:
            title_used = fam

        # Clean unnumbered plot titles using vendor profile rules
        if title_used and not own_cap:
            title_used = _vr.clean_unnumbered_caption(title_used, vendor_profile)

        pl["kind"] = fam
        pl["page"] = page_index + 1
        pl["figure"] = title_used[:96] if title_used else fam
        pl["cond"] = _extract_conditions(f"{t_axis} {own_cap}")
        pl["crop"] = (
            max(0.0, x0 - 58.0),
            max(0.0, y0 - 24.0),
            min(pw, x1 + 32.0),
            min(page.rect.height, y1 + 52.0),
        )
        out.append(pl)
    return out


def _extract_conditions(axis_text: str) -> str:
    hits = re.findall(r"(?:V[DG]S|VDS|ID|IS|f|T[AJC](?:\(Max\))?)\s*=\s*[-+]?[\d.]+\s*(?:V|A|uA|mA|MHz|kHz|°?C)?", axis_text, re.I)
    return "，".join(dict.fromkeys(h.strip() for h in hits)) if hits else "自动提取"


# ---------------------------------------------------------------------------
# 3. Hybrid PDF-text + RapidOCR axis calibration (zero hardcoded devices)
# ---------------------------------------------------------------------------
_SCI_POW_RE = re.compile(r"^10(?:\^([-+]?\d+)|\s*([-+]\d+))$")
_OCR_NEG_POW_RE = re.compile(r"^10\s*[:·•]\s*(\d)$")
_SI_NUM_RE = re.compile(r"^([-+]?(?:\d+(?:\.\d+)?|\.\d+))([KkMmuµnp])$")
_STRICT_NUM_RE = re.compile(r"^[-+]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][-+]?\d+)?$")
_SI_MULT = {"k": 1e3, "K": 1e3, "M": 1e6, "m": 1e-3, "u": 1e-6, "µ": 1e-6, "n": 1e-9, "p": 1e-12}
_SUP_TRANS = str.maketrans({
    "⁰": "^0", "°": "^0", "º": "^0",
    "¹": "^1", "'": "^1", "’": "^1",
    "²": "^2", "³": "^3", "⁴": "^4", "⁵": "^5", "⁶": "^6",
    "⁻": "-", "−": "-", "–": "-", "—": "-",
})


def _parse_tick(tok: str) -> float | None:
    s = tok.strip().translate(_SUP_TRANS).replace(",", "")
    if not s:
        return None
    # Handle OCR misreading "10^-4" as "10:4" or "10 ·6"
    mn = _OCR_NEG_POW_RE.fullmatch(s)
    if mn:
        return float(10 ** (-int(mn.group(1))))
    # Strip stray trailing period on integers (e.g. OCR reading "4." for "4")
    if s.endswith(".") and len(s) >= 2 and s[:-1].lstrip("+-").isdigit():
        s = s[:-1]
    m = _SCI_POW_RE.fullmatch(s)
    if m:
        exp = m.group(1) or m.group(2)
        return float(10 ** int(exp))
    ms = _SI_NUM_RE.fullmatch(s)
    if ms:
        try:
            v = float(ms.group(1)) * _SI_MULT[ms.group(2)]
            return v if math.isfinite(v) else None
        except ValueError:
            return None
    if _STRICT_NUM_RE.fullmatch(s):
        try:
            v = float(s)
            return v if math.isfinite(v) else None
        except ValueError:
            return None
    return None


def _merge_pdf_tick_words(words: list[tuple]) -> list[tuple[float, float, float]]:
    """Extract (cx, cy, val) from PDF words, merging superscript '10' + exp and split '1.0E' + '-03'."""
    if not words:
        return []
    ws = sorted(words, key=lambda w: (round(w[1] / 6.0), w[0]))
    used = [False] * len(ws)
    out: list[tuple[float, float, float]] = []
    for i, w in enumerate(ws):
        if used[i]:
            continue
        txt = str(w[4]).strip().replace("−", "-").replace("–", "-")
        x0, y0, x1, y1 = float(w[0]), float(w[1]), float(w[2]), float(w[3])
        cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
        # Check for superscript exponent attached to "10"
        if txt == "10":
            best_j = -1
            best_d = 999.0
            for j, w2 in enumerate(ws):
                if i == j or used[j]:
                    continue
                t2 = str(w2[4]).strip().replace("−", "-").replace("–", "-")
                if not re.fullmatch(r"[-+]?[0-7]", t2):
                    continue
                dx = float(w2[0]) - x1
                dy = 0.5 * (float(w2[1]) + float(w2[3])) - cy
                h2 = float(w2[3]) - float(w2[1])
                h1 = y1 - y0
                if -2.0 <= dx <= 12.0 and -10.0 <= dy <= 1.5 and (h2 <= h1 * 0.92 or dy < -1.2):
                    d = abs(dx) + abs(dy)
                    if d < best_d:
                        best_d = d
                        best_j = j
            if best_j >= 0:
                used[best_j] = True
                w2 = ws[best_j]
                exp = int(str(w2[4]).strip().replace("−", "-").replace("–", "-"))
                out.append((0.5 * (x0 + float(w2[2])), cy, float(10 ** exp)))
                continue
        # Check for split scientific notation e.g. "1.0E" + "03" or "-03"
        if re.fullmatch(r"[-+]?\d+(?:\.\d+)?[eE]", txt):
            for j, w2 in enumerate(ws):
                if i == j or used[j]:
                    continue
                t2 = str(w2[4]).strip().replace("−", "-").replace("–", "-")
                dx = float(w2[0]) - x1
                dy = abs(0.5 * (float(w2[1]) + float(w2[3])) - cy)
                if -2.0 <= dx <= 10.0 and dy <= 5.0 and re.fullmatch(r"[-+]?\d{1,2}", t2):
                    used[j] = True
                    # Note: some PDFs drop '-' inside "1.0E 03" when '-' is drawn as vector; parse sign if present
                    val = _parse_tick(f"{txt}{t2}")
                    if val is not None:
                        out.append((0.5 * (x0 + float(w2[2])), cy, val))
                    break
            else:
                pass
            continue
        v = _parse_tick(txt)
        if v is not None:
            out.append((cx, cy, v))
    return out


def _fit_ticks_robust(
    anchors: list[tuple[float, float]],
    p_start: float,
    p_end: float,
    invert: bool = False,
    prefer_log: bool = False,
    force_log: bool = False,
) -> tuple[float, float, bool, str] | None:
    """Fit linear or log10 axis from (pos, value) tick anchors with outlier rejection."""
    # Deduplicate close positions
    pts = sorted(anchors, key=lambda t: t[0])
    dedup: list[tuple[float, float]] = []
    for pos, val in pts:
        if dedup and abs(pos - dedup[-1][0]) < 4.0:
            continue
        dedup.append((pos, val))
    if len(dedup) < 2:
        return None

    # Filter out repeated minor log sub-ticks (2, 5) when explicit log decades are present (e.g. Vishay SOA)
    def _is_pow10(v: float) -> bool:
        if v <= 0:
            return False
        lg = math.log10(v)
        return abs(lg - round(lg)) < 0.03

    has_minor_25 = sum(1 for _, v in dedup if abs(v - 2.0) < 1e-6 or abs(v - 5.0) < 1e-6) >= 3
    pow10_pts = [(p, v) for p, v in dedup if _is_pow10(v)]
    if (prefer_log or force_log or has_minor_25) and len(pow10_pts) >= 3 and has_minor_25:
        # Keep only strictly monotonic power-of-10 major ticks, correcting OCR decade slips if uniform spacing holds
        dedup = pow10_pts

    # Enforce monotonicity (increasing for X, decreasing for Y since PDF y goes down)
    def longest_mono(items: list[tuple[float, float]], inc: bool) -> list[tuple[float, float]]:
        n = len(items)
        dp = [1] * n
        prv = [-1] * n
        for i in range(n):
            for j in range(i):
                ok = (items[i][1] > items[j][1]) if inc else (items[i][1] < items[j][1])
                if ok and dp[j] + 1 > dp[i]:
                    dp[i] = dp[j] + 1
                    prv[i] = j
        end = int(np.argmax(dp))
        seq = []
        while end != -1:
            seq.append(items[end])
            end = prv[end]
        return list(reversed(seq))

    mono = longest_mono(dedup, inc=not invert)
    if len(mono) < 2:
        return None

    ps = np.array([a[0] for a in mono], dtype=float)
    vs = np.array([a[1] for a in mono], dtype=float)
    if np.ptp(ps) < 15.0:
        return None

    def lin_fit(x_arr: np.ndarray, y_arr: np.ndarray):
        slope, inter = np.polyfit(x_arr, y_arr, 1)
        rms = float(np.sqrt(np.mean((slope * x_arr + inter - y_arr) ** 2)))
        return slope, inter, rms

    # Check if log10 scale is appropriate and strictly better (also guard against a single leaked '0' from the orthogonal axis!)
    use_log = False
    pos_mask = vs > 0
    if int(np.sum(pos_mask)) >= 3:
        ps_pos, vs_pos = ps[pos_mask], vs[pos_mask]
        ratio = float(np.max(vs_pos)) / float(np.min(vs_pos))
        if force_log or ratio >= (10.0 if prefer_log else 20.0):
            sl_l, in_l, rms_l = lin_fit(ps_pos, np.log10(vs_pos))
            sl_n, in_n, rms_n = lin_fit(ps_pos, vs_pos)
            norm_rms_l = rms_l / max(1e-6, float(np.ptp(np.log10(vs_pos))))
            norm_rms_n = rms_n / max(1e-6, float(np.ptp(vs_pos)))
            # Leave-one-out check for a single OCR-misread decade tick (e.g. Vishay SOA '10' read as '100')
            loo_rms_l = norm_rms_l
            if len(ps_pos) >= 4 and norm_rms_l >= 0.05:
                for di in range(len(ps_pos)):
                    ps_d = np.delete(ps_pos, di)
                    vs_d = np.delete(vs_pos, di)
                    if np.ptp(np.log10(vs_d)) >= 1.5:
                        _, _, r_d = lin_fit(ps_d, np.log10(vs_d))
                        loo_rms_l = min(loo_rms_l, r_d / float(np.ptp(np.log10(vs_d))))
            if (force_log or prefer_log) and min(norm_rms_l, loo_rms_l) < 0.06:
                use_log = True
                ps, vs = ps_pos, vs_pos
            elif min(norm_rms_l, loo_rms_l) < norm_rms_n * (0.85 if prefer_log else 0.55) and min(norm_rms_l, loo_rms_l) < 0.06:
                use_log = True
                ps, vs = ps_pos, vs_pos
    elif (prefer_log or force_log) and int(np.sum(pos_mask)) == 2:
        # Two clean power-of-10 ticks (e.g. 10^0 & 10^1 on Vishay CV/VFSD, or 10 & 1000 on SOA) uniquely define log10 scale
        ps_pos, vs_pos = ps[pos_mask], vs[pos_mask]
        ratio = float(np.max(vs_pos)) / float(np.min(vs_pos))
        is_pow10 = all(_is_pow10(float(v)) for v in vs_pos)
        if ratio >= 9.5 and is_pow10:
            use_log = True
            ps, vs = ps_pos, vs_pos

    y_work = np.log10(vs) if use_log else vs
    # Iteratively drop 1 worst outlier if n >= 4 and normalized RMS > 0.03
    while len(ps) >= 4:
        slope, inter, rms = lin_fit(ps, y_work)
        span = max(1e-6, float(np.ptp(y_work)))
        if rms / span <= 0.025:
            break
        res = np.abs(slope * ps + inter - y_work)
        drop = int(np.argmax(res))
        ps = np.delete(ps, drop)
        y_work = np.delete(y_work, drop)

    slope, inter, rms = lin_fit(ps, y_work)
    v0 = slope * p_start + inter
    v1 = slope * p_end + inter
    if use_log:
        # Snap near-integer log10 endpoints (e.g. 0.0001..1000)
        v0_r = round(v0) if abs(v0 - round(v0)) < 0.08 else v0
        v1_r = round(v1) if abs(v1 - round(v1)) < 0.08 else v1
        out0, out1 = float(10 ** v0_r), float(10 ** v1_r)
    else:
        # Clean floating point near-integers / clean steps
        step = abs(v1 - v0)
        def snap(val: float) -> float:
            if abs(val) < step * 0.015:
                return 0.0
            if abs(val - round(val)) < min(0.02, step * 0.008):
                return float(round(val))
            return float(round(val, 5))
        out0, out1 = snap(v0), snap(v1)

    tag = f"{'log' if use_log else 'lin'}_{len(ps)}ticks_rms{rms:.3g}"
    return (out0, out1, use_log, tag)


def _decode_ocr_pow10_sequence(anchors: list[tuple[float, float]]) -> tuple[list[tuple[float, float]], bool]:
    """Decode flattened superscripts (10^0..10^5 misread as 100..105, even mixed with minor 2/5 sub-ticks) back into powers of 10."""
    if len(anchors) < 2:
        return anchors, False
    vals = [v for _, v in anchors]
    pow10_set = {1e-6, 1e-5, 1e-4, 1e-3, 1e-2, 1e-1, 1.0, 10.0, 100.0, 1000.0, 10000.0}
    minor_set = {2.0, 5.0, 6.0}
    ints = [int(round(v)) for v in vals if abs(v - round(v)) < 1e-6 and 100 <= round(v) <= 106]
    has_non100 = any(k >= 101 for k in ints)
    has_neg_pow10 = sum(1 for v in vals if any(abs(v - p) <= p * 1e-4 for p in (1e-6, 1e-5, 1e-4, 1e-3, 1e-2, 1e-1))) >= 2
    if len(set(ints)) >= 2 or (has_non100 and len(anchors) >= 3) or (100 in ints and has_neg_pow10 and not any(abs(v - 1.0) < 1e-6 or abs(v - 10.0) < 1e-6 for v in vals)):
        all_compatible = all(
            (abs(v - round(v)) < 1e-6 and 100 <= round(v) <= 106)
            or any(abs(v - p) <= p * 1e-4 for p in pow10_set)
            or any(abs(v - m) < 1e-6 for m in minor_set)
            for v in vals
        )
        if all_compatible:
            decoded = []
            for pos, v in anchors:
                if abs(v - round(v)) < 1e-6 and 101 <= round(v) <= 106:
                    decoded.append((pos, float(10 ** (int(round(v)) - 100))))
                elif abs(v - 100.0) < 1e-6 and not any(abs(ov - 1.0) < 1e-6 for _, ov in anchors):
                    # 10^0 misread as 100 when no explicit 1.0 exists
                    decoded.append((pos, 1.0))
                else:
                    decoded.append((pos, v))
            return decoded, True
    return anchors, False


def _ocr_ticks_from_raster(pl: dict[str, Any]) -> tuple[list[tuple[float, float]], list[tuple[float, float]], bool, bool]:
    """Use RapidOCR on X (bottom, then top for 3rd-quadrant) and Y (left, then right) tick strips of a raster image."""
    arr = pl["img_arr"]
    ih, iw, _ = arr.shape
    bx0, by0, bx1, by1 = pl["img_box_px"]
    rx0, ry0, rx1, ry1 = pl["img_rect"]
    ocr = _get_ocr()
    scale = 3.0 if min(iw, ih) < 700 else 2.0

    def _merge_ocr_res(res, scale_f: float, ox: int, oy: int) -> tuple[list[tuple[float, float, float, float, float]], bool]:
        """Merge split OCR '10' + raised superscript exponent tokens, returning (items, has_explicit_pow10)."""
        if not res:
            return [], False
        items = []
        for box, text, conf in res:
            if conf < 0.40:
                continue
            xs = [p[0] / scale_f + ox for p in box]
            ys = [p[1] / scale_f + oy for p in box]
            items.append((min(xs), min(ys), max(xs), max(ys), str(text).strip().replace("−", "-").replace("–", "-")))
        used = [False] * len(items)
        out: list[tuple[float, float, float, float, float]] = []
        has_pow10 = False
        for i, (x0, y0, x1, y1, txt) in enumerate(items):
            if used[i]:
                continue
            cy = 0.5 * (y0 + y1)
            if txt == "10":
                best_j = -1
                best_d = 999.0
                for j, (ax0, ay0, ax1, ay1, t2) in enumerate(items):
                    if i == j or used[j]:
                        continue
                    if not re.fullmatch(r"[-+]?\d", t2):
                        continue
                    dx = ax0 - x1
                    dy = 0.5 * (ay0 + ay1) - cy
                    if -6.0 <= dx <= max(18.0, (x1 - x0) * 1.1) and -(y1 - y0) * 1.1 <= dy <= 3.0:
                        d = abs(dx) + abs(dy)
                        if d < best_d:
                            best_d = d
                            best_j = j
                if best_j >= 0:
                    used[best_j] = True
                    has_pow10 = True
                    ax0, ay0, ax1, ay1, t2 = items[best_j]
                    out.append((x0, min(y0, ay0), ax1, max(y1, ay1), float(10 ** int(t2))))
                    continue
            if _SCI_POW_RE.fullmatch(txt.translate(_SUP_TRANS)) or _OCR_NEG_POW_RE.fullmatch(txt.translate(_SUP_TRANS)):
                has_pow10 = True
            v = _parse_tick(txt)
            if v is not None:
                out.append((x0, y0, x1, y1, v))
        return out, has_pow10

    def scan_x(sy0: int, sy1: int, sx0: int, sx1: int, from_bottom: bool, sc_override: float | None = None) -> tuple[list[tuple[float, float]], bool]:
        if sy1 - sy0 < 6 or sx1 - sx0 < 20:
            return [], False
        sc = sc_override or scale
        crop = cv2.resize(arr[sy0:sy1, sx0:sx1], None, fx=sc, fy=sc, interpolation=cv2.INTER_CUBIC)
        res, _ = ocr(crop)
        pts: list[tuple[float, float]] = []
        merged, p10_a = _merge_ocr_res(res, sc, sx0, sy0)
        for tx0, ty0, tx1, ty1, val in merged:
            cx_px, cy_px = 0.5 * (tx0 + tx1), 0.5 * (ty0 + ty1)
            if from_bottom and (cy_px - by1) > (sy1 - sy0) * 0.82:
                continue
            if (not from_bottom) and (by0 - cy_px) > (sy1 - sy0) * 0.82:
                continue
            pts.append((rx0 + (cx_px / iw) * (rx1 - rx0), val))
        dec, p10_b = _decode_ocr_pow10_sequence(pts)
        return dec, (p10_a or p10_b)

    def scan_y(sy0: int, sy1: int, sx0: int, sx1: int, from_left: bool, sc_override: float | None = None) -> tuple[list[tuple[float, float]], bool]:
        if sy1 - sy0 < 20 or sx1 - sx0 < 6:
            return [], False
        sc = sc_override or scale
        crop = cv2.resize(arr[sy0:sy1, sx0:sx1], None, fx=sc, fy=sc, interpolation=cv2.INTER_CUBIC)
        if sc_override is not None:
            g = cv2.cvtColor(crop, cv2.COLOR_RGB2GRAY)
            _, th = cv2.threshold(g, 190, 255, cv2.THRESH_BINARY)
            crop = cv2.cvtColor(th, cv2.COLOR_GRAY2RGB)
        res, _ = ocr(crop)
        pts: list[tuple[float, float]] = []
        merged, p10_a = _merge_ocr_res(res, sc, sx0, sy0)
        for tx0, ty0, tx1, ty1, val in merged:
            if from_left:
                if bx0 - tx1 > max(44, int(iw * 0.095)):
                    continue
            else:
                if tx0 - bx1 > max(44, int(iw * 0.095)):
                    continue
            cy_px = 0.5 * (ty0 + ty1)
            pts.append((ry0 + (cy_px / ih) * (ry1 - ry0), val))
        dec, p10_b = _decode_ocr_pow10_sequence(pts)
        return dec, (p10_a or p10_b)

    x_anchors, x_p10 = scan_x(by1, min(ih, by1 + max(40, int(ih * 0.11))), max(0, bx0 - 35), min(iw, bx1 + 35), from_bottom=True)
    if len(x_anchors) < 2:
        x_anchors, x_p10 = scan_x(max(0, by0 - max(40, int(ih * 0.11))), by0, max(0, bx0 - 35), min(iw, bx1 + 35), from_bottom=False)

    y_anchors, y_p10 = scan_y(max(0, by0 - 22), min(ih, by1 + 22), max(0, bx0 - max(78, int(iw * 0.15))), bx0, from_left=True)
    if len(y_anchors) < 2:
        y_retry, y_p10_r = scan_y(max(0, by0 - 26), min(ih, by1 + 26), max(0, bx0 - max(84, int(iw * 0.17))), bx0, from_left=True, sc_override=4.0)
        if len(y_retry) > len(y_anchors):
            y_anchors, y_p10 = y_retry, y_p10_r
    if len(y_anchors) < 2:
        y_anchors, y_p10 = scan_y(max(0, by0 - 22), min(ih, by1 + 22), bx1, min(iw, bx1 + max(78, int(iw * 0.15))), from_left=False)

    return x_anchors, y_anchors, x_p10, y_p10


def _ocr_ticks_from_page(page, axis: tuple[float, float, float, float]) -> tuple[list[tuple[float, float]], list[tuple[float, float]], bool, bool]:
    """Universal RapidOCR tick fallback rendered directly from the PDF page (handles outlined fonts & tight raster images)."""
    x0, y0, x1, y1 = axis
    zoom = 3.5
    ocr = _get_ocr()

    def ocr_strip(rect: pdf.Rect, is_x: bool) -> tuple[list[tuple[float, float]], bool]:
        r = rect & page.rect
        if r.width < 8 or r.height < 6:
            return [], False
        pix = page.get_pixmap(matrix=pdf.Matrix(zoom, zoom), clip=r, alpha=False)
        if pix.width < 8 or pix.height < 6:
            return [], False
        arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape((pix.height, pix.width, 3))
        res, _ = ocr(arr)
        pts: list[tuple[float, float]] = []
        p10_a = False
        for box, text, conf in (res or []):
            if _SCI_POW_RE.fullmatch(str(text).strip().translate(_SUP_TRANS)):
                p10_a = True
            val = _parse_tick(text)
            if val is None or conf < 0.45:
                continue
            if is_x:
                cx_pt = r.x0 + float(np.mean([p[0] for p in box])) / zoom
                pts.append((cx_pt, val))
            else:
                cy_pt = r.y0 + float(np.mean([p[1] for p in box])) / zoom
                pts.append((cy_pt, val))
        dec, p10_b = _decode_ocr_pow10_sequence(pts)
        return dec, (p10_a or p10_b)

    x_anc, xp10 = ocr_strip(pdf.Rect(x0 - 14, y1 + 1, x1 + 16, y1 + 18), is_x=True)
    if len(x_anc) < 2:
        x_anc, xp10 = ocr_strip(pdf.Rect(x0 - 14, y0 - 18, x1 + 16, y0 - 1), is_x=True)
    y_anc, yp10 = ocr_strip(pdf.Rect(x0 - 42, y0 - 8, x0 - 1, y1 + 8), is_x=False)
    if len(y_anc) < 2:
        y_anc, yp10 = ocr_strip(pdf.Rect(x1 + 1, y0 - 8, x1 + 42, y1 + 8), is_x=False)
    return x_anc, y_anc, xp10, yp10


def _extract_pdf_tick_spans(page, clip: pdf.Rect, is_x: bool) -> tuple[list[tuple[float, float]], bool]:
    """Extract (pos, val) tick anchors from PDF dict spans, decoding 10^+-k superscripts (including vector-drawn minus gaps)."""
    d = page.get_text("dict", clip=clip)
    spans: list[tuple[float, float, float, float, float, str]] = []
    for b in d.get("blocks", []):
        for ln in b.get("lines", []):
            for sp in ln.get("spans", []):
                txt = str(sp.get("text", "")).strip().translate(_DASH_TRANS)
                if not txt:
                    continue
                x0, y0, x1, y1 = (float(v) for v in sp["bbox"])
                spans.append((x0, y0, x1, y1, float(sp.get("size", 8.0)), txt))
    if not spans:
        return [], False
    spans.sort(key=lambda s: (round(s[1] / 6.0), s[0]))
    used = [False] * len(spans)
    pow10_anchors: list[tuple[float, float, bool]] = []  # (pos, val, inferred_neg)
    for i, (x0, y0, x1, y1, sz, txt) in enumerate(spans):
        if used[i] or txt != "10":
            continue
        best_j = -1
        best_dx = 999.0
        for j, (sx0, sy0, sx1, sy1, ssz, stxt) in enumerate(spans):
            if i == j or used[j]:
                continue
            if not re.fullmatch(r"[-+]?[0-7]", stxt):
                continue
            dx = sx0 - x1
            # Real superscript exponent sits right of '10' with genuinely smaller font (<=0.82x) or raised bottom edge.
            # When dx >= 2.0 (vector minus-sign gap, e.g. Infineon 4.1pt), strictly require smaller superscript font (<=0.82x)
            # so a full-size minor log sub-tick ('2' next to '10' on Vishay IRF540 SOA) is NEVER misread as '10^-2'!
            is_smaller = ssz <= sz * 0.82
            is_raised = sy1 <= y1 - 1.5
            if -1.5 <= dx <= 8.5 and (-6.0 <= sy0 - y0 <= 2.5) and (is_smaller or (dx < 2.0 and is_raised)):
                if abs(dx) < best_dx:
                    best_dx = abs(dx)
                    best_j = j
        if best_j >= 0:
            used[i] = True
            used[best_j] = True
            sx0, sy0, sx1, sy1, _, stxt = spans[best_j]
            dx = sx0 - x1
            inferred_neg = False
            if stxt.startswith(("-", "+")):
                exp = int(stxt)
            else:
                n_exp = int(stxt)
                if n_exp > 0 and dx >= 2.0:
                    exp = -n_exp
                    inferred_neg = True
                else:
                    exp = n_exp
            pos = 0.5 * (x0 + sx1) if is_x else 0.5 * (y0 + y1)
            pow10_anchors.append((pos, float(10 ** exp), inferred_neg))
    if len(pow10_anchors) >= 2:
        # Also include unused plain power-of-10 major ticks (e.g. 0.1, 1, 10 alongside 10^2, 10^3, 10^4 on Vishay IRF540 SOA)
        out_anc: list[tuple[float, float]] = []
        # Guard against a stray inferred-negative pair that creates an impossible >=3 decade jump next to positive 10^k
        pow10_anchors.sort(key=lambda t: t[0])
        for idx_p, (pos, val, inf_neg) in enumerate(pow10_anchors):
            if inf_neg and len(pow10_anchors) >= 3:
                nbrs = [math.log10(pow10_anchors[k][1]) for k in (idx_p - 1, idx_p + 1) if 0 <= k < len(pow10_anchors)]
                if nbrs and min(abs(math.log10(val) - nb) for nb in nbrs) >= 3.0:
                    # Drop the false negative exponent; keep plain '10' at this position instead
                    out_anc.append((pos, 10.0))
                    continue
            out_anc.append((pos, val))
        for i, (x0, y0, x1, y1, sz, txt) in enumerate(spans):
            if used[i]:
                continue
            v = _parse_tick(txt)
            if v is not None and v > 0:
                lg = math.log10(v)
                if abs(lg - round(lg)) < 1e-4:
                    pos = 0.5 * (x0 + x1) if is_x else 0.5 * (y0 + y1)
                    if all(abs(pos - p0) > 6.0 for p0, _ in out_anc):
                        out_anc.append((pos, v))
        return out_anc, True
    return [], False


def calibrate_plot_axes(page, pl: dict[str, Any]) -> dict[str, Any] | None:
    """Calibrate X and Y axes (for raster_img prefer raster OCR ticks first; for vector prefer PDF text then page OCR)."""
    x0, y0, x1, y1 = pl["axis"]
    prefer_log = pl.get("kind") in {"SOA", "ZTH"}

    x_fit = None
    y_fit = None
    src_x = "pdf_text"
    src_y = "pdf_text"

    # For embedded raster plots, the ticks live inside the raster image -> try raster OCR FIRST so page text never pollutes ticks!
    if pl["source"] == "raster_img":
        x_ocr, y_ocr, x_p10, y_p10 = _ocr_ticks_from_raster(pl)
        x_fit = _fit_ticks_robust(x_ocr, x0, x1, invert=False, prefer_log=prefer_log, force_log=x_p10)
        y_fit = _fit_ticks_robust(y_ocr, y1, y0, invert=True, prefer_log=prefer_log, force_log=y_p10)
        if x_fit is not None:
            src_x = "rapidocr"
        if y_fit is not None:
            src_y = "rapidocr"

    if x_fit is None or y_fit is None:
        # Tight left margin on X-clip avoids grabbing the Y-axis '0' tick sitting left of x0 (Nexperia)
        x_clip_bot = pdf.Rect(max(0, x0 - 10), y1 + 0.5, min(page.rect.width, x1 + 14), min(page.rect.height, y1 + 20))
        x_clip_top = pdf.Rect(max(0, x0 - 10), max(0, y0 - 20), min(page.rect.width, x1 + 14), y0 - 0.5)
        y_clip_left = pdf.Rect(max(0, x0 - 46), max(0, y0 - 6), max(0, x0 - 0.5), min(page.rect.height, y1 + 4))
        y_clip_right = pdf.Rect(min(page.rect.width, x1 + 0.5), max(0, y0 - 6), min(page.rect.width, x1 + 46), min(page.rect.height, y1 + 4))

        if x_fit is None:
            x_sp, x_sp_p10 = _extract_pdf_tick_spans(page, x_clip_bot, is_x=True)
            if x_sp_p10:
                x_fit = _fit_ticks_robust(x_sp, x0, x1, invert=False, prefer_log=True, force_log=True)
            if x_fit is None:
                x_raw = _merge_pdf_tick_words(page.get_text("words", clip=pdf.Rect(max(0, x0 - 4), y1 + 0.5, min(page.rect.width, x1 + 14), min(page.rect.height, y1 + 20))))
                x_pdf, x_p10 = _decode_ocr_pow10_sequence([(cx, v) for cx, _, v in x_raw])
                if len(x_pdf) < 2:
                    x_raw2 = _merge_pdf_tick_words(page.get_text("words", clip=x_clip_top))
                    x_pdf, x_p10 = _decode_ocr_pow10_sequence([(cx, v) for cx, _, v in x_raw2])
                x_fit = _fit_ticks_robust(x_pdf, x0, x1, invert=False, prefer_log=prefer_log, force_log=x_p10)
            src_x = "pdf_text"
        if y_fit is None:
            y_sp, y_sp_p10 = _extract_pdf_tick_spans(page, y_clip_left, is_x=False)
            if y_sp_p10:
                y_fit = _fit_ticks_robust(y_sp, y1, y0, invert=True, prefer_log=True, force_log=True)
            if y_fit is None:
                y_raw = _merge_pdf_tick_words(page.get_text("words", clip=y_clip_left))
                y_pdf, y_p10 = _decode_ocr_pow10_sequence([(cy, v) for _, cy, v in y_raw])
                if len(y_pdf) < 2:
                    y_raw2 = _merge_pdf_tick_words(page.get_text("words", clip=y_clip_right))
                    y_pdf, y_p10 = _decode_ocr_pow10_sequence([(cy, v) for _, cy, v in y_raw2])
                y_fit = _fit_ticks_robust(y_pdf, y1, y0, invert=True, prefer_log=prefer_log, force_log=y_p10)
            src_y = "pdf_text"

    # Universal page-render OCR fallback (for outlined-font vector ticks like WeEn or edge-cropped raster plots)
    if x_fit is None or y_fit is None:
        x_pocr, y_pocr, x_p10, y_p10 = _ocr_ticks_from_page(page, pl["axis"])
        if x_fit is None:
            x_fit = _fit_ticks_robust(x_pocr, x0, x1, invert=False, prefer_log=prefer_log, force_log=x_p10)
            src_x = "page_ocr"
        if y_fit is None:
            y_fit = _fit_ticks_robust(y_pocr, y1, y0, invert=True, prefer_log=prefer_log, force_log=y_p10)
            src_y = "page_ocr"

    if x_fit is None or y_fit is None:
        return None

    return {
        "range": [x_fit[0], x_fit[1], y_fit[0], y_fit[1]],
        "logx": x_fit[2],
        "logy": y_fit[2],
        "x_status": f"{src_x}:{x_fit[3]}",
        "y_status": f"{src_y}:{y_fit[3]}",
    }


# ---------------------------------------------------------------------------
# 4. Vector extraction + Color-channel-separated raster tracing
# ---------------------------------------------------------------------------
def _flatten_drawing(items) -> list[tuple[float, float] | None]:
    pts: list[tuple[float, float] | None] = []
    for it in items:
        op = it[0]
        if op == "l":
            a = (float(it[1].x), float(it[1].y))
            b = (float(it[2].x), float(it[2].y))
            if pts and pts[-1] != a:
                pts.append(None)
            if not pts or pts[-1] != a:
                pts.append(a)
            pts.append(b)
        elif op == "c":
            a = (float(it[1].x), float(it[1].y))
            b = (float(it[2].x), float(it[2].y))
            c = (float(it[3].x), float(it[3].y))
            d = (float(it[4].x), float(it[4].y))
            if pts and pts[-1] != a:
                pts.append(None)
            if not pts or pts[-1] != a:
                pts.append(a)
            for i in range(1, 17):
                t = i / 16.0
                u = 1.0 - t
                pts.append((
                    u**3 * a[0] + 3 * u * u * t * b[0] + 3 * u * t * t * c[0] + t**3 * d[0],
                    u**3 * a[1] + 3 * u * u * t * b[1] + 3 * u * t * t * c[1] + t**3 * d[1],
                ))
    return pts


def _rdp_simplify(pts: list[tuple[float, float]], eps: float = 0.35) -> list[tuple[float, float]]:
    """Iterative Ramer-Douglas-Peucker simplification that collapses dense micro-segments while preserving exact corners."""
    n = len(pts)
    if n <= 2:
        return list(pts)
    keep = [False] * n
    keep[0] = True
    keep[-1] = True
    stack: list[tuple[int, int]] = [(0, n - 1)]
    eps2 = eps * eps
    while stack:
        lo, hi = stack.pop()
        if hi <= lo + 1:
            continue
        ax, ay = pts[lo]
        bx, by = pts[hi]
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        best_i = -1
        best_d2 = -1.0
        for i in range(lo + 1, hi):
            px, py = pts[i]
            if l2 < 1e-12:
                d2 = (px - ax) ** 2 + (py - ay) ** 2
            else:
                t = ((px - ax) * dx + (py - ay) * dy) / l2
                qx = ax + t * dx
                qy = ay + t * dy
                d2 = (px - qx) ** 2 + (py - qy) ** 2
            if d2 > best_d2:
                best_d2 = d2
                best_i = i
        if best_i > lo and best_d2 > eps2:
            keep[best_i] = True
            stack.append((lo, best_i))
            stack.append((best_i, hi))
    return [pts[i] for i in range(n) if keep[i]]


def _prechain_consecutive_solid_subpaths(
    stream: list[tuple[tuple[float, float, float], float, bool, list[tuple[float, float]]]],
    tol: float = 0.85,
) -> list[tuple[tuple[float, float, float], float, bool, list[tuple[float, float]]]]:
    """Stitch consecutive endpoint-touching solid PDF micro-segments of identical (rgb, lw) back into continuous polylines.

    Handles PDF generators (e.g. Infineon CoolMOS P7) that emit each curve/SOA branch as hundreds of individual
    2-point strokes with occasional reversed segment orientation, without gluing separate curves at shared origins.
    """
    def _is_hairpin(c_prev: tuple[float, float], c_end: tuple[float, float], nxt: tuple[float, float]) -> bool:
        vx1, vy1 = c_end[0] - c_prev[0], c_end[1] - c_prev[1]
        vx2, vy2 = nxt[0] - c_end[0], nxt[1] - c_end[1]
        l1 = math.hypot(vx1, vy1)
        l2 = math.hypot(vx2, vy2)
        if l1 >= 4.0 and l2 >= 4.0 and (vx1 * vx2 + vy1 * vy2) / (l1 * l2) < -0.96:
            return True
        return False

    chains: list[list[Any]] = []  # [rgb, lw, is_solid, pts, n_drw]
    for rgb, lw, is_solid, pts in stream:
        if len(pts) < 2:
            continue
        merged = False
        if is_solid and chains:
            lc = chains[-1]
            if lc[2] and lc[0] == rgb and lc[1] == lw:
                cpts: list[tuple[float, float]] = lc[3]
                p0, p1 = pts[0], pts[-1]
                c0, c1 = cpts[0], cpts[-1]
                if math.hypot(c1[0] - p0[0], c1[1] - p0[1]) <= tol:
                    if not (len(cpts) >= 2 and _is_hairpin(cpts[-2], c1, pts[1])):
                        cpts.extend(pts[1:])
                        lc[4] += 1
                        merged = True
                elif math.hypot(c1[0] - p1[0], c1[1] - p1[1]) <= tol:
                    rev = list(reversed(pts))
                    if not (len(cpts) >= 2 and _is_hairpin(cpts[-2], c1, rev[1])):
                        cpts.extend(rev[1:])
                        lc[4] += 1
                        merged = True
                elif lc[4] == 1 and len(cpts) == 2:
                    # Only flip the initial 2-point segment when its draw orientation happened to be reversed
                    if math.hypot(c0[0] - p0[0], c0[1] - p0[1]) <= tol and not _is_hairpin(c1, c0, pts[1]):
                        cpts.reverse()
                        cpts.extend(pts[1:])
                        lc[4] += 1
                        merged = True
                    elif math.hypot(c0[0] - p1[0], c0[1] - p1[1]) <= tol:
                        rev = list(reversed(pts))
                        if not _is_hairpin(c1, c0, rev[1]):
                            cpts.reverse()
                            cpts.extend(rev[1:])
                            lc[4] += 1
                            merged = True
        if not merged:
            chains.append([rgb, lw, is_solid, list(pts), 1])
    return [(c[0], c[1], c[2], c[3]) for c in chains]


def _resample_ordered_polyline(
    pts: list[tuple[float, float]],
    eps: float = 0.25,
    max_step: float = 6.5,
    max_pts: int = 120,
) -> list[tuple[float, float]]:
    """Arc-length/RDP resampling for already-ordered vector stroke polylines.

    Unlike X-median binning (_bin_pts), preserves sharp elbows and steep/vertical walls
    (e.g. RONID saturation cliffs, low-VDS Coss/Crss drops, body-diode knees) with sub-pixel accuracy.
    """
    if len(pts) < 2:
        return list(pts)
    work = list(pts)
    # Orient left-to-right when predominantly horizontal; bottom-to-top if pure vertical
    if work[0][0] > work[-1][0] + 0.5:
        work.reverse()
    simp = _rdp_simplify(work, eps=eps)
    if len(simp) < 2:
        simp = [work[0], work[-1]]
    total_len = sum(math.hypot(simp[k + 1][0] - simp[k][0], simp[k + 1][1] - simp[k][1]) for k in range(len(simp) - 1))
    eff_step = max(max_step, total_len / max(10, max_pts - len(simp))) if total_len > 0 else max_step
    out: list[tuple[float, float]] = [simp[0]]
    for k in range(len(simp) - 1):
        a, b = simp[k], simp[k + 1]
        seg_l = math.hypot(b[0] - a[0], b[1] - a[1])
        if seg_l < 1e-4:
            continue
        n_sub = max(1, int(math.ceil(seg_l / eff_step)))
        for ti in range(1, n_sub + 1):
            f = ti / n_sub
            out.append((a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1])))
    return out


def _extract_vector_series(page, axis: tuple[float, float, float, float], kind: str = "") -> list[dict[str, Any]]:
    """Extract visible vector curves respecting PDF clip stacks, filtering packed grid fills, and centering filled-stroke polygons."""
    x0, y0, x1, y1 = axis
    w, h = x1 - x0, y1 - y0
    plot_rect = pdf.Rect(x0, y0, x1, y1)

    # Render a lightweight 2x ink mask once to verify that filled/clipped curve points are genuinely visible (not masked/white)
    vz = 2.0
    vpix = page.get_pixmap(matrix=pdf.Matrix(vz, vz), clip=plot_rect, alpha=False)
    varr = np.frombuffer(vpix.samples, dtype=np.uint8).reshape((vpix.height, vpix.width, 3))
    vh, vw, _ = varr.shape
    v_ink = varr.min(axis=2) < 155  # captures black & chromatic curves while ignoring pure white & light-gray grid background

    def _is_visible_curve(pts: list[tuple[float, float]]) -> bool:
        if not pts:
            return False
        step = max(1, len(pts) // 24)
        sample = pts[::step]
        hits = 0
        for px, py in sample:
            ix = int(round((px - x0) * vz))
            iy = int(round((py - y0) * vz))
            if 0 <= ix < vw and 0 <= iy < vh:
                if v_ink[max(0, iy - 2):min(vh, iy + 3), max(0, ix - 2):min(vw, ix + 3)].any():
                    hits += 1
        return (hits / len(sample)) >= 0.50

    def _bin_pts(pts: list[tuple[float, float]], bin_scale: float = 2.5, smooth_filled: bool = False) -> list[tuple[float, float]]:
        bins: dict[int, list[float]] = {}
        for px, py in pts:
            bx = int(round(px * bin_scale))
            bins.setdefault(bx, []).append(py)
        ordered = sorted((bx / bin_scale, float(np.median(ys))) for bx, ys in bins.items())
        if smooth_filled and len(ordered) >= 16:
            # Remove ±1pt upper/lower polygon-edge sawtooth on densely sampled curves while keeping sparse piecewise knees (e.g. SOA) exact
            ys_raw = [p[1] for p in ordered]
            ys_sm = [ys_raw[0]] + [float(np.median(ys_raw[i - 1:i + 2])) for i in range(1, len(ys_raw) - 1)] + [ys_raw[-1]]
            ordered = [(ordered[i][0], ys_sm[i]) for i in range(len(ordered))]
        return ordered

    # Walk extended drawings with exact PDF clipping-path stack (eliminates invisible clipped overflow tails from neighboring charts!)
    drawings = page.get_drawings(extended=True)
    clip_stack: dict[int, pdf.Rect] = {}

    individual: list[tuple[tuple[float, float, float], list[tuple[float, float]]]] = []
    fragments_by_color: dict[tuple[float, float, float], list[tuple[float, float]]] = {}
    # Sequential dash-chain collector: keyed by (rgb, rounded_lw) to stitch dashed/dotted vector curves in PDF draw order
    dash_chains: dict[tuple[tuple[float, float, float], float], list[list[tuple[float, float]]]] = {}

    # Also join endpoint-touching vector stroke pieces of same (rgb, lw) that PDF exporters split into separate drawings
    # (e.g. Alkaid Rnorm split across temperature intervals, Oriental IDVG split into steep + flat segments)
    touching_pieces: dict[tuple[tuple[float, float, float], float], list[list[tuple[float, float]]]] = {}
    # Pre-chain stream for stroked paths: stitches consecutive micro-segments (e.g. CoolMOS P7 500x 2-pt strokes) BEFORE short-segment/border filters
    stroke_stream: list[tuple[tuple[float, float, float], float, bool, list[tuple[float, float]]]] = []

    for d in drawings:
        dtype = d.get("type")
        lvl = int(d.get("level", 0))
        if dtype == "clip":
            # Prune deeper clip levels and record current level's scissor rect
            for k in [k for k in clip_stack if k >= lvl]:
                del clip_stack[k]
            sc = d.get("scissor")
            if sc is not None and not sc.is_empty and not sc.is_infinite:
                clip_stack[lvl] = pdf.Rect(sc)
            continue
        if dtype not in {"s", "fs", "f"}:
            continue

        # Intersect active PDF clip stack strictly below current drawing's level
        active_clip: pdf.Rect | None = None
        for k, sc in clip_stack.items():
            if k < lvl:
                active_clip = sc if active_clip is None else (active_clip & sc)

        col = d.get("color") if dtype in {"s", "fs"} else d.get("fill")
        if col is None:
            col = d.get("fill") or d.get("color")
        if col is None:
            continue
        rgb = tuple(round(float(c), 2) for c in col[:3])
        # Reject white or light grid gray
        if min(rgb) > 0.45 and max(rgb) - min(rgb) < 0.08:
            continue

        r = pdf.Rect(d["rect"])
        if active_clip is not None:
            # Guard 0-width/0-height pure horizontal/vertical lines (PyMuPDF marks 0-area Rect as is_empty!)
            if r.x1 < active_clip.x0 - 0.5 or r.x0 > active_clip.x1 + 0.5 or r.y1 < active_clip.y0 - 0.5 or r.y0 > active_clip.y1 + 0.5:
                continue
            r = pdf.Rect(
                max(r.x0, active_clip.x0),
                max(r.y0, active_clip.y0),
                min(r.x1, active_clip.x1),
                min(r.y1, active_clip.y1),
            )
        if r.x1 < x0 + 0.5 or r.x0 > x1 - 0.5 or r.y1 < y0 + 0.5 or r.y0 > y1 - 0.5:
            continue

        items = d.get("items", [])
        # Filled-polygon curves (e.g. Word/WPS exports) always have many polygon edges; skip simple filled rectangles/grid bars
        if dtype == "f" and len(items) < 8:
            continue

        # Effective clipping bounds for curve vertices: exact plot box intersected with active PDF clip
        vx0, vy0, vx1, vy1 = x0, y0, x1, y1
        if active_clip is not None:
            vx0 = max(vx0, active_clip.x0)
            vy0 = max(vy0, active_clip.y0)
            vx1 = min(vx1, active_clip.x1)
            vy1 = min(vy1, active_clip.y1)
        if vx1 <= vx0 + 1.0 or vy1 <= vy0 + 1.0:
            continue
        clip_box = (vx0 - 0.5, vy0 - 0.5, vx1 + 0.5, vy1 + 0.5)

        pts_raw = _flatten_drawing(items)
        # Split into contiguous subpaths on None breaks, using exact segment-to-box clipping so boundary endpoints (e.g. -50C) are preserved!
        raw_subpaths: list[list[tuple[float, float]]] = []
        cur: list[tuple[float, float]] = []
        for p in pts_raw:
            if p is None:
                if cur:
                    raw_subpaths.append(cur)
                    cur = []
            else:
                cur.append(p)
        if cur:
            raw_subpaths.append(cur)

        subpaths: list[list[tuple[float, float]]] = []
        for rsp in raw_subpaths:
            if len(rsp) < 2:
                continue
            if dtype == "f":
                # Keep upper & lower outline edges of a filled-stroke polygon together so _bin_pts collapses them to one centerline!
                fpts: list[tuple[float, float]] = []
                for k in range(len(rsp) - 1):
                    clipped = _clip_segment(rsp[k], rsp[k + 1], clip_box)
                    if clipped is not None:
                        fpts.append(clipped[0])
                        fpts.append(clipped[1])
                if len(fpts) >= 4:
                    subpaths.append(fpts)
                continue
            chain: list[tuple[float, float]] = []
            for k in range(len(rsp) - 1):
                clipped = _clip_segment(rsp[k], rsp[k + 1], clip_box)
                if clipped is None:
                    if len(chain) >= 2:
                        subpaths.append(chain)
                    chain = []
                    continue
                ca, cb = clipped
                if not chain:
                    chain = [ca, cb]
                elif math.hypot(ca[0] - chain[-1][0], ca[1] - chain[-1][1]) <= 1.2:
                    chain.append(cb)
                else:
                    if len(chain) >= 2:
                        subpaths.append(chain)
                    chain = [ca, cb]
            if len(chain) >= 2:
                subpaths.append(chain)

        # For filled paths (dtype == "f"), drop pure horizontal/vertical gridline bars BEFORE any grouping
        # (prevents packed vertical/horizontal major gridlines in one drawing from joining into a zigzag sawtooth!)
        if dtype == "f":
            non_hv = []
            for sp in subpaths:
                if len(sp) < 4:
                    continue
                sxs = [p[0] for p in sp]
                sys_ = [p[1] for p in sp]
                if (max(sxs) - min(sxs)) < 2.5 or (max(sys_) - min(sys_)) < 2.5:
                    continue
                non_hv.append(sp)
            if not non_hv:
                continue
            subpaths = non_hv

        lw_key = round(float(d.get("width") or 0.0), 1)
        is_solid_stroke = (not d.get("dashes")) or str(d.get("dashes")).strip().startswith("[]")
        if dtype in {"s", "fs"}:
            for inside in subpaths:
                if len(inside) < 2:
                    continue
                xs = [p[0] for p in inside]
                ys = [p[1] for p in inside]
                bw, bh = max(xs) - min(xs), max(ys) - min(ys)
                # Reject outer plot border walls before pre-chaining so curves touching x0/y1 never fuse onto axis borders
                if bw > w * 0.94 and bh < 2.0 and min(abs(ys[0] - y0), abs(ys[0] - y1)) < 2.0:
                    continue
                if bh > h * 0.94 and bw < 2.0 and min(abs(xs[0] - x0), abs(xs[0] - x1)) < 2.0:
                    continue
                if bw > w * 0.94 and bh > h * 0.94 and len(inside) <= 18:
                    continue
                stroke_stream.append((rgb, lw_key, is_solid_stroke, inside))
            continue

        # Filled curves (dtype == "f") continue through the existing polygon path
        for inside in subpaths:
            if len(inside) < 2:
                continue
            xs = [p[0] for p in inside]
            ys = [p[1] for p in inside]
            bw, bh = max(xs) - min(xs), max(ys) - min(ys)
            if bw > w * 0.90 and bh < 2.2 and (len(inside) <= 8 or min(abs(ys[0] - y0), abs(ys[0] - y1)) < 2.0):
                continue
            if bh > h * 0.90 and bw < 2.2:
                continue
            if bw > w * 0.94 and bh > h * 0.94 and len(inside) <= 18:
                continue
            # Reject outer plot frame drawn as a filled closed contour (points concentrated along box edges)
            if bw > w * 0.92 and bh > h * 0.85:
                on_border = sum(1 for px, py in inside if min(abs(px - x0), abs(px - x1), abs(py - y0), abs(py - y1)) < 2.5)
                if on_border / len(inside) > 0.72:
                    continue
            seg_diag = math.hypot(bw, bh)
            if seg_diag < 16.0:
                continue
            is_oblique_line = (len(inside) >= 2 and bw >= w * 0.16 and bh >= 2.5)
            if ((bw >= w * 0.14 or bh >= h * 0.22) and len(inside) >= 4) or is_oblique_line:
                ordered = _bin_pts(inside, bin_scale=0.85, smooth_filled=True)
                if len(ordered) >= 4 and _is_visible_curve(ordered):
                    individual.append((rgb, ordered))
            else:
                fragments_by_color.setdefault(rgb, []).extend(inside)

    # Pre-chain consecutive endpoint-touching solid micro-segments (restores CoolMOS P7 2-pt curve streams before short/border filters)
    prechained_strokes = _prechain_consecutive_solid_subpaths(stroke_stream, tol=0.85)
    for rgb, lw_key, is_solid_stroke, inside in prechained_strokes:
        if len(inside) < 2:
            continue
        xs = [p[0] for p in inside]
        ys = [p[1] for p in inside]
        bw, bh = max(xs) - min(xs), max(ys) - min(ys)
        # Reject straight horizontal grid lines (<=8 vertices or hugging top/bottom border); preserve dense multi-vertex flat curves (e.g. flat Ciss / RONID)
        if bw > w * 0.90 and bh < 2.2 and (len(inside) <= 8 or min(abs(ys[0] - y0), abs(ys[0] - y1)) < 2.0):
            continue
        if bh > h * 0.90 and bw < 2.2:
            continue
        if bw > w * 0.94 and bh > h * 0.94 and len(inside) <= 18:
            continue
        # Reject small rectangular/Manhattan inset schematic waveforms (e.g. ZTH square-wave duty-cycle inset: few long axis-aligned steps)
        if bw < w * 0.32 and bh < h * 0.32 and 5 <= len(inside) <= 24:
            n_seg = len(inside) - 1
            hv_seg = sum(
                1 for k in range(n_seg)
                if max(abs(inside[k + 1][0] - inside[k][0]), abs(inside[k + 1][1] - inside[k][1])) >= 3.0
                and min(abs(inside[k + 1][0] - inside[k][0]), abs(inside[k + 1][1] - inside[k][1])) < 0.25
            )
            if hv_seg / max(1, n_seg) >= 0.85:
                continue

        seg_diag = math.hypot(bw, bh)
        if seg_diag < 16.0:
            # Simplify collinear micro-segments first so a straight 8pt dash built from 12x 0.7pt strokes collapses to 2 vertices and enters dash_chains!
            inside_simp = _rdp_simplify(inside, eps=0.20) if len(inside) > 2 else inside
            # Preserve smooth genuinely curved multi-vertex segments (e.g. curved high-VDS tail) for endpoint-touching merge
            if len(inside_simp) >= 5 and seg_diag >= 3.0:
                touching_pieces.setdefault((rgb, lw_key), []).append(inside)
                continue
            # Preserve short solid (non-dashed) corner bridges whose endpoint exactly touches an existing stroke piece (e.g. Infineon Qg plateau-to-rise corner!)
            if is_solid_stroke and len(inside) >= 2 and seg_diag >= 2.0:
                tp_list = touching_pieces.get((rgb, lw_key))
                if tp_list:
                    a0, a1 = inside[0], inside[-1]
                    if any(
                        min(
                            math.hypot(a0[0] - p[0][0], a0[1] - p[0][1]),
                            math.hypot(a0[0] - p[-1][0], a0[1] - p[-1][1]),
                            math.hypot(a1[0] - p[0][0], a1[1] - p[0][1]),
                            math.hypot(a1[0] - p[-1][0], a1[1] - p[-1][1]),
                        ) <= 1.5
                        for p in tp_list[-24:]
                    ):
                        tp_list.append(inside)
                        continue
            # Collect interior short stroke dashes (not tiny axis-aligned border tick marks) for sequential dash-curve stitching
            if len(inside_simp) <= 8:
                mx = 0.5 * (min(xs) + max(xs))
                my = 0.5 * (min(ys) + max(ys))
                near_border = (min(abs(mx - x0), abs(mx - x1), abs(my - y0), abs(my - y1)) < 2.2)
                is_border_tick = near_border and (bw < 1.2 or bh < 1.2) and seg_diag < 5.5
                if not is_border_tick:
                    p0, p1 = inside_simp[0], inside_simp[-1]
                    ckey = (rgb, lw_key)
                    chains = dash_chains.setdefault(ckey, [])
                    appended = False
                    max_gap = max(16.0, min(w, h) * 0.085)
                    # Match closest endpoint to the most recently updated compatible chain (supports horizontal, oblique, AND steep vertical dashed curves!)
                    best_ch = None
                    best_gap = max_gap + 1.0
                    best_pair = (p0, p1)
                    for ch in reversed(chains[-6:]):
                        last_p = ch[-1]
                        g0 = math.hypot(p0[0] - last_p[0], p0[1] - last_p[1])
                        g1 = math.hypot(p1[0] - last_p[0], p1[1] - last_p[1])
                        if g0 <= g1:
                            p_near, p_far, gap = p0, p1, g0
                        else:
                            p_near, p_far, gap = p1, p0, g1
                        if gap > max_gap or gap >= best_gap:
                            continue
                        # Prevent sudden backward U-turn or sideways jump across curves when chain direction is established
                        if len(ch) >= 2:
                            pvx, pvy = ch[-1][0] - ch[-2][0], ch[-1][1] - ch[-2][1]
                            pl = math.hypot(pvx, pvy)
                            if pl > 0.5:
                                # Check gap vector and new dash direction against previous step vector
                                gvx, gvy = p_near[0] - last_p[0], p_near[1] - last_p[1]
                                gl = math.hypot(gvx, gvy)
                                if gl > 0.5 and (pvx * gvx + pvy * gvy) / (pl * gl) < 0.25:
                                    continue
                                dvx, dvy = p_far[0] - p_near[0], p_far[1] - p_near[1]
                                dl = math.hypot(dvx, dvy)
                                if dl > 0.5 and (pvx * dvx + pvy * dvy) / (pl * dl) < 0.25:
                                    continue
                        best_ch = ch
                        best_gap = gap
                        best_pair = (p_near, p_far)
                    if best_ch is not None:
                        p_near, p_far = best_pair
                        best_ch.append(p_near)
                        if math.hypot(p_far[0] - p_near[0], p_far[1] - p_near[1]) > 0.2:
                            best_ch.append(p_far)
                        appended = True
                    if not appended:
                        p_start, p_end = (p0, p1) if (p0[0] < p1[0] - 0.3 or (abs(p0[0] - p1[0]) <= 0.3 and p0[1] >= p1[1])) else (p1, p0)
                        chains.append([p_start] + ([p_end] if math.hypot(p_end[0] - p_start[0], p_end[1] - p_start[1]) > 0.2 else []))
            continue

        # Long standalone curve polyline -> collect for exact endpoint-touching merge before binning
        touching_pieces.setdefault((rgb, lw_key), []).append(inside)

    # Merge exact endpoint-touching stroke polylines of identical (rgb, lw) ONLY when their X spans are non-overlapping
    # Also absorb exact-endpoint-touching chains from dash_chains (e.g. Infineon OptiMOS 5 curves split across 16pt length threshold or short Qg corner bridges!)
    for ckey, plist in touching_pieces.items():
        if ckey in dash_chains:
            kept_dch: list[list[tuple[float, float]]] = []
            # Build endpoint pool of touching_pieces for O(1)-ish exact endpoint check
            tp_ends = [(p[0], p[-1]) for p in plist if len(p) >= 2]
            for dch in dash_chains[ckey]:
                if len(dch) >= 2:
                    d0, d1 = dch[0], dch[-1]
                    touches_tp = any(
                        min(
                            math.hypot(d0[0] - t0[0], d0[1] - t0[1]),
                            math.hypot(d0[0] - t1[0], d0[1] - t1[1]),
                            math.hypot(d1[0] - t0[0], d1[1] - t0[1]),
                            math.hypot(d1[0] - t1[0], d1[1] - t1[1]),
                        ) <= 1.5
                        for t0, t1 in tp_ends
                    )
                    if touches_tp:
                        plist.append(dch)
                        tp_ends.append((d0, d1))
                        continue
                kept_dch.append(dch)
            dash_chains[ckey] = kept_dch

    for (rgb, _lw), plist in touching_pieces.items():
        merged_polys: list[list[tuple[float, float]]] = []
        bounds: list[list[float]] = []  # cached [x0, x1] per polyline (avoids O(N^2 * P) min/max rescans)
        for poly in plist:
            if len(poly) < 2:
                continue
            # Orient left-to-right when predominantly horizontal
            if poly[0][0] > poly[-1][0]:
                poly = list(reversed(poly))
            xs_p = [p[0] for p in poly]
            merged_polys.append(list(poly))
            bounds.append([min(xs_p), max(xs_p)])
        # Convergent exact-endpoint merge pass (joins [A] + [short bridge] + [B] regardless of PDF draw order!)
        changed_mp = True
        passes = 0
        while changed_mp and len(merged_polys) >= 2 and passes < 32:
            changed_mp = False
            passes += 1
            i = 0
            while i < len(merged_polys):
                mp = merged_polys[i]
                mx0, mx1 = bounds[i]
                j = i + 1
                while j < len(merged_polys):
                    other = merged_polys[j]
                    ox0, ox1 = bounds[j]
                    if (min(mx1, ox1) - max(mx0, ox0)) <= 2.5:
                        if math.hypot(mp[-1][0] - other[0][0], mp[-1][1] - other[0][1]) <= 1.5:
                            mp.extend(other[1:])
                            mx0, mx1 = min(mx0, ox0), max(mx1, ox1)
                            bounds[i] = [mx0, mx1]
                            merged_polys.pop(j)
                            bounds.pop(j)
                            changed_mp = True
                            continue
                        if math.hypot(mp[0][0] - other[-1][0], mp[0][1] - other[-1][1]) <= 1.5:
                            mp[:0] = other[:-1]
                            mx0, mx1 = min(mx0, ox0), max(mx1, ox1)
                            bounds[i] = [mx0, mx1]
                            merged_polys.pop(j)
                            bounds.pop(j)
                            changed_mp = True
                            continue
                    j += 1
                i += 1
        for mp in merged_polys:
            xs = [p[0] for p in mp]
            ys = [p[1] for p in mp]
            bw, bh = max(xs) - min(xs), max(ys) - min(ys)
            is_oblique = (len(mp) >= 2 and bw >= w * 0.16 and bh >= 2.5)
            if not (((bw >= w * 0.14 or bh >= h * 0.22) and len(mp) >= 4) or is_oblique):
                fragments_by_color.setdefault(rgb, []).extend(mp)
                continue
            # Reject short straight 2-3 vertex annotation callout / pointer arrows on naturally curved families
            # (e.g. onsemi NVB260N65S3 Fig. 3/5 and Infineon IPB600N25N3G Fig. 12 temperature label pointers)
            p_left, p_right = (mp[0], mp[-1]) if mp[0][0] <= mp[-1][0] else (mp[-1], mp[0])
            if kind in {"IDVG_TEMP", "IDVDVG", "VFSD_TEMP", "CV", "Qg", "ZTH", "LEAKAGE", "GFS"}:
                if len(mp) <= 3 and bw < w * 0.36 and bh < h * 0.36:
                    continue
                if kind in {"IDVG_TEMP", "VFSD_TEMP"} and (p_right[1] - p_left[1]) > max(2.5, h * 0.02) and bw < w * 0.55:
                    # Physically impossible for ID(VGS) or IS(VSD) to decrease monotonically as voltage rises (in increasing-X order)
                    continue
            if kind == "ZTH":
                # Reject ZTH callout leader lines (e.g. Infineon 0.5..single-pulse label pointers):
                # 1) Zth(tp) is physically non-decreasing with tp -> in PDF coords (y down), y cannot rise from left to right
                # 2) Short straight 2-vertex / collinear leader segments (even upward-sloping) are label pointers, not Zth curves
                dy_net = p_right[1] - p_left[1]
                if dy_net > max(2.5, h * 0.018):
                    continue
                if len(mp) <= 3 and bw < w * 0.45 and bh >= 3.0:
                    continue
            ordered = _resample_ordered_polyline(mp, eps=0.25, max_step=6.5, max_pts=120)
            if len(ordered) >= 4:
                individual.append((rgb, ordered))

    # Promote stitched sequential dash-chains into complete curves (recovers dashed/dotted ZTH, VFSD 125C & multi-curve plots!)
    for (rgb, _lw), chains in dash_chains.items():
        for ch in chains:
            if len(ch) < 6:
                continue
            xs = [p[0] for p in ch]
            ys = [p[1] for p in ch]
            bw, bh = max(xs) - min(xs), max(ys) - min(ys)
            # Require substantial curve span (excludes legend sample dashes which are < 15% width)
            if bw < w * 0.22 and bh < h * 0.22:
                continue
            # Exclude pure horizontal/vertical dashed gridlines spanning nearly the whole axis
            if (bw > w * 0.85 and bh < 2.2) or (bh > h * 0.85 and bw < 2.2):
                continue
            ordered = _resample_ordered_polyline(ch, eps=0.30, max_step=6.5, max_pts=120)
            if len(ordered) >= 6:
                individual.append((rgb, ordered))

    # Convert accumulated dashed-curve fragments into series (only when chromatic or no individual curves captured)
    for rgb, pts in fragments_by_color.items():
        is_achrom = (max(rgb) - min(rgb) < 0.12)
        if is_achrom and individual:
            continue
        ordered = _bin_pts(pts)
        if len(ordered) >= 6:
            xs = [p[0] for p in ordered]
            ys = [p[1] for p in ordered]
            if (max(xs) - min(xs) >= w * 0.15 or max(ys) - min(ys) >= h * 0.18) and _is_visible_curve(ordered):
                individual.append((rgb, ordered))

    # Pointwise geometry-aware deduplication (preserves converging curves & distinct steep vertical walls!)
    def _curves_duplicate(pts_a: list[tuple[float, float]], pts_b: list[tuple[float, float]]) -> bool:
        xa0, xa1 = min(p[0] for p in pts_a), max(p[0] for p in pts_a)
        xb0, xb1 = min(p[0] for p in pts_b), max(p[0] for p in pts_b)
        ya0, ya1 = min(p[1] for p in pts_a), max(p[1] for p in pts_a)
        yb0, yb1 = min(p[1] for p in pts_b), max(p[1] for p in pts_b)
        if abs((ya1 - ya0) - (yb1 - yb0)) > max(8.0, 0.15 * max(ya1 - ya0, yb1 - yb0, 1.0)):
            return False
        ov0, ov1 = max(xa0, xb0), min(xa1, xb1)
        min_span = max(1e-6, min(xa1 - xa0, xb1 - xb0))
        if (ov1 - ov0) < 0.80 * min_span:
            return False
        # Sort by X for safe np.interp even if endpoints have vertical segments
        sa = sorted(pts_a, key=lambda p: p[0])
        sb = sorted(pts_b, key=lambda p: p[0])
        ax = np.array([p[0] for p in sa], dtype=float)
        ay = np.array([p[1] for p in sa], dtype=float)
        bx = np.array([p[0] for p in sb], dtype=float)
        by = np.array([p[1] for p in sb], dtype=float)
        grid = np.linspace(ov0, ov1, 24)
        dy = np.abs(np.interp(grid, ax, ay) - np.interp(grid, bx, by))
        return float(np.mean(dy)) < 0.9 and float(np.max(dy)) < 1.8

    if kind == "ZTH":
        # Universal ZTH physical filter: remove any remaining downward-sloping or straight short leader-line artifacts
        clean_zth = []
        for rgb, pts in individual:
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            bw_c = max(xs) - min(xs)
            bh_c = max(ys) - min(ys)
            dy_net = pts[-1][1] - pts[0][1]
            # Net downward slope in PDF coords means Zth decreasing with pulse width -> impossible for Zth(tp)
            if dy_net > max(2.5, h * 0.018):
                continue
            # Straight diagonal segment that doesn't span the plot (e.g. upward label leader line)
            if bw_c < w * 0.60 and bh_c >= 4.0 and len(pts) >= 2:
                x_s, y_s = pts[0]
                x_e, y_e = pts[-1]
                chord = math.hypot(x_e - x_s, y_e - y_s)
                if chord > 1e-6:
                    max_dev = max(abs((y_e - y_s) * px - (x_e - x_s) * py + x_e * y_s - y_e * x_s) / chord for px, py in pts)
                    if max_dev < 1.1 and min(xs) > x0 + w * 0.08:
                        continue
            clean_zth.append((rgb, pts))
        individual = clean_zth

    dedup: list[tuple[tuple[float, float, float], list[tuple[float, float]]]] = []
    for rgb, pts in sorted(individual, key=lambda z: (len(z[1]), abs(z[1][-1][0] - z[1][0][0])), reverse=True):
        if not any(_curves_duplicate(pts, dpts) for _, dpts in dedup):
            dedup.append((rgb, pts))

    series = []
    for idx, (rgb, ordered) in enumerate(dedup[:14], 1):
        series.append({
            "label": _color_name(rgb, idx),
            "rgb": tuple(int(c * 255) for c in rgb),
            "pts_pt": ordered,
            "method": "vector_auto",
        })

    if kind == "CV":
        # Allow shorter Crss curves that drop below the bottom axis early (min span 25% of plot width)
        full_span = [s for s in series if (max(p[0] for p in s["pts_pt"]) - min(p[0] for p in s["pts_pt"])) >= 0.25 * w]
        if len(full_span) >= 3:
            # Physically, at HIGH VDS (rightmost 28% of plot, well past any SuperJunction Coss knee on log axes),
            # Ciss > Coss > Crss holds universally. In PDF y-down coords: y(Ciss) < y(Coss) < y(Crss).
            x_hi_cut = x0 + 0.72 * w
            def _cv_high_vds_y(s: dict[str, Any]) -> float:
                hi_ys = [p[1] for p in s["pts_pt"] if p[0] >= x_hi_cut]
                if not hi_ys:
                    # Curve ended before x_hi_cut (typically Crss dropping off bottom): use its rightmost tail points
                    tail = sorted(s["pts_pt"], key=lambda p: p[0])[-max(3, len(s["pts_pt"]) // 5):]
                    hi_ys = [p[1] for p in tail]
                return float(np.median(hi_ys))
            series = sorted(full_span, key=_cv_high_vds_y)[:3]
            for s, lbl in zip(series, ("Ciss", "Coss", "Crss")):
                s["label"] = lbl
    return series


# ---------------------------------------------------------------------------
# 4b. Dedicated SOA (Safe Operating Area) vector & raster piecewise-linear extractors
# ---------------------------------------------------------------------------
def _clip_segment(
    p0: tuple[float, float],
    p1: tuple[float, float],
    box: tuple[float, float, float, float],
) -> tuple[tuple[float, float], tuple[float, float]] | None:
    """Liang-Barsky exact line segment clipping against (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = box
    dx = p1[0] - p0[0]
    dy = p1[1] - p0[1]
    t0, t1 = 0.0, 1.0
    for p, q in (
        (-dx, p0[0] - x0),
        (dx, x1 - p0[0]),
        (-dy, p0[1] - y0),
        (dy, y1 - p0[1]),
    ):
        if abs(p) < 1e-12:
            if q < 0:
                return None
        else:
            r = q / p
            if p < 0:
                if r > t1:
                    return None
                t0 = max(t0, r)
            else:
                if r < t0:
                    return None
                t1 = min(t1, r)
    if t1 < t0:
        return None
    return (
        (p0[0] + t0 * dx, p0[1] + t0 * dy),
        (p0[0] + t1 * dx, p0[1] + t1 * dy),
    )


def _merge_collinear_segments(
    segs: list[tuple[tuple[float, float], tuple[float, float]]],
    ang_tol_deg: float = 3.2,
    rho_tol: float = 3.2,
    gap_tol: float = 42.0,
    min_merged_len: float = 18.0,
) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    """Merge collinear/dashed straight segments into clean complete SOA line segments."""
    if not segs:
        return []
    ang_tol = math.radians(ang_tol_deg)

    def _param(a: tuple[float, float], b: tuple[float, float]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        th = math.atan2(dy, dx) % math.pi
        ux, uy = math.cos(th), math.sin(th)
        nx, ny = -uy, ux
        rho = a[0] * nx + a[1] * ny
        ta = a[0] * ux + a[1] * uy
        tb = b[0] * ux + b[1] * uy
        return th, rho, min(ta, tb), max(ta, tb), L

    items = [_param(a, b) for a, b in segs if math.hypot(b[0] - a[0], b[1] - a[1]) >= 1.5]
    items.sort(key=lambda z: z[4], reverse=True)

    # Cluster by (angle, normal offset)
    clusters: list[list[tuple[float, float, float, float, float]]] = []
    for it in items:
        th, rho, t0, t1, L = it
        placed = False
        for cl in clusters:
            # weighted mean angle & rho of cluster
            th0, rho0 = cl[0][0], cl[0][1]
            dth = abs(th - th0)
            if dth > math.pi / 2:
                dth = math.pi - dth
                drho = abs(rho + rho0)
            else:
                drho = abs(rho - rho0)
            if dth <= ang_tol and drho <= rho_tol:
                cl.append(it)
                placed = True
                break
        if not placed:
            clusters.append([it])

    merged: list[tuple[tuple[float, float], tuple[float, float]]] = []
    for cl in clusters:
        # Reference orientation from longest segment in cluster
        th_ref = cl[0][0]
        ux, uy = math.cos(th_ref), math.sin(th_ref)
        nx, ny = -uy, ux
        # Project all segments in cluster onto reference frame
        proj = []
        rhos = []
        weights = []
        for th, rho, t0, t1, L in cl:
            # Recover endpoints
            ux_i, uy_i = math.cos(th), math.sin(th)
            nx_i, ny_i = -uy_i, ux_i
            pa = (t0 * ux_i + rho * nx_i, t0 * uy_i + rho * ny_i)
            pb = (t1 * ux_i + rho * nx_i, t1 * uy_i + rho * ny_i)
            ra = pa[0] * nx + pa[1] * ny
            rb = pb[0] * nx + pb[1] * ny
            ta = pa[0] * ux + pa[1] * uy
            tb = pb[0] * ux + pb[1] * uy
            proj.append((min(ta, tb), max(ta, tb), L))
            rhos.append(0.5 * (ra + rb))
            weights.append(L)
        rho_mean = float(np.average(rhos, weights=weights))
        proj.sort(key=lambda z: z[0])
        # Merge longitudinal intervals separated by <= gap_tol
        runs: list[list[float]] = [[proj[0][0], proj[0][1], proj[0][2]]]
        for a0, a1, L in proj[1:]:
            if a0 - runs[-1][1] <= gap_tol:
                runs[-1][1] = max(runs[-1][1], a1)
                runs[-1][2] += L
            else:
                runs.append([a0, a1, L])
        for r0, r1, ink_len in runs:
            span = r1 - r0
            if span >= min_merged_len and ink_len >= min(min_merged_len * 0.45, span * 0.25):
                p0 = (r0 * ux + rho_mean * nx, r0 * uy + rho_mean * ny)
                p1 = (r1 * ux + rho_mean * nx, r1 * uy + rho_mean * ny)
                # Canonical left-to-right (or top-to-bottom if vertical)
                if (p1[0] < p0[0] - 0.5) or (abs(p1[0] - p0[0]) <= 0.5 and p1[1] < p0[1]):
                    p0, p1 = p1, p0
                merged.append((p0, p1))
    return merged


def _collapse_filled_soa_polygon(
    pts_raw: list[tuple[float, float] | None],
    box: tuple[float, float, float, float],
) -> list[tuple[float, float]]:
    """Convert a closed thick-stroke filled SOA polygon into its exact ordered centerline vertices (preserving vertical BVDSS drop)."""
    segs: list[tuple[tuple[float, float], tuple[float, float]]] = []
    for i in range(len(pts_raw) - 1):
        a, b = pts_raw[i], pts_raw[i + 1]
        if a is None or b is None:
            continue
        if math.hypot(b[0] - a[0], b[1] - a[1]) < 2.0:
            continue
        clipped = _clip_segment(a, b, box)
        if clipped is not None and math.hypot(clipped[1][0] - clipped[0][0], clipped[1][1] - clipped[0][1]) >= 4.0:
            segs.append(clipped)
    if not segs:
        return []
    # Merge parallel opposite-side walls of the filled stroke (offset <= 4.5pt) into exact centerline segments
    mid_segs = _merge_collinear_segments(segs, ang_tol_deg=4.0, rho_tol=4.5, gap_tol=6.0, min_merged_len=8.0)
    if not mid_segs:
        return []
    # Chain connected centerline segments starting from the leftmost endpoint
    unused = list(mid_segs)
    # Pick segment with smallest x0 (tie-break: largest y0, bottom-left RDS(on) origin)
    start_idx = min(range(len(unused)), key=lambda i: (unused[i][0][0], -unused[i][0][1]))
    s0 = unused.pop(start_idx)
    chain = [s0[0], s0[1]]
    while unused:
        cur = chain[-1]
        best_i = -1
        best_d = 999.0
        flip = False
        for i, (a, b) in enumerate(unused):
            da = math.hypot(a[0] - cur[0], a[1] - cur[1])
            db = math.hypot(b[0] - cur[0], b[1] - cur[1])
            if da < best_d:
                best_d, best_i, flip = da, i, False
            if db < best_d:
                best_d, best_i, flip = db, i, True
        if best_i < 0 or best_d > 14.0:
            break
        a, b = unused.pop(best_i)
        nxt_start, nxt_end = (b, a) if flip else (a, b)
        # Snap junction smoothly
        if best_d <= 6.0:
            chain[-1] = (0.5 * (cur[0] + nxt_start[0]), 0.5 * (cur[1] + nxt_start[1]))
        else:
            chain.append(nxt_start)
        chain.append(nxt_end)
    return chain


def _soa_poly_dist(pa: list[tuple[float, float]], pb: list[tuple[float, float]]) -> float:
    """Symmetric max distance between two polylines (for exact SOA branch deduplication without merging adjacent pulse widths)."""
    def _pt_seg_dist(p: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
        dx, dy = b[0] - a[0], b[1] - a[1]
        l2 = dx * dx + dy * dy
        if l2 < 1e-9:
            return math.hypot(p[0] - a[0], p[1] - a[1])
        t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
        return math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy))

    def _one_way(p1: list[tuple[float, float]], p2: list[tuple[float, float]]) -> float:
        # Sample vertices + midpoints
        samples = list(p1)
        for i in range(len(p1) - 1):
            samples.append((0.5 * (p1[i][0] + p1[i + 1][0]), 0.5 * (p1[i][1] + p1[i + 1][1])))
        worst = 0.0
        for s in samples:
            dmin = min(_pt_seg_dist(s, p2[j], p2[j + 1]) for j in range(len(p2) - 1)) if len(p2) >= 2 else math.hypot(s[0] - p2[0][0], s[1] - p2[0][1])
            if dmin > worst:
                worst = dmin
        return worst

    return max(_one_way(pa, pb), _one_way(pb, pa))


def _label_soa_series(series: list[dict[str, Any]], axis: tuple[float, float, float, float]) -> list[dict[str, Any]]:
    """Assign intuitive physical labels to SOA segments/branches (BVDSS wall, RDS(on) limit, IDM limit, pulse branches)."""
    x0, y0, x1, y1 = axis
    w, h = x1 - x0, y1 - y0
    boundary: list[dict[str, Any]] = []
    pulses: list[dict[str, Any]] = []

    for s in series:
        pts = s["pts_pt"]
        if len(pts) < 2:
            continue
        # Orient left-to-right when predominantly horizontal
        if pts[0][0] > pts[-1][0] + 1.0:
            pts = list(reversed(pts))
            s["pts_pt"] = pts
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        bw, bh = max(xs) - min(xs), max(ys) - min(ys)
        a, b = pts[0], pts[-1]

        if bw <= 2.5 and bh >= h * 0.20 and (0.5 * (min(xs) + max(xs))) > x0 + w * 0.50:
            s["label"] = "BVDSS 限压线"
            boundary.append(s)
            continue
        if bh <= 2.5 and bw >= w * 0.15:
            s["label"] = "IDM 上限"
            boundary.append(s)
            continue
        # Upward-right RDS(on) limit line (works for 2-pt and multi-pt vector segments)
        is_up_right = (b[0] - a[0]) > 10 and (b[1] - a[1]) < -10 and all(pts[k + 1][1] <= pts[k][1] + 2.0 for k in range(len(pts) - 1))
        if is_up_right and min(xs) <= x0 + w * 0.20:
            s["label"] = "RDS(on) 限流线"
            boundary.append(s)
            continue
        # L-shaped outer IDM + BVDSS envelope (flat top + vertical drop on right)
        if len(pts) <= 5 and abs(pts[1][1] - pts[0][1]) <= 2.5 and abs(pts[-1][0] - pts[-2][0]) <= 2.5 and bh >= h * 0.35:
            s["label"] = "IDM / BVDSS 包络"
            boundary.append(s)
            continue
        pulses.append(s)

    # Sort pulse branches from highest current (smallest y in PDF coords = shortest pulse) to lowest (DC)
    pulses.sort(key=lambda s: float(np.median([p[1] for p in s["pts_pt"]])))
    for idx, s in enumerate(pulses, 1):
        s["label"] = f"SOA 脉宽分支 {idx}"
    return boundary + pulses


def _extract_vector_soa(
    page,
    axis: tuple[float, float, float, float],
    vendor_profile: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Dedicated piecewise-linear vector SOA extractor: preserves exact 2-3pt branches, vertical BVDSS walls, filled strokes & dashed lines."""
    x0, y0, x1, y1 = axis
    w, h = x1 - x0, y1 - y0
    box = (x0, y0, x1, y1)
    drawings = page.get_drawings(extended=True)
    clip_stack: dict[int, pdf.Rect] = {}

    raw_polylines: list[tuple[tuple[float, float, float], list[tuple[float, float]]]] = []
    dash_segs_by_color: dict[tuple[float, float, float], list[tuple[tuple[float, float], tuple[float, float]]]] = {}
    soa_stroke_stream: list[tuple[tuple[float, float, float], float, bool, list[tuple[float, float]]]] = []

    for d in drawings:
        dtype = d.get("type")
        lvl = int(d.get("level", 0))
        if dtype == "clip":
            for k in [k for k in clip_stack if k >= lvl]:
                del clip_stack[k]
            sc = d.get("scissor")
            if sc is not None and not sc.is_empty and not sc.is_infinite:
                clip_stack[lvl] = pdf.Rect(sc)
            continue
        if dtype not in {"s", "fs", "f"}:
            continue

        active_clip: pdf.Rect | None = None
        for k, sc in clip_stack.items():
            if k < lvl:
                active_clip = sc if active_clip is None else (active_clip & sc)

        col = d.get("color") if dtype in {"s", "fs"} else d.get("fill")
        if col is None:
            col = d.get("fill") or d.get("color")
        if col is None:
            continue
        rgb = tuple(round(float(c), 2) for c in col[:3])
        if min(rgb) > 0.45 and max(rgb) - min(rgb) < 0.08:
            continue

        r = pdf.Rect(d["rect"])
        if active_clip is not None:
            # Guard 0-width/0-height pure horizontal/vertical lines (PyMuPDF marks 0-area Rect as is_empty!)
            if r.x1 < active_clip.x0 - 0.5 or r.x0 > active_clip.x1 + 0.5 or r.y1 < active_clip.y0 - 0.5 or r.y0 > active_clip.y1 + 0.5:
                continue
            r = pdf.Rect(
                max(r.x0, active_clip.x0),
                max(r.y0, active_clip.y0),
                min(r.x1, active_clip.x1),
                min(r.y1, active_clip.y1),
            )
        if r.x1 < x0 + 0.5 or r.x0 > x1 - 0.5 or r.y1 < y0 + 0.5 or r.y0 > y1 - 0.5:
            continue

        eff_box = (
            max(x0, active_clip.x0) if active_clip is not None else x0,
            max(y0, active_clip.y0) if active_clip is not None else y0,
            min(x1, active_clip.x1) if active_clip is not None else x1,
            min(y1, active_clip.y1) if active_clip is not None else y1,
        )
        if eff_box[2] <= eff_box[0] + 1 or eff_box[3] <= eff_box[1] + 1:
            continue

        items = d.get("items", [])
        pts_raw = _flatten_drawing(items)
        if len(pts_raw) < 2:
            continue

        # 1. Filled thick-stroke SOA curves (e.g. CR Micro): reject packed H/V gridlines & outer frame, then extract exact centerline
        if dtype == "f":
            if len(items) < 8:
                continue
            # Split into subpaths and skip if all subpaths are rectilinear grid bars
            sps: list[list[tuple[float, float]]] = []
            cur: list[tuple[float, float]] = []
            for p in pts_raw:
                if p is None:
                    if cur:
                        sps.append(cur)
                        cur = []
                else:
                    cur.append(p)
            if cur:
                sps.append(cur)
            non_hv = [sp for sp in sps if len(sp) >= 4 and (max(p[0] for p in sp) - min(p[0] for p in sp)) >= 2.5 and (max(p[1] for p in sp) - min(p[1] for p in sp)) >= 2.5]
            if not non_hv:
                continue
            # Skip outer plot border frame
            all_xs = [p[0] for sp in non_hv for p in sp]
            all_ys = [p[1] for sp in non_hv for p in sp]
            if (max(all_xs) - min(all_xs)) > w * 0.92 and (max(all_ys) - min(all_ys)) > h * 0.85:
                on_b = sum(1 for sp in non_hv for px, py in sp if min(abs(px - x0), abs(px - x1), abs(py - y0), abs(py - y1)) < 2.5)
                tot_p = sum(len(sp) for sp in non_hv)
                if tot_p > 0 and on_b / tot_p > 0.72:
                    continue
            # Skip tiny filled arrowheads / outlined text glyphs
            if (max(all_xs) - min(all_xs)) < 14.0 and (max(all_ys) - min(all_ys)) < 14.0:
                continue
            chain = _collapse_filled_soa_polygon(pts_raw, eff_box)
            if len(chain) >= 2:
                raw_polylines.append((rgb, chain))
            continue

        # 2. Stroked SOA polylines & dashed segments: clip every edge via Liang-Barsky (preserves exact vertical BVDSS walls & 0.5pt border-touching starts!)
        soa_clip_box = (eff_box[0] - 0.5, eff_box[1] - 0.5, eff_box[2] + 0.5, eff_box[3] + 0.5)
        sub_chains: list[list[tuple[float, float]]] = []
        cur_ch: list[tuple[float, float]] = []
        for i in range(len(pts_raw) - 1):
            a, b = pts_raw[i], pts_raw[i + 1]
            if a is None or b is None:
                if len(cur_ch) >= 2:
                    sub_chains.append(cur_ch)
                cur_ch = []
                continue
            cl = _clip_segment(a, b, soa_clip_box)
            if cl is None:
                if len(cur_ch) >= 2:
                    sub_chains.append(cur_ch)
                cur_ch = []
                continue
            ca, cb = cl
            if math.hypot(cb[0] - ca[0], cb[1] - ca[1]) < 1e-4:
                continue
            if cur_ch and math.hypot(cur_ch[-1][0] - ca[0], cur_ch[-1][1] - ca[1]) <= 1.2:
                cur_ch.append(cb)
            else:
                if len(cur_ch) >= 2:
                    sub_chains.append(cur_ch)
                cur_ch = [ca, cb]
        if len(cur_ch) >= 2:
            sub_chains.append(cur_ch)

        lw_key = round(float(d.get("width") or 0.0), 2)
        is_solid_stroke = (not d.get("dashes")) or str(d.get("dashes")).strip().startswith("[]")
        for ch in sub_chains:
            xs = [p[0] for p in ch]
            ys = [p[1] for p in ch]
            bw, bh = max(xs) - min(xs), max(ys) - min(ys)
            # Reject outer frame walls & full-span gridlines BEFORE pre-chaining so curves touching x0/y1 never fuse onto axis borders
            if bw > w * 0.96 and bh < 2.2:
                continue
            if bh > h * 0.97 and bw < 2.2:
                continue
            if bw > w * 0.94 and bh > h * 0.94 and len(ch) <= 10:
                continue
            if bh < 1.5 and (abs(ys[0] - y0) < 1.8 or abs(ys[0] - y1) < 1.8):
                continue
            if bw < 1.5 and (abs(xs[0] - x0) < 1.8 or abs(xs[0] - x1) < 1.8):
                continue
            soa_stroke_stream.append((rgb, lw_key, is_solid_stroke, ch))

    # Pre-chain consecutive solid SOA micro-segments (restores CoolMOS P7 0.7pt BVDSS drops & fragmented pulse envelopes)
    for rgb, _lw_key, _is_solid, ch in _prechain_consecutive_solid_subpaths(soa_stroke_stream, tol=0.85):
        xs = [p[0] for p in ch]
        ys = [p[1] for p in ch]
        bw, bh = max(xs) - min(xs), max(ys) - min(ys)
        if bw > w * 0.96 and bh < 2.2:
            continue
        if bh > h * 0.97 and bw < 2.2:
            continue
        if bw > w * 0.94 and bh > h * 0.94 and len(ch) <= 10:
            continue
        if bh < 1.5 and (abs(ys[0] - y0) < 1.8 or abs(ys[0] - y1) < 1.8):
            continue
        if bw < 1.5 and (abs(xs[0] - x0) < 1.8 or abs(xs[0] - x1) < 1.8):
            continue
        seg_len = sum(math.hypot(ch[k + 1][0] - ch[k][0], ch[k + 1][1] - ch[k][1]) for k in range(len(ch) - 1))
        if seg_len < 1.8:
            continue
        # Short dash segment (2..15pt) -> collect into collinear dash merger (handles dashed SOA like Oriental!)
        if len(ch) == 2 and seg_len < 15.0:
            touches_edge = any(min(abs(p[0] - x0), abs(p[0] - x1), abs(p[1] - y0), abs(p[1] - y1)) < 1.5 for p in ch)
            if touches_edge and (bw < 1.0 or bh < 1.0) and seg_len < 6.0:
                continue
            dash_segs_by_color.setdefault(rgb, []).append((ch[0], ch[1]))
        elif seg_len >= 15.0:
            # Corner-preserving RDP simplification collapses 300+ collinear 0.7pt micro-segments without cutting SOA knees!
            if len(ch) > 12:
                ch = _rdp_simplify(ch, eps=0.35)
                if len(ch) > 120:
                    ch = _rdp_simplify(ch, eps=0.8)
            raw_polylines.append((rgb, ch))

    # Merge collinear dashed segments into complete SOA lines (tight angle/offset tolerance prevents adjacent pulse dashes from merging)
    for rgb, dsegs in dash_segs_by_color.items():
        if len(dsegs) >= 3:
            for p0, p1 in _merge_collinear_segments(dsegs, ang_tol_deg=1.8, rho_tol=1.6, gap_tol=24.0, min_merged_len=18.0):
                raw_polylines.append((rgb, [p0, p1]))

    # Filter SOA legend swatches and text callout leader arrows (e.g. onsemi NTD5865N LIMIT legend, NVB260N65S3/IRF540/SiRA12DP pointers)
    vp = vendor_profile or _vr.get_vendor_profile("default")
    in_words = page.get_text("words", clip=pdf.Rect(x0, y0, x1, y1))
    legend_word_re = re.compile(vp.get("soa_legend_words", r"^(?:RDS(?:\(on\))?\*?|LIMIT|LIMITED|THERMAL|PACKAGE|BVDSS)$"), re.I)
    callout_word_re = re.compile(vp.get("soa_callout_words", r"^(?:operation|limited|limit|area|rds(?:\(on\))?\*?|by|thermal|package|bvdss)$"), re.I)

    # Identify vertically stacked legend swatches sharing identical short X-span (e.g. 3 LIMIT swatches in bottom-left)
    short_h_spans = [
        (min(p[0] for p in pts), max(p[0] for p in pts))
        for _, pts in raw_polylines
        if len(pts) >= 2 and (max(p[1] for p in pts) - min(p[1] for p in pts)) <= 2.5 and (max(p[0] for p in pts) - min(p[0] for p in pts)) < w * 0.34
    ]
    # Estimate top horizontal IDM ceiling (no real SOA boundary line extends strictly above the IDM limit!)
    idm_ys = [
        0.5 * (min(p[1] for p in pts) + max(p[1] for p in pts))
        for _, pts in raw_polylines
        if len(pts) >= 2
        and (max(p[1] for p in pts) - min(p[1] for p in pts)) <= 2.5
        and (max(p[0] for p in pts) - min(p[0] for p in pts)) >= w * 0.22
        and 0.5 * (min(p[1] for p in pts) + max(p[1] for p in pts)) < y0 + h * 0.60
    ]
    idm_top_y = min(idm_ys) if idm_ys else None

    def _is_soa_artifact(pts: list[tuple[float, float]]) -> bool:
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        bw, bh = max(xs) - min(xs), max(ys) - min(ys)
        mx, my = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys))
        # 1. Short horizontal legend swatch or lower-half callout arrow (e.g. 'LIMIT' swatches or 'BVDSS Limited ->')
        if bh <= 2.5 and bw < w * 0.38:
            for wx0, wy0, wx1, wy1, wtxt, *_ in in_words:
                wcy = 0.5 * (wy0 + wy1)
                if not legend_word_re.search(str(wtxt)):
                    continue
                # Standard legend swatch directly left of text
                if 0.0 <= (wx0 - max(xs)) <= 32.0 and abs(wcy - my) <= 7.0:
                    return True
                # Lower-half horizontal callout arrow overlapping or pointing out from 'BVDSS Limited' / 'RDS(on) Limit'
                if my > y0 + h * 0.55 and abs(wcy - my) <= 9.0 and (wx0 - 28.0) <= max(xs) and min(xs) <= (wx1 + 28.0):
                    return True
            if my > y0 + h * 0.55:
                aligned = sum(1 for sx0, sx1 in short_h_spans if abs(sx0 - min(xs)) <= 3.0 and abs(sx1 - max(xs)) <= 3.0)
                if aligned >= 2:
                    return True
        # 2. Vertical callout pointer in the left 55% of SOA (keep full-height >=60%h left walls in case of 3rd-quadrant P-ch SOA)
        if bw <= 2.5 and mx < x0 + w * 0.55 and bh < h * 0.60:
            return True
        # 3. Short 2-vertex diagonal callout pointer arrows:
        if len(pts) == 2:
            p_l, p_r = (pts[0], pts[1]) if pts[0][0] <= pts[1][0] else (pts[1], pts[0])
            s_len = math.hypot(p_r[0] - p_l[0], p_r[1] - p_l[1])
            dx_s = p_r[0] - p_l[0]
            dy_s = p_r[1] - p_l[1]
            # 3a. Upward-right label arrows ('100 ms'/'10 ms', or 'Operation limited by RDS(on)' callout above IDM)
            if dx_s > 3.0 and dy_s < -3.0 and s_len < w * 0.35:
                if p_l[0] > x0 + w * 0.40 and s_len < w * 0.30:
                    return True
                # Only reject above-IDM callout arrow if it also starts near/above IDM (never drops a real RDS(on) line rising from bottom-left!)
                if idm_top_y is not None and p_r[1] < idm_top_y - 6.0 and p_l[1] <= idm_top_y + h * 0.12:
                    return True
                for wx0, wy0, wx1, wy1, wtxt, *_ in in_words:
                    if callout_word_re.search(str(wtxt)):
                        if (wx0 - 16.0) <= p_r[0] <= (wx1 + 16.0) and (wy0 - 16.0) <= p_r[1] <= (wy1 + 16.0):
                            return True
            # 3b. Downward-right callout arrows in the left half pointing from 'Limited by RDS(on)*' above IDM down onto the RDS(on) line
            if dx_s > 3.0 and dy_s > 3.0 and s_len < w * 0.35 and p_l[0] < x0 + w * 0.55:
                if idm_top_y is not None and p_l[1] < idm_top_y - 5.0:
                    return True
                for wx0, wy0, wx1, wy1, wtxt, *_ in in_words:
                    if callout_word_re.search(str(wtxt)):
                        if (wx0 - 16.0) <= p_l[0] <= (wx1 + 16.0) and (wy0 - 16.0) <= p_l[1] <= (wy1 + 16.0):
                            return True
        return False

    filtered_soa = [(rgb, pts) for rgb, pts in raw_polylines if not _is_soa_artifact(pts)]

    # Merge split same-color vertical BVDSS walls sharing the same right-side X coordinate (within 2.5pt)
    vert_bvdss: list[tuple[tuple[float, float, float], list[tuple[float, float]]]] = []
    other_soa: list[tuple[tuple[float, float, float], list[tuple[float, float]]]] = []
    for rgb, pts in filtered_soa:
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        if (max(xs) - min(xs)) <= 3.0 and (max(ys) - min(ys)) >= h * 0.15 and 0.5 * (min(xs) + max(xs)) > x0 + w * 0.55:
            merged_v = False
            vx = 0.5 * (min(xs) + max(xs))
            for idx_v, (vrgb, vpts) in enumerate(vert_bvdss):
                vx_prev = 0.5 * (min(p[0] for p in vpts) + max(p[0] for p in vpts))
                if vrgb == rgb and abs(vx - vx_prev) <= 2.5:
                    all_vy = [p[1] for p in vpts] + ys
                    mx_v = 0.5 * (vx + vx_prev)
                    vert_bvdss[idx_v] = (vrgb, [(mx_v, min(all_vy)), (mx_v, max(all_vy))])
                    merged_v = True
                    break
            if not merged_v:
                vert_bvdss.append((rgb, [(vx, min(ys)), (vx, max(ys))]))
        else:
            other_soa.append((rgb, pts))
    filtered_soa = vert_bvdss + other_soa

    # Geometry-aware deduplication (0.9pt threshold keeps tightly-spaced 1ms/10ms/DC SOA branches separate!)
    dedup: list[tuple[tuple[float, float, float], list[tuple[float, float]]]] = []
    for rgb, pts in sorted(filtered_soa, key=lambda z: sum(math.hypot(z[1][k + 1][0] - z[1][k][0], z[1][k + 1][1] - z[1][k][1]) for k in range(len(z[1]) - 1)), reverse=True):
        if all(_soa_poly_dist(pts, prev_pts) >= 0.9 for _, prev_pts in dedup):
            dedup.append((rgb, pts))

    series = []
    for idx, (rgb, pts) in enumerate(dedup[:16], 1):
        series.append({
            "label": _color_name(rgb, idx),
            "rgb": tuple(int(c * 255) for c in rgb),
            "pts_pt": pts,
            "method": "vector_soa",
        })
    return _label_soa_series(series, axis)


def _extract_raster_soa(
    crop_rgb: np.ndarray,
    axis_pt: tuple[float, float, float, float],
    pad: int = 5,
    box_wh: tuple[int, int] | None = None,
    cal: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Dedicated Hough-based piecewise-linear raster SOA extractor (erases black log-grids & text before Hough)."""
    ch, cw, _ = crop_rgb.shape
    full_w, full_h = box_wh if box_wh is not None else (cw + 2 * pad, ch + 2 * pad)
    ax0, ay0, ax1, ay1 = axis_pt

    gray = crop_rgb.mean(axis=2)
    # Dark ink mask (excludes light-gray gridlines and gray RDS(on) shading ~210-230)
    raw_dark = gray < 105.0
    raw_vr = int((raw_dark.mean(axis=0) > 0.25).sum())
    raw_hr = int((raw_dark.mean(axis=1) > 0.25).sum())
    # Verify actual axis-aligned straight gridlines via 1D opening before entering heavy-black-grid morph path
    heavy_black_grid = False
    if raw_vr >= 12 and raw_hr >= 10:
        rd_u8 = raw_dark.astype(np.uint8) * 255
        kv_g = cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(24, ch // 7)))
        kh_g = cv2.getStructuringElement(cv2.MORPH_RECT, (max(24, cw // 7), 1))
        v_open_cnt = int(((cv2.morphologyEx(rd_u8, cv2.MORPH_OPEN, kv_g) > 0).mean(axis=0) > 0.22).sum())
        h_open_cnt = int(((cv2.morphologyEx(rd_u8, cv2.MORPH_OPEN, kh_g) > 0).mean(axis=1) > 0.22).sum())
        heavy_black_grid = (v_open_cnt >= 6 and h_open_cnt >= 6)
    used_morph_soa = False
    op_e_soa: np.ndarray | None = None

    if heavy_black_grid:
        # Legacy monochrome SOA with dense pure-black 1-2px log grids (e.g. Vishay IRFI730G):
        # 3x3 cross opening removes 1-2px black gridlines WITHOUT slicing 3-4px dashed SOA lines!
        k3e = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        op_e = cv2.morphologyEx(raw_dark.astype(np.uint8) * 255, cv2.MORPH_OPEN, k3e) > 0
        if op_e.mean() >= 0.010 and (int((op_e.mean(axis=0) > 0.25).sum()) <= max(10, raw_vr // 3)):
            used_morph_soa = True
            op_e_soa = op_e
            dark = op_e.copy()
            # Erase only predicted log-decade gridlines (skip any decade line carrying a solid BVDSS wall or IDM ceiling!)
            if cal is not None:
                rx0, rx1, ry0, ry1 = cal["range"]
                v_dec, h_dec = [], []
                if cal.get("logx") and rx0 > 0 and rx1 > rx0:
                    e0, e1 = math.floor(math.log10(rx0)), math.ceil(math.log10(rx1))
                    if 0 < (e1 - e0) <= 12:
                        for e in range(e0, e1 + 1):
                            fx = (e - math.log10(rx0)) / (math.log10(rx1) - math.log10(rx0))
                            if 0.03 < fx < 0.97:
                                px = int(round(fx * (full_w - 1) - pad))
                                # Preserve a decade column if it carries a thick lower-half BVDSS wall (e.g. 100V MOSFET)
                                if 0 <= px < cw and px > cw * 0.55:
                                    top_c = float(op_e[:max(8, ch // 5), px].mean())
                                    bot_c = float(op_e[ch // 4:, px].mean())
                                    if bot_c > top_c + 0.25 and bot_c >= 0.35:
                                        continue
                                v_dec.append(px)
                if cal.get("logy") and ry0 > 0 and ry1 > ry0:
                    e0, e1 = math.floor(math.log10(ry0)), math.ceil(math.log10(ry1))
                    if 0 < (e1 - e0) <= 12:
                        for e in range(e0, e1 + 1):
                            fy = 1.0 - (e - math.log10(ry0)) / (math.log10(ry1) - math.log10(ry0))
                            if 0.03 < fy < 0.97:
                                py = int(round(fy * (full_h - 1) - pad))
                                # Preserve a decade row if it carries a thick partial-span IDM ceiling (e.g. 10A/100A MOSFET)
                                if 0 <= py < ch and py < ch * 0.55:
                                    r_cov = float(op_e[py, :].mean())
                                    if 0.45 <= r_cov <= 0.90 and float(op_e[py, int(cw * 0.92):].mean()) < 0.20:
                                        continue
                                h_dec.append(py)
                d_ng = dark.copy()
                for px in v_dec:
                    d_ng[:, max(0, px - 2):min(cw, px + 3)] = False
                for py in h_dec:
                    d_ng[max(0, py - 2):min(ch, py + 3), :] = False
                for px in v_dec:
                    c0, c1 = max(0, px - 2), min(cw - 1, px + 2)
                    for y in range(ch):
                        y0w, y1w = max(0, y - 3), min(ch, y + 4)
                        hl = bool(d_ng[y0w:y1w, max(0, c0 - 3):c0].any()) if c0 > 0 else False
                        hr = bool(d_ng[y0w:y1w, c1 + 1:min(cw, c1 + 4)].any()) if c1 + 1 < cw else False
                        if not (hl and hr):
                            dark[y, c0:c1 + 1] = False
                for py in h_dec:
                    r0, r1 = max(0, py - 2), min(ch - 1, py + 2)
                    for x in range(cw):
                        x0w, x1w = max(0, x - 3), min(cw, x + 4)
                        ht = bool(d_ng[max(0, r0 - 3):r0, x0w:x1w].any()) if r0 > 0 else False
                        hb = bool(d_ng[r1 + 1:min(ch, r1 + 4), x0w:x1w].any()) if r1 + 1 < ch else False
                        if not (ht and hb):
                            dark[r0:r1 + 1, x] = False

    if not used_morph_soa:
        # Erase ALL vertical & horizontal gridlines (including 2-4px black log-decade gridlines broken by text!)
        dark = _erase_grid_preserving_crossings(raw_dark, cal=cal, pad=pad, box_wh=(full_w, full_h))

    # Mask interior text annotations ('OPERATION IN THIS AREA LIMITED BY RDS(ON)', '100us', '1ms', 'TC=25C', 'DC')
    dark = _mask_raster_ocr_and_boxes(crop_rgb, dark)

    # Erase small isolated text glyphs while keeping elongated SOA lines (and shorter 6-18px SOA dashes under heavy black grids!)
    n_lbl, labels, stats, _ = cv2.connectedComponentsWithStats(dark.astype(np.uint8), connectivity=8)
    clean = np.zeros((ch, cw), dtype=np.uint8)
    min_comp = 6 if used_morph_soa else max(20, int(min(cw, ch) * 0.07))
    min_area = 10 if used_morph_soa else 26
    for lbl in range(1, n_lbl):
        bw = stats[lbl, cv2.CC_STAT_WIDTH]
        bh = stats[lbl, cv2.CC_STAT_HEIGHT]
        area = stats[lbl, cv2.CC_STAT_AREA]
        if max(bw, bh) >= min_comp and area >= min_area:
            clean[labels == lbl] = 255

    raw_hough = cv2.HoughLinesP(
        clean,
        rho=1.0,
        theta=np.pi / 180.0,
        threshold=max(18, int(min(cw, ch) * 0.05)),
        minLineLength=max(16, int(min(cw, ch) * (0.05 if used_morph_soa else 0.06))),
        maxLineGap=max(20 if used_morph_soa else 12, int(min(cw, ch) * (0.065 if used_morph_soa else 0.04))),
    )
    if raw_hough is None:
        return []

    cand_segs: list[tuple[tuple[float, float], tuple[float, float]]] = []
    for ln in raw_hough[:, 0, :]:
        x_a, y_a, x_b, y_b = float(ln[0]), float(ln[1]), float(ln[2]), float(ln[3])
        ang = math.degrees(math.atan2(y_b - y_a, x_b - x_a)) % 180.0
        # Keep horizontal (IDM), vertical (BVDSS), positive log-log RDS(on) (~115..162° in image Y-down!), negative pulse (~15..75° in image Y-down!)
        is_horiz = (ang <= 3.5 or ang >= 176.5)
        is_vert = (86.5 <= ang <= 93.5)
        is_diag = (15.0 <= ang <= 75.0) or (115.0 <= ang <= 162.0)
        if not (is_horiz or is_vert or is_diag):
            continue
        # Ignore lines hugging outer border frame
        if is_horiz and (min(y_a, y_b) < 3 or max(y_a, y_b) > ch - 4):
            continue
        if is_vert and (min(x_a, x_b) < 3 or max(x_a, x_b) > cw - 4):
            continue
        # Reject short residual horizontal grid fragments in the lower half of the SOA plot
        if is_horiz and (0.5 * (y_a + y_b) > ch * 0.48) and abs(x_b - x_a) < cw * 0.35:
            continue
        cand_segs.append(((x_a, y_a), (x_b, y_b)))

    merged = _merge_collinear_segments(
        cand_segs,
        ang_tol_deg=3.5,
        rho_tol=max(5.5, cw * 0.015),
        gap_tol=max(42.0, cw * 0.14),
        min_merged_len=max(24.0, min(cw, ch) * 0.085),
    )

    # Under heavy black grid opening, recover right-side vertical BVDSS wall if thinned below Hough threshold
    if used_morph_soa and op_e_soa is not None:
        has_right_vert = any(abs(pb[0] - pa[0]) < 4.5 and 0.5 * (pa[0] + pb[0]) > cw * 0.55 and abs(pb[1] - pa[1]) >= ch * 0.22 for pa, pb in merged)
        if not has_right_vert:
            h_ys = [0.5 * (pa[1] + pb[1]) for pa, pb in merged if abs(pb[1] - pa[1]) < 4.0 and 0.5 * (pa[1] + pb[1]) < ch * 0.55]
            y_top_bv = int(min(h_ys)) if h_ys else int(ch * 0.18)
            v_dec_set: set[int] = set()
            if cal is not None and cal.get("logx") and cal["range"][0] > 0 and cal["range"][1] > cal["range"][0]:
                rx0, rx1 = cal["range"][0], cal["range"][1]
                for e in range(math.floor(math.log10(rx0)), math.ceil(math.log10(rx1)) + 1):
                    fx = (e - math.log10(rx0)) / (math.log10(rx1) - math.log10(rx0))
                    if 0.03 < fx < 0.97:
                        px = int(round(fx * (full_w - 1) - pad))
                        for dx in range(-4, 5):
                            v_dec_set.add(px + dx)
            best_bv: tuple[float, int] | None = None
            for x in range(int(cw * 0.58), cw - 4):
                if x in v_dec_set:
                    # Still allow decade column (e.g. 100V BVDSS) if clearly thicker below IDM than above IDM
                    if not (float(op_e_soa[y_top_bv:ch - 3, x].mean()) > float(op_e_soa[:max(8, y_top_bv - 4), x].mean()) + 0.25):
                        continue
                if float(op_e_soa[:, x].mean()) >= 0.25 and float(raw_dark[y_top_bv:ch - 3, x].mean()) >= 0.80:
                    sc = float(op_e_soa[y_top_bv:ch - 3, x].mean())
                    if best_bv is None or sc > best_bv[0]:
                        best_bv = (sc, x)
            if best_bv is not None:
                bx = float(best_bv[1])
                merged.append(((bx, float(y_top_bv)), (bx, float(ch - 4))))

    def px_to_pt(px: float, py: float) -> tuple[float, float]:
        gx = (px + pad) / max(1.0, full_w - 1.0)
        gy = (py + pad) / max(1.0, full_h - 1.0)
        return (ax0 + gx * (ax1 - ax0), ay0 + gy * (ay1 - ay0))

    def _pt_seg_dist(p: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
        vx, vy = b[0] - a[0], b[1] - a[1]
        l2 = vx * vx + vy * vy
        if l2 <= 1e-9:
            return math.hypot(p[0] - a[0], p[1] - a[1])
        t = max(0.0, min(1.0, ((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / l2))
        return math.hypot(p[0] - (a[0] + t * vx), p[1] - (a[1] + t * vy))

    # Deduplicate overlapping thick-stroke Hough detections (including shorter collinear sub-segments of the same SOA branch)
    dedup_pt: list[list[tuple[float, float]]] = []
    min_sep_pt = max(2.8, min(ax1 - ax0, ay1 - ay0) * 0.016)
    for pa, pb in sorted(merged, key=lambda seg: math.hypot(seg[1][0] - seg[0][0], seg[1][1] - seg[0][1]), reverse=True):
        # Reject short vertical grid fragments on the left half (BVDSS wall is always in right half x > 50% of plot width)
        if abs(pb[0] - pa[0]) < 4.5 and (0.5 * (pa[0] + pb[0]) < cw * 0.50 or abs(pb[1] - pa[1]) < ch * 0.22):
            continue
        # Reject residual horizontal gridlines in the lower half (real IDM horizontal limit sits in upper 55%)
        if abs(pb[1] - pa[1]) < 4.0 and (0.5 * (pa[1] + pb[1]) > ch * 0.55):
            continue
        # Reject callout arrows (short positive-dy/dx segments in upper-left pointing to RDS(on) line)
        seg_len = math.hypot(pb[0] - pa[0], pb[1] - pa[1])
        if seg_len < cw * 0.20 and (pb[0] - pa[0]) > 5 and (pb[1] - pa[1]) > 5 and max(pa[0], pb[0]) < cw * 0.45:
            continue
        pts_pair = [px_to_pt(pa[0], pa[1]), px_to_pt(pb[0], pb[1])]
        if any(
            _soa_poly_dist(pts_pair, prev) < min_sep_pt
            or (
                _pt_seg_dist(pts_pair[0], prev[0], prev[-1]) < min_sep_pt * 1.4
                and _pt_seg_dist(pts_pair[-1], prev[0], prev[-1]) < min_sep_pt * 1.4
            )
            for prev in dedup_pt
        ):
            continue
        dedup_pt.append(pts_pair)

    series: list[dict[str, Any]] = []
    for idx, pts_pair in enumerate(dedup_pt[:12], 1):
        series.append({
            "label": f"SOA分支_{idx}",
            "rgb": (20, 20, 20),
            "pts_pt": pts_pair,
            "method": "raster_soa_hough",
        })
    return _label_soa_series(series, axis_pt)


def _color_name(rgb01: tuple[float, float, float], idx: int) -> str:
    r, g, b = rgb01
    if max(rgb01) - min(rgb01) < 0.12:
        return f"黑色曲线_{idx}"
    if r > 0.6 and b > 0.5 and g < 0.35:
        return "品红曲线"
    if r > 0.6 and g < 0.35 and b < 0.35:
        return "红色曲线"
    if b > 0.55 and r < 0.35 and g < 0.45:
        return "蓝色曲线"
    if g > 0.45 and b > 0.45 and r < 0.3:
        return "青色曲线"
    if g > 0.45 and r < 0.35 and b < 0.35:
        return "绿色曲线"
    if r > 0.6 and g > 0.4 and b < 0.3:
        return "橙黄曲线"
    return f"彩色曲线_{idx}"


def _keep_long_components(
    mask: np.ndarray,
    cw: int,
    bridge_dashes: bool = False,
    min_dim_frac: float = 0.09,
    min_area: int = 32,
    keep_left_stubs: bool = False,
    bridge_vertical_left: bool = False,
) -> np.ndarray:
    """Reject small font glyphs & ClearType subpixel halos; keep elongated curve strokes (with optional multi-angle dash bridging)."""
    ch = mask.shape[0]
    work = mask.astype(np.uint8)
    if bridge_dashes:
        # Multi-directional thin closing bridges horizontal and sloped curve dashes without vertically fusing separate curves
        k_h = cv2.getStructuringElement(cv2.MORPH_RECT, (15, 1))
        k_d1 = np.eye(11, dtype=np.uint8)
        k_d2 = np.fliplr(k_d1)
        b_h = cv2.morphologyEx(work, cv2.MORPH_CLOSE, k_h)
        b_1 = cv2.morphologyEx(work, cv2.MORPH_CLOSE, k_d1)
        b_2 = cv2.morphologyEx(work, cv2.MORPH_CLOSE, k_d2)
        bridged = np.clip(b_h + b_1 + b_2, 0, 1).astype(np.uint8)
        if bridge_vertical_left:
            # Steep left-edge CV dashes (e.g. Coss/Crss near VDS->0) run nearly vertically; bridge only inside x < 24% width
            x_lim = max(24, int(cw * 0.24))
            k_v = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 15))
            b_v = cv2.morphologyEx(work[:, :x_lim], cv2.MORPH_CLOSE, k_v)
            bridged[:, :x_lim] = np.clip(bridged[:, :x_lim] + b_v, 0, 1).astype(np.uint8)
        n_lbl, labels, stats, _ = cv2.connectedComponentsWithStats(bridged, connectivity=8)
    else:
        n_lbl, labels, stats, _ = cv2.connectedComponentsWithStats(work, connectivity=8)
    out = np.zeros_like(mask)
    min_dim = max(28, int(cw * min_dim_frac))
    for lbl in range(1, n_lbl):
        lx = stats[lbl, cv2.CC_STAT_LEFT]
        bw = stats[lbl, cv2.CC_STAT_WIDTH]
        bh = stats[lbl, cv2.CC_STAT_HEIGHT]
        area = stats[lbl, cv2.CC_STAT_AREA]
        # When dash-bridging, reject strictly flat 1-4px horizontal/vertical bridged dotted gridlines
        if bridge_dashes and ((bh <= 4 and bw > cw * 0.40) or (bw <= 4 and bh > ch * 0.40)):
            continue
        # Keep clean curve stubs touching the left axis border (e.g. ZTH curves broken on the left by D=0.9..0.02 labels,
        # or steep CV dashes near VDS=0)
        is_left_stub = (keep_left_stubs and lx <= max(10, int(cw * 0.03)) and max(bw, bh) >= 8 and area >= 10)
        is_left_cv_dash = (bridge_vertical_left and lx < int(cw * 0.22) and bh >= 12 and bw >= 2 and area >= 18)
        if (max(bw, bh) >= min_dim and area >= min_area) or is_left_stub or is_left_cv_dash:
            # Keep only original pixels belonging to surviving elongated components
            out[(labels == lbl) & mask] = True
    return out


def _mask_raster_ocr_and_boxes(crop_rgb: np.ndarray, dk: np.ndarray) -> np.ndarray:
    """Mask in-plot OCR text labels and embedded corner boxes (Conditions / Legend / *Notes pulse insets) on raster plots."""
    ch, cw, _ = crop_rgb.shape
    ocr = _get_ocr()
    res, _ = ocr(crop_rgb)
    if not res:
        return dk

    mask = dk.copy()
    text_boxes: list[tuple[int, int, int, int, str]] = []
    for box, txt, conf in res:
        if conf < 0.55 or not txt.strip():
            continue
        xs = [int(round(p[0])) for p in box]
        ys = [int(round(p[1])) for p in box]
        x0, x1 = max(0, min(xs)), min(cw, max(xs))
        y0, y1 = max(0, min(ys)), min(ch, max(ys))
        if (x1 - x0) < 3 or (y1 - y0) < 3:
            continue
        # Skip falsely OCR'd huge spans covering most of the plot
        if (x1 - x0) > cw * 0.65 or (y1 - y0) > ch * 0.35:
            continue
        text_boxes.append((x0, y0, x1, y1, txt.strip()))
        # Erase the text glyph bounding box (tight 2px pad so adjacent curves stay intact)
        mask[max(0, y0 - 2):min(ch, y1 + 2), max(0, x0 - 2):min(cw, x1 + 2)] = False

    # 1. Detect top-right "Conditions" box (snap outward to any bordering dark frame lines)
    cond_hits = [
        b for b in text_boxes
        if b[0] > cw * 0.32 and b[3] < ch * 0.30
        and re.search(r"condition|v\s*ac|f\s*=|khz|mhz|tj\s*=|tc\s*=", b[4], re.I)
    ]
    if cond_hits:
        bx0 = min(b[0] for b in cond_hits)
        by1 = max(b[3] for b in cond_hits)
        # Snap left/bottom to nearby straight box border within 14 px
        for x in range(max(0, bx0 - 14), min(cw, bx0 + 2)):
            if dk[0:min(ch, by1 + 12), x].sum() > max(12, by1 * 0.65):
                bx0 = min(bx0, x)
                break
        for y in range(max(0, by1 - 2), min(ch, by1 + 14)):
            if dk[y, max(0, bx0 - 4):cw].sum() > max(20, (cw - bx0) * 0.65):
                by1 = max(by1, y)
        mask[0:min(ch, by1 + 3), max(0, bx0 - 3):cw] = False

    # 2. Detect bottom-right Legend / *Notes / Pulse-diagram inset box
    br_hits = [
        b for b in text_boxes
        if b[0] > cw * 0.42 and b[1] > ch * 0.32
        and re.search(r"notes|duty|single|pulse|pdm|zth|zejc|t1|t2|^[.\-=]*0\.\d+$", b[4], re.I)
    ]
    has_notes_or_legend = (
        any(re.search(r"notes|duty|pdm|single\s*pulse", b[4], re.I) for b in br_hits)
        or len(br_hits) >= 3
    )
    if has_notes_or_legend and br_hits:
        bx0 = min(b[0] for b in br_hits)
        by0 = min(b[1] for b in br_hits)
        # Snap outward to any enclosing legend border (up to 65px left to include legend line samples, 18px up)
        for y in range(max(0, by0 - 18), min(ch, by0 + 4)):
            if dk[y, max(0, bx0 - 65):cw].sum() > max(30, (cw - max(0, bx0 - 65)) * 0.65):
                by0 = min(by0, y)
                break
        for x in range(max(0, bx0 - 65), min(cw, bx0 + 4)):
            if dk[max(0, by0 - 2):ch, x].sum() > max(30, (ch - by0) * 0.65):
                bx0 = min(bx0, x)
                break
        mask[max(0, by0 - 3):ch, max(0, bx0 - 3):cw] = False

    return mask


def _erase_grid_preserving_crossings(
    dk: np.ndarray,
    cal: dict[str, Any] | None = None,
    pad: int = 0,
    box_wh: tuple[int, int] | None = None,
) -> np.ndarray:
    """Erase vertical/horizontal gridlines simultaneously (fixes grid-intersection survival on pure-black Vishay grids) WITHOUT slicing crossing curves."""
    ch, cw = dk.shape
    out = dk.copy()
    full_w, full_h = box_wh if box_wh is not None else (cw + 2 * pad, ch + 2 * pad)

    # Predict exact log10 decade pixel positions when calibrated
    pred_v: list[int] = []
    pred_h: list[int] = []
    if cal is not None:
        rx0, rx1, ry0, ry1 = cal["range"]
        if cal.get("logx") and rx0 > 0 and rx1 > rx0:
            e0, e1 = math.floor(math.log10(rx0)), math.ceil(math.log10(rx1))
            if 0 < (e1 - e0) <= 12:
                for e in range(e0, e1 + 1):
                    fx = (e - math.log10(rx0)) / (math.log10(rx1) - math.log10(rx0))
                    if 0.02 < fx < 0.98:
                        pred_v.append(int(round(fx * (full_w - 1) - pad)))
        if cal.get("logy") and ry0 > 0 and ry1 > ry0:
            e0, e1 = math.floor(math.log10(ry0)), math.ceil(math.log10(ry1))
            if 0 < (e1 - e0) <= 12:
                for e in range(e0, e1 + 1):
                    fy = 1.0 - (e - math.log10(ry0)) / (math.log10(ry1) - math.log10(ry0))
                    if 0.02 < fy < 0.98:
                        pred_h.append(int(round(fy * (full_h - 1) - pad)))

    def _is_dotted_or_broken_grid(vec: np.ndarray, span_min: float) -> bool:
        idx = np.flatnonzero(vec)
        if len(idx) < 12 or (idx[-1] - idx[0]) < span_min:
            return False
        runs = np.split(idx, np.where(np.diff(idx) > 1)[0] + 1)
        if len(runs) < 12:
            return False
        lens = np.array([len(r) for r in runs], dtype=np.float32)
        return float(np.median(lens)) <= 5.0 and float(np.percentile(lens, 75)) <= 8.0

    # 1. Detect BOTH vertical and horizontal grid marks FIRST before erasing either one
    dk_u8 = (dk.astype(np.uint8) * 255)
    kv_grid = cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(24, ch // 7)))
    kh_grid = cv2.getStructuringElement(cv2.MORPH_RECT, (max(24, cw // 7), 1))
    mv_grid = cv2.morphologyEx(dk_u8, cv2.MORPH_OPEN, kv_grid) > 0
    mh_grid = cv2.morphologyEx(dk_u8, cv2.MORPH_OPEN, kh_grid) > 0
    v_cov = dk.sum(axis=0) / max(1.0, float(ch))
    h_cov = dk.sum(axis=1) / max(1.0, float(cw))
    v_open_cov = mv_grid.sum(axis=0) / max(1.0, float(ch))
    h_open_cov = mh_grid.sum(axis=1) / max(1.0, float(cw))

    v_mark = (v_cov > 0.45) | (v_open_cov > 0.34)
    for px in pred_v:
        for x in range(max(0, px - 3), min(cw, px + 4)):
            if v_cov[x] > 0.26 or v_open_cov[x] > 0.18:
                v_mark[x] = True

    h_mark = (h_cov > 0.45) | (h_open_cov > 0.30)
    for py in pred_h:
        for y in range(max(0, py - 3), min(ch, py + 4)):
            if h_cov[y] > 0.26 or h_open_cov[y] > 0.18:
                h_mark[y] = True

    # Exclude already-detected solid orthogonal gridlines BEFORE testing dotted gridlines,
    # so N solid vertical gridlines crossing a flat curve tail (e.g. CV Ciss at 35..50V) never fake a dotted horizontal gridline!
    h_solid_rows = h_mark.copy()
    v_solid_cols = v_mark.copy()
    dk_no_hsolid = dk.copy()
    if h_solid_rows.any():
        dk_no_hsolid[h_solid_rows, :] = False
    dk_no_vsolid = dk.copy()
    if v_solid_cols.any():
        dk_no_vsolid[:, v_solid_cols] = False

    for x in range(1, cw - 1):
        if not v_mark[x] and 0.14 < v_cov[x] <= 0.55:
            if _is_dotted_or_broken_grid(dk_no_hsolid[:, x], ch * 0.64):
                v_mark[x] = True
    for y in range(1, ch - 1):
        if not h_mark[y] and 0.14 < h_cov[y] <= 0.60:
            if _is_dotted_or_broken_grid(dk_no_vsolid[y, :], cw * 0.64):
                h_mark[y] = True

    def _collect_er_bands(mark: np.ndarray, open_cov: np.ndarray, cov: np.ndarray, lim: int) -> list[tuple[int, int]]:
        idxs = np.flatnonzero(mark)
        bands: list[tuple[int, int]] = []
        if len(idxs) == 0:
            return bands
        for band in np.split(idxs, np.where(np.diff(idxs) > 1)[0] + 1):
            if len(band) <= 5 or float(np.median(open_cov[band])) > 0.40:
                a, b = int(band[0]), int(band[-1])
                ea = max(0, a - 1) if (a > 0 and cov[a - 1] > 0.22) else a
                eb = min(lim - 1, b + 1) if (b + 1 < lim and cov[b + 1] > 0.22) else b
                bands.append((ea, eb))
        return bands

    v_er_bands = _collect_er_bands(v_mark, v_open_cov, v_cov, cw)
    h_er_bands = _collect_er_bands(h_mark, h_open_cov, h_cov, ch)

    # Extrapolate evenly spaced linear major horizontal gridlines (tolerates 1 outlier text-box border like IRFI730G CV y=70!)
    if cal is not None and not cal.get("logy") and len(h_er_bands) >= 2:
        maj_ys = sorted(0.5 * (a + b) for a, b in h_er_bands if float(np.max(h_cov[a:b + 1])) > 0.44 or float(np.max(h_open_cov[a:b + 1])) > 0.36)
        if len(maj_ys) >= 2:
            diffs = [maj_ys[i + 1] - maj_ys[i] for i in range(len(maj_ys) - 1) if (maj_ys[i + 1] - maj_ys[i]) >= 18.0]
            if diffs:
                d_step = float(np.median(diffs))
                matches = [
                    i for i, d in enumerate(diffs)
                    if abs(d - d_step) <= max(4.5, d_step * 0.10) or abs(d - 2.0 * d_step) <= max(6.0, d_step * 0.14)
                ]
                if d_step >= 18.0 and len(matches) >= max(2, int(len(diffs) * 0.72)):
                    added_h = False
                    # Anchor on a verified gridline participating in a consistent d_step pair (never an outlier text-box border!)
                    ref_y = maj_ys[matches[-1] + 1]
                    for k_step in range(-12, 13):
                        py = int(round(ref_y + k_step * d_step))
                        if 5 <= py <= ch - 6:
                            for y in range(max(0, py - 3), min(ch, py + 4)):
                                if not h_mark[y] and (h_open_cov[y] > 0.14 or h_cov[y] > 0.22):
                                    h_mark[y] = True
                                    added_h = True
                    if added_h:
                        h_er_bands = _collect_er_bands(h_mark, h_open_cov, h_cov, ch)

    # 2. Build ONE unified dk_no_grid with BOTH vertical and horizontal gridlines zeroed simultaneously
    #    so horizontal gridlines NEVER preserve vertical grid intersections (and vice versa)!
    dk_no_grid = dk.copy()
    for c0, c1 in v_er_bands:
        dk_no_grid[:, c0:c1 + 1] = False
    for r0, r1 in h_er_bands:
        dk_no_grid[r0:r1 + 1, :] = False

    for c0, c1 in v_er_bands:
        lx0, lx1 = max(0, c0 - 3), max(0, c0)
        rx0_i, rx1_i = min(cw, c1 + 1), min(cw, c1 + 4)
        for y in range(ch):
            y0_w, y1_w = max(0, y - 3), min(ch, y + 4)
            has_l = bool(dk_no_grid[y0_w:y1_w, lx0:lx1].any()) if lx1 > lx0 else False
            has_r = bool(dk_no_grid[y0_w:y1_w, rx0_i:rx1_i].any()) if rx1_i > rx0_i else False
            if not (has_l and has_r):
                out[y, c0:c1 + 1] = False

    for er0, er1 in h_er_bands:
        ty0, ty1 = max(0, er0 - 3), max(0, er0)
        by0, by1 = min(ch, er1 + 1), min(ch, er1 + 4)
        for x in range(cw):
            x0_w, x1_w = max(0, x - 3), min(cw, x + 4)
            has_t = bool(dk_no_grid[ty0:ty1, x0_w:x1_w].any()) if ty1 > ty0 else False
            has_b = bool(dk_no_grid[by0:by1, x0_w:x1_w].any()) if by1 > by0 else False
            if not (has_t and has_b):
                out[er0:er1 + 1, x] = False

    # 3. Heavy-black-grid thin-fragment cleanup: ONLY when >=6 genuinely straight opened gridlines still remain
    #    (never triggers on steep CV curves or 2px flat Ciss/Qg-Miller segments!)
    if len(v_er_bands) >= 5 and len(h_er_bands) >= 5:
        out_u8 = out.astype(np.uint8) * 255
        rem_r_open = int(((cv2.morphologyEx(out_u8, cv2.MORPH_OPEN, kh_grid) > 0).mean(axis=1) > 0.25).sum())
        rem_c_open = int(((cv2.morphologyEx(out_u8, cv2.MORPH_OPEN, kv_grid) > 0).mean(axis=0) > 0.25).sum())
        if rem_r_open >= 6 or rem_c_open >= 6:
            k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
            opened = (cv2.morphologyEx(out_u8, cv2.MORPH_OPEN, k3) > 0)
            if opened.mean() >= 0.004:
                out = opened

    return out


def _clean_raster_grid_and_text(
    crop_rgb: np.ndarray,
    page=None,
    axis_pt: tuple[float, float, float, float] | None = None,
    cal: dict[str, Any] | None = None,
    pad: int = 0,
    box_wh: tuple[int, int] | None = None,
    kind: str = "",
) -> tuple[np.ndarray, np.ndarray]:
    """Build grid-free chromatic mask and adaptive achromatic dark mask (preserves thin curves, crossing bridges & dashed curves)."""
    ch, cw, _ = crop_rgb.shape
    r = crop_rgb[:, :, 0].astype(np.int16)
    g = crop_rgb[:, :, 1].astype(np.int16)
    b = crop_rgb[:, :, 2].astype(np.int16)
    maxc = np.maximum(np.maximum(r, g), b)
    minc = np.minimum(np.minimum(r, g), b)
    sat = maxc - minc
    gray = (r + g + b) / 3.0

    # Chromatic curve pixels (high enough saturation to reject ClearType font fringe)
    chrom = (sat > 68) & (maxc > 75) & (gray < 230)

    def _build_dark(thr: float, mask_ocr: bool) -> np.ndarray:
        dk = (sat <= 68) & (gray < thr)
        dk = _erase_grid_preserving_crossings(dk, cal=cal, pad=pad, box_wh=box_wh)
        if page is not None and axis_pt is not None:
            ax0, ay0, ax1, ay1 = axis_pt
            for w in page.get_text("words", clip=pdf.Rect(ax0, ay0, ax1, ay1)):
                px0 = max(0, int(((w[0] - ax0) / max(1e-6, ax1 - ax0)) * cw) - 2)
                py0 = max(0, int(((w[1] - ay0) / max(1e-6, ay1 - ay0)) * ch) - 2)
                px1 = min(cw, int(((w[2] - ax0) / max(1e-6, ax1 - ax0)) * cw) + 2)
                py1 = min(ch, int(((w[3] - ay0) / max(1e-6, ay1 - ay0)) * ch) + 2)
                dk[py0:py1, px0:px1] = False
        elif mask_ocr:
            dk = _mask_raster_ocr_and_boxes(crop_rgb, dk)
        return dk

    # Threshold 98 captures crisp black + thin anti-aliased charcoal curves (0..97) while rejecting 128+ minor dotted grids!
    use_ocr = (page is None)
    keep_left = kind in {"ZTH", "CV"}
    bridge_v_left = (kind == "CV")
    dark = _build_dark(98.0, mask_ocr=use_ocr)
    clean_dark = _keep_long_components(
        dark, cw, bridge_dashes=False, min_dim_frac=0.08, min_area=30,
        keep_left_stubs=keep_left, bridge_vertical_left=bridge_v_left,
    )

    # Also recover dashed curves alongside solid curves (e.g. Sanan CV Coss/Crss & ZTH 0.01..0.5) using remaining dark pixels
    rem_dark = dark & (~clean_dark)
    if int(rem_dark.sum()) >= max(60, int(cw * 0.18)):
        dashed_dark = _keep_long_components(
            rem_dark, cw, bridge_dashes=True,
            min_dim_frac=(0.06 if kind == "ZTH" else 0.12),
            min_area=(22 if kind == "ZTH" else 38),
            keep_left_stubs=keep_left,
            bridge_vertical_left=bridge_v_left,
        )
        clean_dark = clean_dark | dashed_dark

    # Adaptive fallback: if plot uses lighter charcoal-gray curves (e.g. RGB 90..118 on light-gray grid, like Semipower Qg)
    if int(clean_dark.sum()) < max(120, int(cw * 0.45)) and int(chrom.sum()) < max(80, int(cw * 0.15)):
        dark_mid = _build_dark(122.0, mask_ocr=use_ocr)
        cand_mid = _keep_long_components(
            dark_mid, cw, bridge_dashes=False, min_dim_frac=0.08, min_area=30,
            keep_left_stubs=keep_left, bridge_vertical_left=bridge_v_left,
        )
        if int(cand_mid.sum()) > int(clean_dark.sum()) * 1.5:
            clean_dark = cand_mid

    return chrom, clean_dark


def _trace_single_mask(mask: np.ndarray, cw: int, ch: int) -> list[tuple[float, float]]:
    """Trace a single-curve binary mask column-by-column into normalized (fx, fy) points."""
    xs, ys = [], []
    for col in range(cw):
        ry = np.flatnonzero(mask[:, col])
        if 0 < len(ry) < max(24, int(ch * 0.12)):
            # Reject scattered vertical noise by checking spread
            if ry[-1] - ry[0] > max(28, int(ch * 0.14)):
                continue
            xs.append(col / max(1.0, cw - 1.0))
            ys.append(float(np.median(ry)) / max(1.0, ch - 1.0))
    if len(xs) < 12:
        return []
    # Reject short anti-aliased text/legend blobs that do not span a real curve
    if (xs[-1] - xs[0]) < 0.15 and (max(ys) - min(ys)) < 0.18:
        return []
    # Rolling median smoothing (window=5) to remove single-pixel ticks/artifacts
    ys_s = [float(np.median(ys[max(0, i - 2):min(len(ys), i + 3)])) for i in range(len(ys))]
    # Resample to ~60 evenly spaced points along curve span
    step = max(1, len(xs) // 60)
    out = [(xs[i], ys_s[i]) for i in range(0, len(xs), step)]
    if out[-1][0] != xs[-1]:
        out.append((xs[-1], ys_s[-1]))
    return out


def _trace_monochrome_multicurve(
    mask: np.ndarray,
    cw: int,
    ch: int,
    kind: str,
    cal: dict[str, Any] | None = None,
) -> list[list[tuple[float, float]]]:
    """Monochrome multi-curve tracker: continuity-aware 3-track CV tracker, monotonic non-crossing ZTH tracker, and general velocity tracker."""
    base_run_h = max(24, int(ch * 0.10))
    col_runs: list[list[float]] = []
    for col in range(cw):
        ry = np.flatnonzero(mask[:, col])
        if len(ry) == 0:
            col_runs.append([])
            continue
        splits = np.where(np.diff(ry) > 2)[0] + 1
        max_run_h = max(65, int(ch * 0.24)) if (kind == "CV" and col < cw * 0.22) else base_run_h
        ys_c = [float(np.median(g)) for g in np.split(ry, splits) if len(g) <= max_run_h]
        col_runs.append(ys_c)

    if kind == "CV":
        # Continuity-aware 3-track CV tracker: anchors Ciss < Coss < Crss on clean 3-run columns,
        # sweeps both right and left (with steep upward climb near VDS->0), and SKIPS occluded label gaps!
        cols_3 = [c for c in range(cw) if len(col_runs[c]) == 3]
        if len(cols_3) < 10:
            cols_3 = [c for c in range(cw) if len(col_runs[c]) >= 3]
        if len(cols_3) >= 8:
            anchor_c = cols_3[len(cols_3) // 2]
            win = [col_runs[c] for c in cols_3[max(0, len(cols_3) // 2 - 6):min(len(cols_3), len(cols_3) // 2 + 7)]]
            init_y = [
                float(np.median([r[0] for r in win])),
                float(np.median([r[1] for r in win])),
                float(np.median([r[-1] for r in win])),
            ]

            def _sweep_cv(start_col: int, step_dir: int, y_init: list[float]) -> list[list[tuple[int, float]]]:
                trks: list[list[tuple[int, float]]] = [[(start_col, y_init[k])] for k in range(3)]
                max_gap = max(58, int(cw * 0.22))
                col_range = range(start_col + step_dir, cw if step_dir > 0 else -1, step_dir)
                for col in col_range:
                    ys_c = col_runs[col]
                    if not ys_c:
                        continue
                    steep_left = (step_dir < 0 and col < cw * 0.22)
                    preds: list[float | None] = [None, None, None]
                    for k in range(3):
                        trk = trks[k]
                        dx = abs(col - trk[-1][0])
                        if dx > max_gap:
                            continue
                        if len(trk) >= 4:
                            p0 = trk[max(0, len(trk) - (5 if steep_left else 8))]
                            p1 = trk[-1]
                            ddx = p1[0] - p0[0]
                            sl = (p1[1] - p0[1]) / ddx if abs(ddx) >= 2 else 0.0
                            max_sl = 12.0 if steep_left else 0.75
                            sl = max(-max_sl, min(max_sl, sl))
                            preds[k] = p1[1] + sl * (col - p1[0])
                        else:
                            preds[k] = trk[-1][1]

                    pairs = []
                    for k in range(3):
                        if preds[k] is None:
                            continue
                        dx = abs(col - trks[k][-1][0])
                        last_yk = trks[k][-1][1]
                        # Upper physical ceiling: Coss (1) cannot climb above Ciss (0), Crss (2) cannot climb above Coss (1)
                        ceil_y = (trks[k - 1][-1][1] + 2.0) if k > 0 else -10.0
                        tol_base = max(55.0, ch * 0.25) if steep_left else max(11.0, ch * 0.040)
                        tol = tol_base + min(26.0, dx * (0.85 if steep_left else 0.28))
                        for ri, yc in enumerate(ys_c):
                            # Physical CV monotonicity: sweeping left (VDS decreasing) -> C increases -> image y moves UP (smaller yc)
                            if step_dir < 0 and yc > last_yk + 4.5:
                                continue
                            if step_dir < 0 and yc < ceil_y - 3.0:
                                continue
                            if step_dir > 0 and yc < last_yk - 6.0:
                                continue
                            # Distance against both predicted Y and last Y (helps grab steep vertical dashes near VDS=0)
                            d = min(abs(yc - preds[k]), abs(yc - last_yk)) if steep_left else abs(yc - preds[k])
                            if d <= tol:
                                pairs.append((d, k, ri))
                    pairs.sort(key=lambda z: z[0])
                    assigned: dict[int, float] = {}
                    used_r: set[int] = set()
                    for _, k, ri in pairs:
                        if k in assigned or ri in used_r:
                            continue
                        yc = ys_c[ri]
                        if any((k2 < k and y2 > yc + 3.0) or (k2 > k and y2 < yc - 3.0) for k2, y2 in assigned.items()):
                            continue
                        assigned[k] = yc
                        used_r.add(ri)
                    if not steep_left:
                        if len(ys_c) >= 2 and 1 not in assigned and 2 in assigned and preds[1] is not None:
                            if abs(assigned[2] - preds[1]) <= 6.0:
                                assigned[1] = assigned[2]
                        elif len(ys_c) >= 2 and 2 not in assigned and 1 in assigned and preds[2] is not None:
                            if abs(assigned[1] - preds[2]) <= 6.0:
                                assigned[2] = assigned[1]
                    for k, yc in assigned.items():
                        trks[k].append((col, yc))
                return trks

            r_trks = _sweep_cv(anchor_c, +1, init_y)
            l_trks = _sweep_cv(anchor_c, -1, init_y)
            out_cv: list[list[tuple[float, float]]] = []
            for k in range(3):
                merged = sorted(l_trks[k][1:] + r_trks[k], key=lambda p: p[0])
                if len(merged) < 15:
                    continue
                xs = [p[0] / max(1.0, cw - 1.0) for p in merged]
                ys = [p[1] / max(1.0, ch - 1.0) for p in merged]
                # Smooth flat/gentle segments with rolling median, but preserve exact Y on steep vertical cliffs (VDS -> 0)
                ys_s = []
                for i in range(len(ys)):
                    w_slice = ys[max(0, i - 2):min(len(ys), i + 3)]
                    if (max(w_slice) - min(w_slice)) > 0.022:
                        ys_s.append(ys[i])
                    else:
                        ys_s.append(float(np.median(w_slice)))
                # Arc-aware subsampling: keep every steep-cliff column where |dy| >= 0.015 so vertical dashes stay dead-center!
                step = max(1, len(xs) // 65)
                pts = [(xs[0], ys_s[0])]
                last_i = 0
                for i in range(1, len(xs)):
                    if (i - last_i) >= step or abs(ys_s[i] - pts[-1][1]) >= 0.015 or i == len(xs) - 1:
                        pts.append((xs[i], ys_s[i]))
                        last_i = i
                out_cv.append(pts)
            if len(out_cv) >= 2:
                return out_cv

    if kind == "ZTH":
        # Dedicated physics-constrained ZTH tracker:
        #   1. Strict monotonicity: Zth(tp) is non-decreasing -> image y(x) is non-increasing left-to-right (eliminates oscillations!)
        #   2. Non-crossing order: distinct duty-cycle curves never swap vertically; only share a run once within <=6px convergence!
        #   3. Wide label/dash gap bridging (up to 20% width) + reverse left-extension to x=0!
        def _zth_pred_y(trk: list[tuple[int, float]], col: int, forward: bool) -> float:
            if len(trk) < 3:
                return trk[-1][1]
            p0 = trk[max(0, len(trk) - 10)]
            p1 = trk[-1]
            ddx = p1[0] - p0[0]
            if abs(ddx) < 2:
                return p1[1]
            sl = (p1[1] - p0[1]) / ddx
            # Forward (x increasing): y moves UP (sl <= 0); Backward (x decreasing): y moves DOWN (sl <= 0 in y/x, so dy >= 0)
            sl = max(-2.4, min(0.0, sl))
            return p1[1] + sl * (col - p1[0])

        z_tracks: list[list[tuple[int, float]]] = []
        max_gap_z = max(72, int(cw * 0.20))
        base_up = max(12.0, ch * 0.036)
        down_tol = 2.5  # forbids dipping downward onto lower curves or dash-gap sawtooth!

        for col in range(cw):
            ys_c = col_runs[col]
            if not ys_c:
                continue
            active = [ti for ti, trk in enumerate(z_tracks) if (col - trk[-1][0]) <= max_gap_z]
            used_runs: set[int] = set()
            used_tracks: set[int] = set()
            pairs = []
            for ti in active:
                last_x, last_y = z_tracks[ti][-1]
                dx = col - last_x
                pred_y = _zth_pred_y(z_tracks[ti], col, forward=True)
                # Slope-aware upper climb limit: flat curves (e.g. D=0.9..0.3) cannot climb onto a neighbor through unmasked text labels!
                if len(z_tracks[ti]) >= 4:
                    p0_s = z_tracks[ti][max(0, len(z_tracks[ti]) - 12)]
                    ddx_s = max(1, last_x - p0_s[0])
                    cur_sl = abs((last_y - p0_s[1]) / ddx_s)
                else:
                    cur_sl = 0.10
                if cur_sl < 0.14:
                    max_up = max(5.5, ch * 0.016) + min(7.0, dx * 0.09)
                    d_tol = 6.0 + min(7.0, dx * 0.09)
                else:
                    max_up = base_up + min(42.0, dx * 0.65)
                    d_tol = max(10.0, base_up + min(18.0, dx * 0.25))
                for ri, yc in enumerate(ys_c):
                    # Strict ZTH monotonicity: cannot dip below last_y + down_tol
                    if yc > last_y + down_tol:
                        continue
                    if (last_y - yc) > max_up:
                        continue
                    d = abs(yc - pred_y)
                    if d <= d_tol:
                        pairs.append((d, ti, ri))
            pairs.sort(key=lambda z: z[0])
            assigned_y: dict[int, float] = {}
            for _, ti, ri in pairs:
                if ti in used_tracks or ri in used_runs:
                    continue
                yc = ys_c[ri]
                ly = z_tracks[ti][-1][1]
                # Enforce strict non-crossing among already-assigned tracks in this column
                violates = False
                for ot, oy in assigned_y.items():
                    oly = z_tracks[ot][-1][1]
                    if (ly < oly - 3.5 and yc > oy + 2.0) or (ly > oly + 3.5 and yc < oy - 2.0):
                        violates = True
                        break
                if violates:
                    continue
                z_tracks[ti].append((col, yc))
                assigned_y[ti] = yc
                used_tracks.add(ti)
                used_runs.add(ri)

            # Allow genuinely converging curves (within <= 6.5 px of pred_y AND monotonic) to share a merged right-side run
            for ti in active:
                if ti not in used_tracks:
                    last_x, last_y = z_tracks[ti][-1]
                    if (col - last_x) > 10:
                        continue
                    pred_y = _zth_pred_y(z_tracks[ti], col, forward=True)
                    cand = [ri for ri, yc in enumerate(ys_c) if yc <= last_y + down_tol and abs(yc - pred_y) <= 6.5]
                    if cand:
                        best_ri = min(cand, key=lambda ri: abs(ys_c[ri] - pred_y))
                        z_tracks[ti].append((col, ys_c[best_ri]))
                        used_tracks.add(ti)

            # Seed new tracks only on the left 65% of the chart (where ZTH curves are distinct, not right-side plateau noise)
            if col < cw * 0.65:
                for ri, yc in enumerate(ys_c):
                    if ri not in used_runs and len(z_tracks) < 28:
                        # Avoid spawning duplicate tracks right on top of an already-active track
                        too_close = any(abs(z_tracks[ti][-1][1] - yc) < 4.0 and (col - z_tracks[ti][-1][0]) <= 8 for ti in active)
                        if not too_close:
                            z_tracks.append([(col, yc)])

        # Reverse left-extension: extend any track that started after x=0 back toward the left axis
        # (strict reverse monotonicity + avoid stealing points already claimed by another track!)
        claimed_by_col: dict[int, list[tuple[int, float]]] = {}
        for ti_c, trk_c in enumerate(z_tracks):
            if len(trk_c) >= 12:
                for cx, cy in trk_c:
                    claimed_by_col.setdefault(cx, []).append((ti_c, cy))

        for ti_cur, trk in enumerate(z_tracks):
            if len(trk) < 10 or trk[0][0] <= 2:
                continue
            ext: list[tuple[int, float]] = list(reversed(trk[:min(12, len(trk))]))
            for col in range(trk[0][0] - 1, -1, -1):
                dx = ext[-1][0] - col
                if dx > max_gap_z:
                    break
                ys_c = col_runs[col]
                if not ys_c:
                    continue
                last_y = ext[-1][1]
                pred_y = _zth_pred_y(ext, col, forward=False)
                p0_r = ext[max(0, len(ext) - 12)]
                ddx_r = max(1, abs(ext[-1][0] - p0_r[0]))
                cur_sl_r = abs((last_y - p0_r[1]) / ddx_r)
                if cur_sl_r < 0.14:
                    max_dn = max(5.5, ch * 0.016) + min(7.0, dx * 0.09)
                    d_tol_r = 6.0 + min(7.0, dx * 0.09)
                else:
                    max_dn = base_up + min(34.0, dx * 0.55)
                    d_tol_r = min(16.0, 7.0 + dx * 0.16)
                others = claimed_by_col.get(col, [])
                cand = []
                for ri, yc in enumerate(ys_c):
                    if yc < last_y - down_tol or (yc - last_y) > max_dn:
                        continue
                    if abs(yc - pred_y) > d_tol_r:
                        continue
                    # Do not steal a point already owned by a distinct surviving track (e.g. 0.05 must not jump down onto 0.02!)
                    if any(ot != ti_cur and abs(oy - yc) <= 4.0 for ot, oy in others):
                        continue
                    cand.append(ri)
                if cand:
                    best_ri = min(cand, key=lambda ri: abs(ys_c[ri] - pred_y))
                    ext.append((col, ys_c[best_ri]))
            added = ext[min(12, len(trk)):]
            if added:
                trk[:0] = list(reversed(added))

        # Isotonic non-increasing envelope projection (removes any remaining 1-2px oscillation) + left-half dedup
        def _zth_dup_left(a_pts: list[tuple[float, float]], b_pts: list[tuple[float, float]]) -> bool:
            ov0 = max(a_pts[0][0], b_pts[0][0])
            ov1 = min(a_pts[-1][0], b_pts[-1][0], 0.58)
            if ov1 - ov0 < 0.12:
                ov1 = min(a_pts[-1][0], b_pts[-1][0])
            if ov1 - ov0 < 0.12:
                return False
            ax = np.array([p[0] for p in a_pts]); ay = np.array([p[1] for p in a_pts])
            bx = np.array([p[0] for p in b_pts]); by = np.array([p[1] for p in b_pts])
            g = np.linspace(ov0, ov1, 18)
            dy = np.abs(np.interp(g, ax, ay) - np.interp(g, bx, by))
            return float(np.mean(dy)) < 0.018 and float(np.percentile(dy, 85)) < 0.030

        out_z: list[list[tuple[float, float]]] = []
        for trk in sorted(z_tracks, key=lambda t: (t[-1][0] - t[0][0], len(t)), reverse=True):
            if len(trk) < max(14, int(cw * 0.08)):
                continue
            trk_sorted = sorted(trk, key=lambda p: p[0])
            if (trk_sorted[-1][0] - trk_sorted[0][0]) < cw * 0.22:
                continue
            xs = [p[0] / max(1.0, cw - 1.0) for p in trk_sorted]
            ys = [p[1] / max(1.0, ch - 1.0) for p in trk_sorted]
            # Median filter (window=5) then enforce strict monotonic non-increasing y(x) via Pool-Adjacent-Violators (PAVA)
            ys_m = [float(np.median(ys[max(0, i - 2):min(len(ys), i + 3)])) for i in range(len(ys))]
            # PAVA for non-increasing sequence (minimizes L2 distortion while guaranteeing zero oscillation!)
            blocks: list[list[float]] = []  # [sum_y, count]
            for v in ys_m:
                blocks.append([v, 1.0])
                while len(blocks) >= 2 and (blocks[-2][0] / blocks[-2][1]) < (blocks[-1][0] / blocks[-1][1]):
                    b2 = blocks.pop()
                    blocks[-1][0] += b2[0]
                    blocks[-1][1] += b2[1]
            ys_iso: list[float] = []
            for s_y, cnt in blocks:
                ys_iso.extend([s_y / cnt] * int(cnt))
            step = max(1, len(xs) // 65)
            pts = [(xs[i], ys_iso[i]) for i in range(0, len(xs), step)]
            if pts[-1][0] != xs[-1]:
                pts.append((xs[-1], ys_iso[-1]))
            if any(_zth_dup_left(pts, prev) for prev in out_z):
                continue
            out_z.append(pts)
            if len(out_z) >= 9:
                break
        if out_z:
            # Sort cleanly top-to-bottom on the left side (D=0.9 down to Single Pulse)
            out_z.sort(key=lambda pts: pts[0][1])
            return out_z

    non_empty_counts = [len(r) for r in col_runs if r]
    if not non_empty_counts:
        return []

    # If overwhelmingly 1 curve per column (e.g. Qg, Rnorm, DERATING, BV_TEMP), use the clean single-curve tracker
    multi_frac = sum(1 for c in non_empty_counts if c >= 2) / len(non_empty_counts)
    single_thr = 0.42 if kind in {"Rnorm", "Rabs", "DERATING", "BV_TEMP", "VTH_TEMP", "EOSS", "UIS", "Qg"} else 0.22
    if multi_frac < single_thr:
        tr = _trace_single_mask(mask, cw, ch)
        return [tr] if tr else []

    # Directional velocity-predicting multi-curve tracker: start from whichever half has more separated curves
    # (IDVDVG/IDVG/RONID separate on the right; ZTH separates on the left!)
    left_sep = float(np.mean([len(r) for r in col_runs[:cw // 2] if r] or [0.0]))
    right_sep = float(np.mean([len(r) for r in col_runs[cw // 2:] if r] or [0.0]))
    if kind == "ZTH":
        cols_order = list(range(cw))
    else:
        cols_order = list(range(cw - 1, -1, -1)) if right_sep >= left_sep else list(range(cw))

    def _predict_y(trk: list[tuple[int, float]], col: int) -> float:
        if len(trk) < 3:
            return trk[-1][1]
        p0 = trk[max(0, len(trk) - 10)]
        p1 = trk[-1]
        ddx = p1[0] - p0[0]
        if abs(ddx) < 2:
            return p1[1]
        sl = max(-3.2, min(3.2, (p1[1] - p0[1]) / ddx))
        return p1[1] + sl * (col - p1[0])

    tracks: list[list[tuple[int, float]]] = []
    max_gap_x = max(105, int(cw * 0.35)) if kind == "Qg" else max(36, int(cw * 0.11))
    base_jump = max(12.0, ch * 0.042)
    if kind == "Qg":
        # Tightly spaced parallel VDS gate-charge curves (~8-12px apart): cap vertical jump so tracks never hop between curves at high VGS!
        seps = [r[i + 1] - r[i] for r in col_runs if len(r) >= 2 for i in range(len(r) - 1) if 3.0 <= (r[i + 1] - r[i]) <= 28.0]
        if seps:
            med_sep = float(np.median(seps))
            if med_sep <= 15.0:
                base_jump = min(base_jump, max(5.5, med_sep * 0.62))
    max_cand = 20 if kind == "ZTH" else 14

    for col in cols_order:
        ys_c = col_runs[col]
        if not ys_c:
            continue
        active = [ti for ti, trk in enumerate(tracks) if abs(col - trk[-1][0]) <= max_gap_x]
        used_runs: set[int] = set()
        used_tracks: set[int] = set()
        pairs = []
        for ti in active:
            dx = abs(col - tracks[ti][-1][0])
            pred_y = _predict_y(tracks[ti], col)
            tol = base_jump + min(18.0, dx * 0.35)
            for ri, yc in enumerate(ys_c):
                d = abs(yc - pred_y)
                if d <= tol:
                    pairs.append((d, ti, ri))
        pairs.sort(key=lambda z: z[0])
        for _, ti, ri in pairs:
            if ti in used_tracks or ri in used_runs:
                continue
            tracks[ti].append((col, ys_c[ri]))
            used_tracks.add(ti)
            used_runs.add(ri)
        # Allow converging/crossing tracks to share one merged run when curves coalesce or intersect (IDVG crossing, ZTH right end)
        for ti in active:
            if ti not in used_tracks:
                pred_y = _predict_y(tracks[ti], col)
                best_ri = min(range(len(ys_c)), key=lambda ri: abs(ys_c[ri] - pred_y))
                if abs(ys_c[best_ri] - pred_y) <= base_jump * 0.90:
                    tracks[ti].append((col, ys_c[best_ri]))
                    used_runs.add(best_ri)
        # Start new tracks for unmatched runs
        for ri, yc in enumerate(ys_c):
            if ri not in used_runs and len(tracks) < max_cand:
                tracks.append([(col, yc)])

    # Reverse-extension pass: extend each substantial track backward from its seed across any early gap
    rev_dir = -1 if cols_order[0] < cols_order[-1] else +1
    for trk in tracks:
        if len(trk) < 12:
            continue
        seed_col = trk[0][0]
        # Walk backwards from trk[0]
        ext: list[tuple[int, float]] = list(reversed(trk[:min(12, len(trk))]))
        start_c = seed_col + rev_dir
        end_c = cw if rev_dir > 0 else -1
        for col in range(start_c, end_c, rev_dir):
            if abs(col - ext[-1][0]) > max_gap_x:
                break
            ys_c = col_runs[col]
            if not ys_c:
                continue
            pred_y = _predict_y(ext, col)
            best_ri = min(range(len(ys_c)), key=lambda ri: abs(ys_c[ri] - pred_y))
            if abs(ys_c[best_ri] - pred_y) <= base_jump * 1.15:
                ext.append((col, ys_c[best_ri]))
        added = ext[min(12, len(trk)):]
        if added:
            trk[:0] = list(reversed(added))

    # Filter to substantial smooth tracks, deduplicate near-identical tracks, sort left-to-right, and smooth
    def _trk_dup(a_pts: list[tuple[float, float]], b_pts: list[tuple[float, float]]) -> bool:
        ov0 = max(a_pts[0][0], b_pts[0][0])
        ov1 = min(a_pts[-1][0], b_pts[-1][0])
        min_sp = max(1e-6, min(a_pts[-1][0] - a_pts[0][0], b_pts[-1][0] - b_pts[0][0]))
        if (ov1 - ov0) < 0.72 * min_sp:
            return False
        ax = np.array([p[0] for p in a_pts]); ay = np.array([p[1] for p in a_pts])
        bx = np.array([p[0] for p in b_pts]); by = np.array([p[1] for p in b_pts])
        g = np.linspace(ov0, ov1, 20)
        dy = np.abs(np.interp(g, ax, ay) - np.interp(g, bx, by))
        return (float(np.mean(dy)) < 0.022 and float(np.percentile(dy, 80)) < 0.025) or float(np.median(dy)) < 0.010

    max_keep = 9 if kind == "ZTH" else 7
    out: list[list[tuple[float, float]]] = []
    for trk in sorted(tracks, key=lambda t: (abs(t[-1][0] - t[0][0]), len(t)), reverse=True):
        if len(trk) < max(16, int(cw * 0.10)):
            continue
        trk_sorted = sorted(trk, key=lambda p: p[0])
        if (trk_sorted[-1][0] - trk_sorted[0][0]) < cw * 0.16:
            continue
        xs = [p[0] / max(1.0, cw - 1.0) for p in trk_sorted]
        ys = [p[1] / max(1.0, ch - 1.0) for p in trk_sorted]
        ys_s = [float(np.median(ys[max(0, i - 2):min(len(ys), i + 3)])) for i in range(len(ys))]
        # Reject flat/falling text-box or residual-grid artifacts on strictly rising positive-X plots (P-ch negative-X excluded)
        if kind in {"IDVG_TEMP", "VFSD_TEMP", "Qg"}:
            if (max(ys_s) - min(ys_s)) < 0.055:
                continue
            pos_x = (cal is None) or (cal["range"][0] >= 0.0 and cal["range"][1] > cal["range"][0])
            if pos_x and (ys_s[0] - ys_s[-1]) < 0.06:
                continue
            # Enforce physical non-decreasing VGS(Qg) (non-increasing image-Y via PAVA) to eliminate high-VGS jitter/dips
            if kind == "Qg" and pos_x and len(ys_s) >= 6:
                blocks_q: list[list[float]] = []
                for v in ys_s:
                    blocks_q.append([v, 1.0])
                    while len(blocks_q) >= 2 and (blocks_q[-2][0] / blocks_q[-2][1]) < (blocks_q[-1][0] / blocks_q[-1][1]):
                        b2 = blocks_q.pop()
                        blocks_q[-1][0] += b2[0]
                        blocks_q[-1][1] += b2[1]
                ys_s = []
                for s_y, cnt in blocks_q:
                    ys_s.extend([s_y / cnt] * int(cnt))
        step = max(1, len(xs) // 65)
        pts = [(xs[i], ys_s[i]) for i in range(0, len(xs), step)]
        if pts[-1][0] != xs[-1]:
            pts.append((xs[-1], ys_s[-1]))
        if any(_trk_dup(pts, prev) for prev in out):
            continue
        out.append(pts)
        if len(out) >= max_keep:
            break
    return out


def extract_raster_series_color_aware(
    crop_rgb: np.ndarray,
    axis_pt: tuple[float, float, float, float],
    kind: str,
    page=None,
    target_color: str | None = None,
    pad: int = 0,
    box_wh: tuple[int, int] | None = None,
    cal: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Separate curves by HSV/RGB color channels first; fall back to monochrome tracker when grayscale."""
    ch, cw, _ = crop_rgb.shape
    full_w, full_h = box_wh if box_wh is not None else (cw + 2 * pad, ch + 2 * pad)
    chrom, clean_dark = _clean_raster_grid_and_text(crop_rgb, page=page, axis_pt=axis_pt, cal=cal, pad=pad, box_wh=(full_w, full_h), kind=kind)
    hsv = cv2.cvtColor(crop_rgb, cv2.COLOR_RGB2HSV)
    hue = hsv[:, :, 0]  # 0..179 in OpenCV

    # Named color hue ranges (OpenCV H in 0..179)
    COLOR_BINS = [
        ("红色曲线", (220, 30, 30), lambda h: (h <= 12) | (h >= 168)),
        ("橙黄曲线", (215, 130, 10), lambda h: (h >= 13) & (h <= 34)),
        ("绿色曲线", (20, 150, 50), lambda h: (h >= 35) & (h <= 80)),
        ("青色曲线", (0, 155, 165), lambda h: (h >= 81) & (h <= 102)),
        ("蓝色曲线", (25, 70, 220), lambda h: (h >= 103) & (h <= 135)),
        ("品红曲线", (210, 25, 190), lambda h: (h >= 136) & (h <= 167)),
    ]

    ax0, ay0, ax1, ay1 = axis_pt
    series: list[dict[str, Any]] = []

    def to_pt(norm_pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
        out = []
        for fx, fy in norm_pts:
            gx = (fx * max(1.0, cw - 1.0) + pad) / max(1.0, full_w - 1.0)
            gy = (fy * max(1.0, ch - 1.0) + pad) / max(1.0, full_h - 1.0)
            out.append((ax0 + gx * (ax1 - ax0), ay0 + gy * (ay1 - ay0)))
        return out

    # 1. Extract each distinct chromatic color channel
    color_alias = {"red": "红色曲线", "orange": "橙黄曲线", "green": "绿色曲线", "cyan": "青色曲线", "blue": "蓝色曲线", "magenta": "品红曲线"}
    wanted_label = color_alias.get((target_color or "").lower())

    for cname, rgb_disp, h_fn in COLOR_BINS:
        if wanted_label and cname != wanted_label:
            continue
        cmask = _keep_long_components(chrom & h_fn(hue), cw)
        if int(cmask.sum()) < max(60, int(cw * 0.14)):
            continue
        npts = _trace_single_mask(cmask, cw, ch)
        if npts:
            series.append({
                "label": cname,
                "rgb": rgb_disp,
                "pts_pt": to_pt(npts),
                "method": "raster_color_channel",
            })

    # 2. Extract dark achromatic (black) curve(s)
    if (not wanted_label or target_color == "black") and int(clean_dark.sum()) >= max(45, int(cw * 0.12)):
        if series:
            # Color channels already separated other curves; black is typically 1 curve (e.g. Ciss)
            npts = _trace_single_mask(clean_dark, cw, ch)
            if npts:
                series.append({
                    "label": "黑色曲线",
                    "rgb": (20, 20, 20),
                    "pts_pt": to_pt(npts),
                    "method": "raster_color_channel",
                })
        else:
            # Pure monochrome plot -> use monochrome multi-curve fallback
            for i, npts in enumerate(_trace_monochrome_multicurve(clean_dark, cw, ch, kind, cal=cal), 1):
                series.append({
                    "label": f"黑白曲线_{i}",
                    "rgb": (20, 20, 20),
                    "pts_pt": to_pt(npts),
                    "method": "raster_mono_fallback",
                })

    # Canonical labeling for CV: rank by high-VDS (rightmost 28%) median Y so Ciss > Coss > Crss holds even for SuperJunction
    if kind == "CV":
        full_span = [s for s in series if (max(p[0] for p in s["pts_pt"]) - min(p[0] for p in s["pts_pt"])) >= 0.25 * (ax1 - ax0)]
        if len(full_span) >= 3:
            x_hi_cut = ax0 + 0.72 * (ax1 - ax0)
            def _r_cv_hi_y(s: dict[str, Any]) -> float:
                hi = [p[1] for p in s["pts_pt"] if p[0] >= x_hi_cut]
                if not hi:
                    tail = sorted(s["pts_pt"], key=lambda p: p[0])[-max(3, len(s["pts_pt"]) // 5):]
                    hi = [p[1] for p in tail]
                return float(np.median(hi))
            series = sorted(full_span, key=_r_cv_hi_y)[:3]
            for s, lbl in zip(series, ("Ciss", "Coss", "Crss")):
                s["label"] = lbl

    return series


def trace_calibrated_raster(
    page_obj,
    axis: list[float],
    kind: str,
    color: str | None = None,
    zoom: float = 4.0,
) -> list[tuple[float, float]]:
    """Hook for digitize.py calibration.json entries that set raster=true."""
    ax0, ay0, ax1, ay1 = axis
    pix = page_obj.get_pixmap(matrix=pdf.Matrix(zoom, zoom), clip=pdf.Rect(ax0, ay0, ax1, ay1), alpha=False)
    arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape((pix.height, pix.width, 3))
    pad = 5
    if pix.height <= 2 * pad or pix.width <= 2 * pad:
        return []
    crop = arr[pad:-pad, pad:-pad]
    found = extract_raster_series_color_aware(crop, (ax0, ay0, ax1, ay1), kind, page=page_obj, target_color=color, pad=pad, box_wh=(pix.width, pix.height))
    return found[0]["pts_pt"] if found else []


# ---------------------------------------------------------------------------
# 5. End-to-end auto pipeline (--auto <pdf> --out <dir>)
# ---------------------------------------------------------------------------
def _pt_to_data(
    pts_pt: list[tuple[float, float]],
    axis: tuple[float, float, float, float],
    rng: list[float],
    logx: bool,
    logy: bool,
) -> list[list[float]]:
    ax0, ay0, ax1, ay1 = axis
    x0, x1, y0, y1 = rng
    out = []
    for px, py in pts_pt:
        fx = min(1.0, max(0.0, (px - ax0) / max(1e-9, ax1 - ax0)))
        fy = min(1.0, max(0.0, (ay1 - py) / max(1e-9, ay1 - ay0)))
        xv = (x0 * (x1 / x0) ** fx) if logx else (x0 + fx * (x1 - x0))
        yv = (y0 * (y1 / y0) ** fy) if logy else (y0 + fy * (y1 - y0))
        out.append([float(f"{xv:.6g}"), float(f"{yv:.6g}")])
    return out


def _smooth_log_idvg_cubic_spline(
    pts_pt: list[tuple[float, float]],
    axis: tuple[float, float, float, float],
    rng: list[float],
    logx: bool,
    logy: bool,
    is_raster: bool,
) -> list[tuple[float, float]]:
    """Smooth log-Y ID-VGS curves in (VGS, log10(ID)) space using monotone cubic spline (PAVA + UnivariateSpline/PCHIP) to prevent linear-axis stair-stepping and crossover spikes."""
    if not logy or len(pts_pt) < 12:
        return pts_pt
    x0, x1, y0, y1 = rng
    if not (y0 > 0 and y1 > y0 and x1 > x0):
        return pts_pt
    ax0, ay0, ax1, ay1 = axis
    bw = max(1e-9, ax1 - ax0)
    bh = max(1e-9, ay1 - ay0)
    # Work in normalized (fx, fy) where fy is already linear in log10(ID)!
    pairs = sorted(
        (min(1.0, max(0.0, (px - ax0) / bw)), min(1.0, max(0.0, (ay1 - py) / bh)))
        for px, py in pts_pt
    )
    # Merge duplicate fx values
    ux: list[float] = []
    uy: list[float] = []
    for fx, fy in pairs:
        if ux and abs(fx - ux[-1]) < 1e-4:
            uy[-1] = 0.5 * (uy[-1] + fy)
        else:
            ux.append(fx)
            uy.append(fy)
    if len(ux) < 8 or (ux[-1] - ux[0]) < 0.12:
        return pts_pt

    # Determine monotonic direction (positive-X N/P-mag rises left-to-right; negative-X P-ch falls left-to-right)
    rising = (uy[-1] >= uy[0])
    y_arr = np.array(uy, dtype=np.float64)
    if not rising:
        y_arr = -y_arr

    # 1. PAVA monotonic non-decreasing projection eliminates crossover spikes & pixel dips
    blocks: list[list[float]] = []
    for v in y_arr:
        blocks.append([float(v), 1.0])
        while len(blocks) >= 2 and (blocks[-2][0] / blocks[-2][1]) > (blocks[-1][0] / blocks[-1][1]):
            b2 = blocks.pop()
            blocks[-1][0] += b2[0]
            blocks[-1][1] += b2[1]
    y_iso_list: list[float] = []
    for s_y, cnt in blocks:
        y_iso_list.extend([s_y / cnt] * int(cnt))
    y_iso = np.array(y_iso_list, dtype=np.float64)
    x_arr = np.array(ux, dtype=np.float64)

    # 2. Cubic spline smoothing in log10(ID) space + PCHIP monotonicity guard
    try:
        from scipy.interpolate import PchipInterpolator, UnivariateSpline

        sigma = 0.016 if is_raster else 0.004
        s_val = len(x_arr) * (sigma ** 2)
        spl = UnivariateSpline(x_arr, y_iso, k=3, s=s_val)
        n_knots = min(22, max(10, len(x_arr) // 3))
        xk = np.linspace(float(x_arr[0]), float(x_arr[-1]), n_knots)
        yk = np.clip(spl(xk), float(y_iso.min()), float(y_iso.max()))
        # Enforce non-decreasing knots so PchipInterpolator guarantees C1 smooth monotone cubic curve
        for i in range(1, len(yk)):
            if yk[i] < yk[i - 1]:
                yk[i] = yk[i - 1]
        pchip = PchipInterpolator(xk, yk)
        x_dense = np.linspace(float(x_arr[0]), float(x_arr[-1]), 80)
        y_dense = np.clip(pchip(x_dense), 0.0 if rising else -1.0, 1.0 if rising else 0.0)
    except Exception:
        # Pure-NumPy fallback if scipy is unavailable
        x_dense = np.linspace(float(x_arr[0]), float(x_arr[-1]), 80)
        y_dense = np.interp(x_dense, x_arr, y_iso)

    if not rising:
        y_dense = -y_dense
    y_dense = np.clip(y_dense, 0.0, 1.0)
    return [(ax0 + float(fx) * bw, ay1 - float(fy) * bh) for fx, fy in zip(x_dense, y_dense)]


def _render_overlay(
    page,
    pl: dict[str, Any],
    series: list[dict[str, Any]],
    out_png: Path,
    raw_png: Path | None = None,
) -> tuple[list[int], list[float]]:
    zoom = 3.0
    cx0, cy0, cx1, cy1 = pl["crop"]
    cw_pt = max(1e-6, cx1 - cx0)
    ch_pt = max(1e-6, cy1 - cy0)
    pix = page.get_pixmap(matrix=pdf.Matrix(zoom, zoom), clip=pdf.Rect(cx0, cy0, cx1, cy1), alpha=False)
    im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    if raw_png is not None:
        raw_png.parent.mkdir(parents=True, exist_ok=True)
        im.save(raw_png)
    draw = ImageDraw.Draw(im)
    ax0, ay0, ax1, ay1 = pl["axis"]
    draw.rectangle(
        ((ax0 - cx0) * zoom, (ay0 - cy0) * zoom, (ax1 - cx0) * zoom, (ay1 - cy0) * zoom),
        outline=(240, 175, 0),
        width=2,
    )
    inks = [(0, 210, 255), (255, 60, 160), (90, 220, 20), (255, 145, 20), (150, 90, 255)]
    for i, s in enumerate(series):
        ink = inks[i % len(inks)]
        im_pts = [((x - cx0) * zoom, (y - cy0) * zoom) for x, y in s["pts_pt"]]
        if len(im_pts) >= 2:
            draw.line(im_pts, fill=ink, width=2)
        for px, py in im_pts[::max(1, len(im_pts) // 18)]:
            draw.ellipse((px - 4, py - 4, px + 4, py + 4), outline=ink, width=2)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    im.save(out_png)
    axis_frac = [
        round((ax0 - cx0) / cw_pt, 5),
        round((ay0 - cy0) / ch_pt, 5),
        round((ax1 - cx0) / cw_pt, 5),
        round((ay1 - cy0) / ch_pt, 5),
    ]
    return [pix.width, pix.height], axis_frac


def run_auto_pdf(pdf_path: str | Path, out_dir: str | Path, device_name: str | None = None) -> dict[str, Any]:
    pdf_path = Path(pdf_path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    dev = device_name or pdf_path.stem.split("_")[0]

    records: list[dict[str, Any]] = []
    summaries: list[dict[str, Any]] = []
    cards_html: list[str] = []

    with pdf.open(pdf_path) as doc:
        p0_txt = doc[0].get_text("text") if len(doc) > 0 else ""
        vendor_profile = _vr.get_vendor_profile(_vr.detect_vendor_key(p0_txt))
        plot_id = 0
        for p_idx in range(len(doc)):
            page = doc[p_idx]
            for pl in discover_plots(doc, p_idx, vendor_profile=vendor_profile):
                cal = calibrate_plot_axes(page, pl)
                if cal is None:
                    summaries.append({
                        "page": pl["page"],
                        "kind": pl["kind"],
                        "source": pl["source"],
                        "figure": pl["figure"],
                        "status": "calibration_failed",
                    })
                    continue

                if pl["kind"] == "SOA":
                    if pl["source"] == "vector":
                        series = _extract_vector_soa(page, pl["axis"], vendor_profile=vendor_profile)
                        if not series:
                            ax0, ay0, ax1, ay1 = pl["axis"]
                            pix = page.get_pixmap(matrix=pdf.Matrix(4.0, 4.0), clip=pdf.Rect(ax0, ay0, ax1, ay1), alpha=False)
                            arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape((pix.height, pix.width, 3))
                            pad = 4
                            series = _extract_raster_soa(arr[pad:-pad, pad:-pad], pl["axis"], pad=pad, box_wh=(pix.width, pix.height), cal=cal)
                    else:
                        bx0, by0, bx1, by1 = pl["img_box_px"]
                        pad = 5
                        crop = pl["img_arr"][by0 + pad:by1 - pad, bx0 + pad:bx1 - pad]
                        series = _extract_raster_soa(crop, pl["axis"], pad=pad, box_wh=(bx1 - bx0, by1 - by0), cal=cal)
                elif pl["source"] == "vector":
                    series = _extract_vector_series(page, pl["axis"], kind=pl["kind"])
                    if not series:
                        # Fallback to raster rendering if vector plot has no traceable stroke curves
                        ax0, ay0, ax1, ay1 = pl["axis"]
                        pix = page.get_pixmap(matrix=pdf.Matrix(4.0, 4.0), clip=pdf.Rect(ax0, ay0, ax1, ay1), alpha=False)
                        arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape((pix.height, pix.width, 3))[2:-2, 2:-2]
                        series = extract_raster_series_color_aware(arr, pl["axis"], pl["kind"], page=page, pad=2, box_wh=(pix.width, pix.height), cal=cal)
                else:
                    bx0, by0, bx1, by1 = pl["img_box_px"]
                    # Dynamically trim 2..6px border so thin-border CV plots keep VDS->0 steep knees while thick-border plots stay border-free
                    pl_l, pl_r, pl_t, pl_b = 2, 2, 2, 2
                    arr_box = pl["img_arr"][by0:by1, bx0:bx1]
                    if arr_box.size > 0:
                        g_box = arr_box.mean(axis=2)
                        while pl_l < 6 and pl_l < g_box.shape[1] // 4 and (g_box[:, pl_l] < 130).mean() > 0.55:
                            pl_l += 1
                        while pl_r < 6 and pl_r < g_box.shape[1] // 4 and (g_box[:, -1 - pl_r] < 130).mean() > 0.55:
                            pl_r += 1
                        while pl_t < 6 and pl_t < g_box.shape[0] // 4 and (g_box[pl_t, :] < 130).mean() > 0.55:
                            pl_t += 1
                        while pl_b < 6 and pl_b < g_box.shape[0] // 4 and (g_box[-1 - pl_b, :] < 130).mean() > 0.55:
                            pl_b += 1
                    pad = max(pl_l, pl_r, pl_t, pl_b) if pl["kind"] != "CV" else pl_l
                    crop = pl["img_arr"][by0 + pl_t:by1 - pl_b, bx0 + pl_l:bx1 - pl_r]
                    series = extract_raster_series_color_aware(crop, pl["axis"], pl["kind"], page=None, pad=pl_l, box_wh=(bx1 - bx0, by1 - by0), cal=cal)

                if not series:
                    summaries.append({
                        "page": pl["page"],
                        "kind": pl["kind"],
                        "source": pl["source"],
                        "figure": pl["figure"],
                        "status": "no_curves_traced",
                    })
                    continue

                # Smooth log-Y ID-VGS transfer curves via monotone cubic spline in (VGS, log10(ID)) space
                if pl["kind"] == "IDVG_TEMP" and cal.get("logy") and vendor_profile.get("cubic_spline_log_idvg", True):
                    is_r = (pl["source"] != "vector")
                    for s in series:
                        s["pts_pt"] = _smooth_log_idvg_cubic_spline(
                            s["pts_pt"], pl["axis"], cal["range"], cal["logx"], cal["logy"], is_raster=is_r
                        )

                plot_id += 1
                ov_name = f"{plot_id:02d}_{dev}_{pl['kind']}_p{pl['page']}.png"
                ov_path = out_dir / "overlays" / ov_name
                raw_path = out_dir / "raw" / ov_name
                crop_wh, axis_frac = _render_overlay(page, pl, series, ov_path, raw_png=raw_path)
                cx0, cy0, cx1, cy1 = pl["crop"]
                cw_pt = max(1e-6, cx1 - cx0)
                ch_pt = max(1e-6, cy1 - cy0)
                xn, yn = DEFAULT_XY.get(pl["kind"], ("X", "Y"))

                plot_rec_ids: list[str] = []
                for j, s in enumerate(series, 1):
                    pts_xy = _pt_to_data(s["pts_pt"], pl["axis"], cal["range"], cal["logx"], cal["logy"])
                    pts_frac = [[round((x - cx0) / cw_pt, 5), round((y - cy0) / ch_pt, 5)] for x, y in s["pts_pt"]]
                    rid = f"{plot_id:02d}.{j}"
                    plot_rec_ids.append(rid)
                    rec = {
                        "id": rid,
                        "plot_id": plot_id,
                        "model": dev,
                        "device": dev,
                        "family": pl["kind"],
                        "pdf_page": pl["page"],
                        "figure": pl["figure"],
                        "trace": s["label"],
                        "conditions": pl["cond"],
                        "x": xn,
                        "y": f"{s['label']}_pF" if pl["kind"] == "CV" else yn,
                        "scale": f"{'log10' if cal['logx'] else 'linear'}/{'log10' if cal['logy'] else 'linear'}",
                        "method": s["method"],
                        "point_count": len(pts_xy),
                        "points": pts_xy,
                        "points_frac": pts_frac,
                        "source_image": ov_name,
                        "raw_image": f"raw/{ov_name}",
                    }
                    records.append(rec)

                summaries.append({
                    "plot_id": plot_id,
                    "page": pl["page"],
                    "kind": pl["kind"],
                    "source": pl["source"],
                    "figure": pl["figure"],
                    "conditions": pl["cond"],
                    "range": cal["range"],
                    "logx": cal["logx"],
                    "logy": cal["logy"],
                    "x_cal": cal["x_status"],
                    "y_cal": cal["y_status"],
                    "series": [s["label"] for s in series],
                    "record_ids": plot_rec_ids,
                    "method": series[0]["method"],
                    "overlay": f"overlays/{ov_name}",
                    "raw_image": f"raw/{ov_name}",
                    "crop_wh": crop_wh,
                    "axis_frac": axis_frac,
                    "status": "ok",
                })
                cards_html.append(
                    f"<article><h3>#{plot_id} · {html.escape(pl['kind'])} · p.{pl['page']} ({html.escape(pl['source'])})</h3>"
                    f"<p>{html.escape(pl['figure'])} | 范围 X={cal['range'][0]}..{cal['range'][1]} ({cal['x_status']}), "
                    f"Y={cal['range'][2]}..{cal['range'][3]} ({cal['y_status']}) | 曲线：{html.escape('、'.join(s['label'] for s in series))}</p>"
                    f"<img src='overlays/{html.escape(ov_name)}' style='max-width:560px'></article>"
                )

    (out_dir / "曲线族逐点数据.json").write_text(json.dumps(records, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (out_dir / "auto_summary.json").write_text(json.dumps(summaries, ensure_ascii=False, indent=2), encoding="utf-8")
    html_doc = (
        "<!doctype html><html lang='zh-CN'><meta charset='utf-8'><title>自动曲线提取核对 · "
        + html.escape(dev)
        + "</title><style>body{font:14px/1.6 system-ui,'Microsoft YaHei',sans-serif;max-width:1200px;margin:20px auto;padding:0 16px}"
        "article{border:1px solid #d5e0dd;border-radius:8px;padding:12px 16px;margin:12px 0;background:#fff}</style>"
        f"<h1>{html.escape(dev)} 自动曲线识别核对（共 {len([s for s in summaries if s['status']=='ok'])} 图 / {len(records)} 条曲线）</h1>"
        + "\n".join(cards_html)
        + "</html>"
    )
    (out_dir / "index.html").write_text(html_doc, encoding="utf-8")
    return {"device": dev, "plots_ok": len([s for s in summaries if s["status"] == "ok"]), "series_count": len(records), "summaries": summaries, "records": records}
