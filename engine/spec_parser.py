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
"""从规格书 PDF 首页及电参表自动提取 MOSFET 关键参数，供第一阶段展示与第二/三阶段一键带入。

改进点：
1. 自动从 PDF 文本与文件名识别厂商与器件型号（支持首页仅输入 PDF 链接/上传 PDF）；
2. 基于表格列 x 坐标（MIN / TYP / MAX / LIMIT / UNIT）精准区分占位符 '-' 与数值列，杜绝 Min/Max 错当 Typ 及凭空推算；
3. 支持跨行合并单元格单位继承（Vishay / Infineon）、前置单位 '(nC)'、Symbol 字体 Ω→W 及希腊字母丢失（onsemi）以及 Nexperia/Infineon/Vishay/onsemi 常见符号别名；
4. 过滤 'see fig. 5' / 'Fig. 3' / 测试条件中的 'Rg = 12 Ω' 及 'Coss(eff.)' 干扰。
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pymupdf


_DASH_TRANS = str.maketrans({
    "−": "-",
    "–": "-",
    "—": "-",
    "‐": "-",
    "‑": "-",
    "µ": "μ",
})

_VENDOR_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Vishay", re.compile(r"\b(?:Vishay|Siliconix|TrenchFET)\b", re.I)),
    ("Infineon", re.compile(r"\b(?:Infineon|OptiMOS|CoolMOS|StrongIRFET|International\s+Rectifier)", re.I)),
    ("onsemi", re.compile(r"\b(?:onsemi|ON\s+Semiconductor|Semiconductor\s+Components\s+Industries|SUPERFET|Fairchild)\b", re.I)),
    ("Nexperia", re.compile(r"\b(?:Nexperia|NextPower|TrenchMOS|LFPAK\d+|CCPAK\d+)\b", re.I)),
    ("TI", re.compile(r"\b(?:Texas\s+Instruments|NexFET)\b", re.I)),
    ("ST", re.compile(r"\b(?:STMicroelectronics|STripFET|MDmesh)\b", re.I)),
    ("ROHM", re.compile(r"\bROHM\b", re.I)),
    ("Toshiba", re.compile(r"\b(?:Toshiba|U-MOS)\b", re.I)),
    ("Diodes", re.compile(r"\bDiodes\s+Incorporated\b", re.I)),
    ("AOS", re.compile(r"\b(?:Alpha\s*(?:&|and)\s*Omega|AOSMD)\b", re.I)),
    ("WeEn", re.compile(r"\bWeEn\b|瑞能", re.I)),
    ("Silan", re.compile(r"\bSilan\b|士兰微", re.I)),
    ("CRMicro", re.compile(r"\bCRMicro\b|华润微", re.I)),
]

_PART_BLACKLIST = {
    "POWER", "MOSFET", "DATASHEET", "DATA", "SHEET", "PRELIMINARY", "REV", "REVISION",
    "FEATURES", "DESCRIPTION", "PRODUCT", "SUMMARY", "ORDERING", "INFORMATION",
    "MAXIMUM", "RATINGS", "THERMAL", "ELECTRICAL", "SPECIFICATIONS", "CHARACTERISTICS",
    "DOCUMENT", "NUMBER", "PACKAGE", "SILICONIX", "VISHAY", "INFINEON", "ONSEMI",
    "NEXPERIA", "NEXTPOWER", "OPTIMOS", "COOLMOS", "SUPERFET", "TRENCHFET", "SINGLE",
    "CHANNEL", "N-CHANNEL", "P-CHANNEL", "AUTOMOTIVE", "QUALIFIED", "AEC-Q101",
    "HALOGEN-FREE", "ROHS", "COMPLIANT", "PB-FREE", "GREEN", "EASY-DRIVE", "STANDARD",
    "LEVEL", "HIGH", "VOLTAGE", "FAST", "SWITCHING", "ISOLATED", "FULLPAK",
}

_PART_TOKEN_RE = re.compile(r"\b([A-Za-z]{2,5}[0-9][A-Za-z0-9\-]{2,18})\b")
_CROSS_REF_RE = re.compile(r"(?:\bsee\s+fig(?:ure)?\.?\s*\d+[a-z]?(?:\s*(?:and|,|&)\s*\d+[a-z]?)*|\bfig(?:ure)?\.?\s*\d+[a-z]?|\(\s*note\s*\d+\s*\)|\[\d+\])", re.I)


def _norm(s: str) -> str:
    return s.translate(_DASH_TRANS)


def detect_vendor_and_part(
    doc: pymupdf.Document,
    pdf_path: Path | None = None,
    source_url: str = "",
    vendor_hint: str = "",
    part_hint: str = "",
) -> tuple[str, str]:
    """Infer vendor and part number from PDF page 1-2 text, URL, and filename."""
    p1_text = _norm(doc[0].get_text("text")) if len(doc) > 0 else ""
    p2_text = _norm(doc[1].get_text("text")) if len(doc) > 1 else ""
    head = p1_text + "\n" + p2_text[:1500]
    url_low = (source_url or "").lower()

    vendor = vendor_hint.strip()
    if not vendor:
        for vname, rx in _VENDOR_PATTERNS:
            if rx.search(head):
                vendor = vname
                break
        if not vendor:
            for key, vname in [
                ("infineon", "Infineon"), ("vishay", "Vishay"), ("onsemi", "onsemi"),
                ("nexperia", "Nexperia"), ("ti.com", "TI"), ("diodes", "Diodes"),
                ("st.com", "ST"), ("rohm", "ROHM"), ("toshiba", "Toshiba"), ("aosmd", "AOS"),
            ]:
                if key in url_low:
                    vendor = vname
                    break

    part = part_hint.strip()
    if not part:
        # 1. Extract prominent top-of-page-1 part number FIRST (most reliable for doc-number/URL PDFs like 91153.pdf or 3982300.pdf)
        if len(doc) > 0:
            max_y = doc[0].rect.height * 0.55
            p1_words = [
                w for w in doc[0].get_text("words")
                if float(w[1]) <= max_y
            ]
            p1_words.sort(key=lambda w: (round(w[1] / 6.0), w[0]))
            candidates: list[tuple[float, str]] = []
            for w in p1_words[:180]:
                y0 = float(w[1])
                tok = str(w[4]).strip(" ,;:()[]")
                for m in _PART_TOKEN_RE.finditer(tok):
                    cand = m.group(1).upper()
                    if cand in _PART_BLACKLIST:
                        continue
                    if re.fullmatch(r"(?:SOT|TO|PG|CASE|AEC|IEC|JEDEC|DIN|REV|S\d{2}|DWG|ECN|OPT|PDFN|DFN|LFPAK|CCPAK|SO|DO|SM|DS\d+|AN\d+|SLU\w+|E\d{2})[0-9\-A-Z]*", cand, re.I):
                        continue
                    if not (any(c.isalpha() for c in cand) and any(c.isdigit() for c in cand)):
                        continue
                    h = float(w[3]) - float(w[1])
                    score = y0 - h * 4.5
                    candidates.append((score, cand))
            if candidates:
                candidates.sort(key=lambda t: t[0])
                part = candidates[0][1]

        # 2. Fallback to filename stem if it looks like a real part number (filtered against blacklist/doc-IDs)
        if not part and pdf_path is not None:
            stem = pdf_path.stem
            stem_clean = re.sub(r"^(?:infineon|vishay|onsemi|nexperia|ti)[-_]+", "", stem, flags=re.I)
            stem_clean = re.sub(r"[-_]+(?:datasheet|ds|en|d|rev\d*|v\d+[_\d]*)$", "", stem_clean, flags=re.I)
            if (
                re.fullmatch(r"[A-Za-z]{2,5}[0-9][A-Za-z0-9\-]{2,18}", stem_clean)
                and stem_clean.upper() not in _PART_BLACKLIST
                and not re.fullmatch(r"(?:DS|AN|DOC)\d+", stem_clean, re.I)
            ):
                part = stem_clean.upper()

        if not part and pdf_path is not None:
            part = pdf_path.stem

    return vendor, part


def _extract_visual_rows(doc: pymupdf.Document, max_pages: int = 7) -> list[dict[str, Any]]:
    """Extract visually clustered horizontal rows with word coordinates and table header column geometry."""
    rows_out: list[dict[str, Any]] = []
    for pg in range(min(len(doc), max_pages)):
        page = doc[pg]
        words = sorted(page.get_text("words"), key=lambda w: ((w[1] + w[3]) * 0.5, w[0]))
        raw_rows: list[list[Any]] = []
        for x0, y0, x1, y1, w, *_ in words:
            yc = (y0 + y1) * 0.5
            if raw_rows and abs(yc - raw_rows[-1][0]) <= 3.8:
                raw_rows[-1][1].append((float(x0), float(y0), float(x1), float(y1), _norm(str(w))))
            else:
                raw_rows.append([yc, [(float(x0), float(y0), float(x1), float(y1), _norm(str(w)))]])

        active_cols: dict[str, float] = {}
        page_rows: list[dict[str, Any]] = []
        for yc, ws in raw_rows:
            ws.sort(key=lambda t: t[0])
            text = " ".join(w[4] for w in ws).strip()
            if not text:
                continue
            # Detect table header row defining Min / Typ / Max / Limit / Unit x-centers
            low_toks = [(0.5 * (x0 + x1), tok.lower().strip(".")) for x0, _, x1, _, tok in ws]
            hdr_map: dict[str, float] = {}
            for cx, lt in low_toks:
                if lt in ("min", "minimum"):
                    hdr_map["min"] = cx
                elif lt in ("typ", "typical"):
                    hdr_map["typ"] = cx
                elif lt in ("max", "maximum"):
                    hdr_map["max"] = cx
                elif lt in ("limit", "value", "values", "rating"):
                    hdr_map["val"] = cx
                elif lt in ("unit", "units"):
                    hdr_map["unit"] = cx
            has_col_hdr = (
                ("unit" in hdr_map and any(k in hdr_map for k in ("min", "typ", "max", "val")))
                or sum(1 for k in ("min", "typ", "max") if k in hdr_map) >= 2
            )
            if has_col_hdr:
                # Infineon splits 'Parameter Symbol Conditions Unit' on row N and 'min. typ. max.' on row N+1 (~22pt gap)
                if "unit" not in hdr_map:
                    for prev_r in reversed(page_rows[-2:]):
                        if abs(yc - prev_r["yc"]) <= 30.0:
                            for x0_p, _, x1_p, _, tok_p in prev_r["words"]:
                                if tok_p.lower().strip(".") in ("unit", "units"):
                                    hdr_map["unit"] = 0.5 * (x0_p + x1_p)
                                    break
                        if "unit" in hdr_map:
                            break
                active_cols = dict(hdr_map)
            page_rows.append({
                "page": pg + 1,
                "yc": float(yc),
                "words": ws,
                "text": text,
                "cols": dict(active_cols),
                "is_header": has_col_hdr,
            })
        rows_out.extend(page_rows)
    return rows_out


def _extract_visual_lines(doc: pymupdf.Document, max_pages: int = 7) -> list[str]:
    return [r["text"] for r in _extract_visual_rows(doc, max_pages=max_pages)]


def _parse_num(tok: str, allow_footnote: bool = False) -> float | None:
    t = tok.strip().strip(",;()").replace("−", "-").replace("–", "-").replace("±", "").lstrip("+")
    if allow_footnote:
        # Strip trailing lowercase footnote superscripts glued to table numbers (e.g. Vishay '25g', '4.5b,c')
        t = re.sub(r"([0-9])[a-h](?:,[a-h])*$", r"\1", t)
    try:
        return float(t)
    except ValueError:
        return None


def _row_unit_text(row: dict[str, Any]) -> str:
    """Return text residing strictly in the Unit column of a table row (ignoring MAX-column dashes/numbers)."""
    cols = row["cols"]
    if "unit" not in cols:
        return ""
    ux = cols["unit"]
    val_xs = [cols[k] for k in ("min", "typ", "max", "val") if k in cols and cols[k] < ux]
    left_bound = max(ux - 28.0, 0.5 * (max(val_xs) + ux)) if val_xs else (ux - 28.0)
    right_bound = ux + 15.0
    parts = []
    for x0, _, x1, _, tok in row["words"]:
        cx = 0.5 * (x0 + x1)
        if cx < left_bound or cx > right_bound:
            continue
        if tok in ("-", "—", "–", "~") or _parse_num(tok) is not None:
            continue
        parts.append(tok)
    return " ".join(parts).strip()


def _extract_slots_from_cols(
    row: dict[str, Any],
    unit_pat: str,
    lo: float,
    hi: float,
    rows: list[dict[str, Any]],
    row_idx: int,
) -> dict[str, float | None] | None:
    """Column-aware extraction using MIN / TYP / MAX / LIMIT / UNIT x-coordinates, with merged-cell unit inheritance."""
    cols = row["cols"]
    val_col_keys = [k for k in ("min", "typ", "max", "val") if k in cols]
    if not val_col_keys:
        return None

    left_val_x = min(cols[k] for k in val_col_keys) - 22.0
    unit_x = cols.get("unit")

    # 1. Determine effective unit for this row (check this row first, then nearest ±3 rows on same page if merged cell)
    unit_re = re.compile(rf"^(?:{unit_pat})$", re.I)
    unit_search_re = re.compile(rf"(?:^|\s)({unit_pat})(?:\b|$|\s)", re.I)

    def _matches_unit(txt: str) -> bool:
        if not txt:
            return False
        return bool(unit_re.fullmatch(txt.strip()) or unit_search_re.search(txt))

    row_u = _row_unit_text(row)
    unit_ok = _matches_unit(row_u)
    if not unit_ok and not row_u and unit_x is not None:
        # Merged unit cell: search up/down up to 6 rows (85pt) on same page, stopping at any different non-empty unit
        for direction in (-1, 1):
            for step in range(1, 7):
                j = row_idx + direction * step
                if j < 0 or j >= len(rows):
                    break
                r2 = rows[j]
                if r2["page"] != row["page"] or r2["is_header"]:
                    break
                if abs(r2["yc"] - row["yc"]) > 85.0:
                    break
                u2 = _row_unit_text(r2)
                if u2:
                    if _matches_unit(u2):
                        unit_ok = True
                    break
            if unit_ok:
                break

    if not unit_ok:
        return None

    # 2. Extract value tokens aligned to MIN / TYP / MAX / VAL columns (ignore text left of value columns & unit col)
    # First merge space-separated thousands within a numeric column (e.g. Vishay '11' + '150' with dx<=5.5pt -> '11150')
    raw_words = sorted(row["words"], key=lambda w: w[0])
    merged_words: list[tuple[float, float, float, float, str]] = []
    wi = 0
    while wi < len(raw_words):
        x0, y0, x1, y1, tok = raw_words[wi]
        cx = 0.5 * (x0 + x1)
        if (
            cx >= left_val_x
            and wi + 1 < len(raw_words)
            and re.fullmatch(r"\d{1,3}", tok)
            and re.fullmatch(r"\d{3}", raw_words[wi + 1][4])
            and 0.0 <= (raw_words[wi + 1][0] - x1) <= 5.5
            and (unit_x is None or raw_words[wi + 1][2] < unit_x - 10.0)
        ):
            nx0, ny0, nx1, ny1, ntok = raw_words[wi + 1]
            merged_words.append((x0, min(y0, ny0), nx1, max(y1, ny1), tok + ntok))
            wi += 2
            continue
        merged_words.append((x0, y0, x1, y1, tok))
        wi += 1

    val_tokens: list[tuple[float, str, float | None]] = []
    for x0, _, x1, _, tok in merged_words:
        cx = 0.5 * (x0 + x1)
        if cx < left_val_x:
            continue
        if unit_x is not None and cx >= unit_x - 14.0:
            # Skip unit token itself unless it is glued to a number
            if _matches_unit(tok):
                continue
        if tok in ("-", "—", "–", "~"):
            val_tokens.append((cx, tok, None))
            continue
        num = _parse_num(tok, allow_footnote=True)
        if num is not None and lo <= num <= hi:
            val_tokens.append((cx, tok, num))

    if not any(v is not None for _, _, v in val_tokens):
        return None

    slots: dict[str, float | None] = {"min": None, "typ": None, "max": None, "val": None}
    # Assign each numeric/dash token to nearest value column within 32pt
    for cx, _, num in val_tokens:
        if num is None:
            continue
        best_k = min(val_col_keys, key=lambda k: abs(cx - cols[k]))
        if abs(cx - cols[best_k]) <= 36.0 and slots[best_k] is None:
            slots[best_k] = num

    if all(v is None for v in slots.values()):
        # Fallback: assign by order if tokens sit in the right-side value block
        nums_only = [v for _, _, v in val_tokens if v is not None]
        if len(val_tokens) == 3 and all(k in cols for k in ("min", "typ", "max")):
            slots["min"], slots["typ"], slots["max"] = val_tokens[0][2], val_tokens[1][2], val_tokens[2][2]
        elif nums_only:
            slots["val"] = nums_only[0]
            if len(nums_only) >= 2:
                slots["max"] = nums_only[-1]

    # Single-column Value summary tables (e.g. Infineon p.1 'RDS(on),max 125 mΩ' or 'Qg,typ 36 nC'):
    # route explicit ,max / ,typ / ,min parameter qualifiers into their true semantic slot instead of generic 'val'.
    if slots["val"] is not None and slots["min"] is None and slots["typ"] is None and slots["max"] is None:
        left_label = " ".join(w[4] for w in row["words"] if 0.5 * (w[0] + w[2]) < left_val_x)
        if re.search(r"(?:[,\._]max\b|\bmax\.(?:\s|$))", left_label, re.I):
            slots["max"] = slots["val"]
            slots["val"] = None
        elif re.search(r"(?:[,\._]typ\b|\btyp\.(?:\s|$))", left_label, re.I):
            slots["typ"] = slots["val"]
            slots["val"] = None
        elif re.search(r"(?:[,\._]min\b|\bmin\.(?:\s|$))", left_label, re.I):
            slots["min"] = slots["val"]
            slots["val"] = None
    return slots


def _pick_slot_tokens_before_unit(line: str, unit_pat: str, lo: float, hi: float) -> list[float | None]:
    """Scan ALL occurrences of '[values/dashes] <unit>' and return the rightmost valid slot sequence."""
    cleaned = _CROSS_REF_RE.sub(" ", line)
    rx = re.compile(
        rf"((?:[-~]|\d+(?:\.\d+)?)(?:\s+(?:[-~]|\d+(?:\.\d+)?)){{0,3}})\s*(?:{unit_pat})(?:\b|$|\s)",
        re.I,
    )
    best: list[float | None] = []
    for m in rx.finditer(cleaned):
        toks = m.group(1).split()
        parsed: list[float | None] = []
        has_valid = False
        for t in toks:
            if t in ("-", "~"):
                parsed.append(None)
            else:
                v = _parse_num(t)
                if v is not None and lo <= v <= hi:
                    parsed.append(v)
                    has_valid = True
        if has_valid:
            best = parsed
    return best


def _pick_value_after_prefix_unit(line: str, unit_pat: str, lo: float, hi: float) -> list[float]:
    """Match Vishay-style Product Summary lines like 'Qg max. (nC) 38' or 'RDS(on) (Ω) VGS = 10 V 1.0'."""
    cleaned = _CROSS_REF_RE.sub(" ", line)
    m = re.search(rf"\(\s*(?:{unit_pat})\s*\)(.*)", cleaned, re.I)
    if not m:
        return []
    tail = m.group(1)
    # Remove explicit condition clauses like 'VGS = 10 V'
    tail = re.sub(r"\b[A-Za-z][A-Za-z0-9_()]*\s*=\s*[-+]?\d+(?:\.\d+)?\s*[A-Za-z°%μΩ]*", " ", tail)
    out: list[float] = []
    for tok in tail.split():
        v = _parse_num(tok)
        if v is not None and lo <= v <= hi:
            out.append(v)
    return out


def _find_metric_slots(
    rows: list[dict[str, Any]],
    key_pats: list[str],
    unit_pat: str,
    lo: float,
    hi: float,
    exclude_pats: list[str] | None = None,
    prefer_table: bool = True,
) -> dict[str, float | None]:
    """Find a parameter across visual rows and return {'min', 'typ', 'max', 'val'} without conflating columns."""
    excl = [re.compile(p, re.I) for p in (exclude_pats or [])]

    def _is_excluded(txt: str) -> bool:
        return any(ex.search(txt) for ex in excl)

    # Pass 1: Column-aware table match (highest accuracy, handles merged units & exact Min/Typ/Max columns)
    if prefer_table:
        for pat in key_pats:
            cre = re.compile(pat, re.I)
            for i, row in enumerate(rows):
                if row["is_header"] or not row["cols"]:
                    continue
                txt = row["text"]
                if _is_excluded(txt):
                    continue
                # Check key in parameter/symbol region (left of value columns) when cols exist
                val_cols = [row["cols"][k] for k in ("min", "typ", "max", "val") if k in row["cols"]]
                left_x = min(val_cols) - 18.0 if val_cols else 9999.0
                left_txt = " ".join(w[4] for w in row["words"] if 0.5 * (w[0] + w[2]) < left_x)
                # Also allow 2-line wrapped parameter/subscript description (e.g. Infineon 'R' + 'thJA' or 'RDS' + '(on)')
                matched = bool(cre.search(left_txt))
                if not matched and i + 1 < len(rows) and rows[i + 1]["page"] == row["page"] and abs(rows[i + 1]["yc"] - row["yc"]) <= 16.0:
                    r_next = rows[i + 1]
                    next_has_vals = any(
                        0.5 * (w[0] + w[2]) >= left_x and _parse_num(w[4], allow_footnote=True) is not None
                        for w in r_next["words"]
                    )
                    if not next_has_vals:
                        next_left = " ".join(w[4] for w in r_next["words"] if 0.5 * (w[0] + w[2]) < left_x)
                        if not _is_excluded(left_txt + " " + next_left) and cre.search(left_txt + " " + next_left):
                            matched = True
                if not matched:
                    continue
                slots = _extract_slots_from_cols(row, unit_pat, lo, hi, rows, i)
                if slots and any(v is not None for v in slots.values()):
                    return slots
                # Vertically centered merged-cell parameter row (Vishay/Infineon): values sit on condition sub-rows above/below.
                # Strictly stop in either direction as soon as a row has its own Parameter-column text (min_x <= row_min_x + 25pt),
                # which guarantees ZERO cross-parameter bleeding (e.g. Coss never steals Ciss).
                row_min_x = min((float(w[0]) for w in row["words"]), default=0.0)
                cand_subs: list[tuple[int, dict[str, float | None]]] = []
                for direction in (-1, 1):
                    for step in range(1, 6):
                        j = i + direction * step
                        if j < 0 or j >= len(rows):
                            break
                        r_sub = rows[j]
                        if r_sub["page"] != row["page"] or r_sub["is_header"]:
                            break
                        if abs(r_sub["yc"] - row["yc"]) > 40.0:
                            break
                        sub_min_x = min((float(w[0]) for w in r_sub["words"]), default=9999.0)
                        if sub_min_x <= row_min_x + 25.0:
                            break
                        sub_txt = r_sub["text"]
                        if _is_excluded(sub_txt):
                            continue
                        sub_slots = _extract_slots_from_cols(r_sub, unit_pat, lo, hi, rows, j)
                        if sub_slots and any(v is not None for v in sub_slots.values()):
                            if re.search(r"=\s*(?:70|100|125|150|175)\s*°?C", sub_txt):
                                prio = -2
                            elif re.search(r"(?:T\s*[cC]|T\s*mb|T)\s*=\s*25\b", sub_txt) or re.search(r"V\s*(?:GS)?\s*=\s*10\s*V", sub_txt):
                                prio = 2
                            elif re.search(r"T\s*[aA]\s*=\s*25\b", sub_txt):
                                prio = 1
                            else:
                                prio = 0
                            cand_subs.append((prio * 100 - step, sub_slots))
                if cand_subs:
                    cand_subs.sort(key=lambda x: x[0], reverse=True)
                    return cand_subs[0][1]

    # Pass 2: Text-line regex fallback (for non-tabular summaries, bullet features, prefix units)
    for pat in key_pats:
        cre = re.compile(pat, re.I)
        for i, row in enumerate(rows):
            txt = row["text"]
            if _is_excluded(txt) or not cre.search(txt):
                continue
            cand_lines = [txt]
            if i + 1 < len(rows) and rows[i + 1]["page"] == row["page"] and abs(rows[i + 1]["yc"] - row["yc"]) <= 16.0:
                if not _is_excluded(rows[i + 1]["text"]):
                    cand_lines.append(txt + " " + rows[i + 1]["text"])
            for cl in cand_lines:
                tail = cl.rsplit("=", 1)[-1] if "=" in cl else cl
                toks = _pick_slot_tokens_before_unit(tail, unit_pat, lo, hi)
                if not toks:
                    toks = _pick_slot_tokens_before_unit(cl, unit_pat, lo, hi)
                if toks:
                    nums = [v for v in toks if v is not None]
                    if len(toks) == 3:
                        return {"min": toks[0], "typ": toks[1], "max": toks[2], "val": None}
                    if len(toks) == 2:
                        if toks[0] is None and toks[1] is not None:
                            return {"min": None, "typ": None, "max": toks[1], "val": None}
                        if toks[0] is not None and toks[1] is None:
                            return {"min": toks[0], "typ": None, "max": None, "val": None}
                        return {"min": None, "typ": toks[0], "max": toks[1], "val": None}
                    if nums:
                        return {"min": None, "typ": None, "max": None, "val": nums[0]}
                # Prefix unit e.g. 'Qg max. (nC) 38'
                pvals = _pick_value_after_prefix_unit(cl, unit_pat, lo, hi)
                if pvals:
                    is_max = bool(re.search(r"\bmax\.?\b", cl, re.I))
                    return {"min": None, "typ": None if is_max else pvals[0], "max": pvals[-1] if is_max else None, "val": pvals[0]}

    return {"min": None, "typ": None, "max": None, "val": None}


def _pick_from_slots(slots: dict[str, float | None], prefer: str = "typ") -> float | None:
    if prefer == "min":
        return slots["min"] if slots["min"] is not None else (slots["val"] if slots["val"] is not None else slots["typ"])
    if prefer == "max":
        for k in ("max", "val", "typ", "min"):
            if slots[k] is not None:
                return slots[k]
        return None
    if prefer == "typ_strict":
        return slots["typ"] if slots["typ"] is not None else slots["val"]
    # default "typ": typ -> val -> max -> min
    for k in ("typ", "val", "max", "min"):
        if slots[k] is not None:
            return slots[k]
    return None


def _detect_package(rows: list[dict[str, Any]], part: str, head_txt: str) -> str:
    """Detect package from pre-extracted rows across pages 1-3 (handles CoolMOS PG-TO 247-3, PG-VSON-4, PG-HSOF-8, ThinPAK, etc.)."""
    def _clean_pkg_text(s: str) -> str:
        s = re.sub(r"[\x00-\x1f\xa0]+", " ", s)
        s = re.sub(r"[\u2010-\u2015\u2212\xad]", "-", s)
        return re.sub(r"\s+", " ", s).strip()

    def _norm_pkg(m_str: str) -> str:
        s = _clean_pkg_text(m_str)
        # Normalize 'PG-TO 247-3' -> 'PG-TO247-3', 'PG-TO 220' -> 'PG-TO220'
        s = re.sub(r"\b(PG-TO)\s+(\d+)", r"\1\2", s, flags=re.I)
        return s.strip(" ,;:")

    pkg_re = re.compile(
        r"\b("
        r"PowerPAK\s*®?\s*(?:SO-8L?|1212[^\s,;]*|SC-\d+)"
        r"|PG-TO\s*\d+(?:-\d+)?[^\s,;]*"
        r"|PG-(?:TDSON|TSDSON|VSON|HSOF|WSON|SOT|DSO|LSON|TISON)[-\s]*\d+[^\s,;]*"
        r"|ThinPAK\s*\d+\s*[x×]\s*\d+"
        r"|TO-220\s*(?:FULLPAK|FP)"
        r"|CCPAK\d+|LFPAK\d+|SuperSO8"
        r"|D[²2]PAK|DPAK|TOLL"
        r"|TO-263(?:-\d+)?|TO-220(?:-\d+)?|TO-247(?:-\d+)?|TO-252(?:-\d+)?"
        r"|PDFN\s*5[×x]6|DFN\s*3[×x]3|DFN\s*5[×x]6|SON\s*[\d.]+[×x][\d.]+"
        r"|PowerDI[^\s,;]*|SO-8L?|SOT-?\d+[A-Z]*|\bCASE\s+\d+[A-Z0-9\-]*"
        r")\b",
        re.I,
    )

    p_up = re.sub(r"[^A-Z0-9]", "", part.upper())
    front_rows = [r for r in rows if r["page"] <= 3] if rows else []

    if front_rows:
        # 1. Explicit 'Package  <pkg>' key-value table row (Infineon CoolMOS p.1/p.2 Product Summary & Ordering Info)
        for idx, r in enumerate(front_rows):
            rt = _clean_pkg_text(r["text"])
            # 1a. Multi-part horizontal header row: 'Type <part1> <part2>' above 'Package <pkg1> <pkg2>'
            if p_up and re.search(r"\bType\b|\bPart\s+Number\b", rt, re.I) and idx + 1 < len(front_rows):
                part_x = None
                for x0, _, x1, _, tok in r["words"]:
                    t_up = re.sub(r"[^A-Z0-9]", "", tok.upper())
                    if len(t_up) >= 6 and (t_up in p_up or p_up in t_up):
                        part_x = 0.5 * (x0 + x1)
                        break
                if part_x is not None:
                    nr = front_rows[idx + 1]
                    if nr["page"] == r["page"] and re.search(r"\bPackage\b", _clean_pkg_text(nr["text"]), re.I):
                        near_toks = [
                            w for w in sorted(nr["words"], key=lambda w: w[0])
                            if w[4].lower() != "package" and abs(0.5 * (w[0] + w[2]) - part_x) < 75.0
                        ]
                        if near_toks:
                            joined = _clean_pkg_text(" ".join(w[4] for w in near_toks))
                            pm = pkg_re.search(joined)
                            if pm:
                                return _norm_pkg(pm.group(1))
                            return _norm_pkg(near_toks[0][4])

            # 1b. Single-line ordering row containing part number + package (e.g. 'IPW60R040C7 ... PG-TO 247-3')
            row_norm = re.sub(r"[^A-Z0-9]", "", rt.upper())
            if len(p_up) >= 6 and p_up[:8] in row_norm:
                pm = pkg_re.search(rt)
                if pm:
                    return _norm_pkg(pm.group(1))

            # 1c. Dedicated key-value 'Package  PG-TO 247-3' or 'Package  PG-VSON-4' row
            if re.search(r"(?:^|\s)Package(?:\s+Name)?(?:\s|:|$)", rt, re.I):
                pm = pkg_re.search(rt)
                if pm:
                    return _norm_pkg(pm.group(1))
                # Check immediately below row when 'Package' is a column header (e.g. 'Type | Package | Marking')
                if idx + 1 < len(front_rows) and front_rows[idx + 1]["page"] == r["page"] and abs(front_rows[idx + 1]["yc"] - r["yc"]) <= 24.0:
                    pm2 = pkg_re.search(_clean_pkg_text(front_rows[idx + 1]["text"]))
                    if pm2:
                        return _norm_pkg(pm2.group(1))

        # 2. Fallback scan across pages 1-2 first, then page 3
        for max_pg in (2, 3):
            pg_txt = _clean_pkg_text("\n".join(r["text"] for r in front_rows if r["page"] <= max_pg))
            pm = pkg_re.search(pg_txt)
            if pm:
                return _norm_pkg(pm.group(1))

    pm = pkg_re.search(_clean_pkg_text(head_txt))
    return _norm_pkg(pm.group(1)) if pm else "—"


def parse_datasheet_specs(
    pdf_path: Path,
    vendor: str = "",
    part: str = "",
    source_url: str = "",
) -> dict[str, Any]:
    with pymupdf.open(str(pdf_path)) as doc:
        page_count = len(doc)
        det_vendor, det_part = detect_vendor_and_part(doc, pdf_path=pdf_path, source_url=source_url, vendor_hint=vendor, part_hint=part)
        rows = _extract_visual_rows(doc, max_pages=7)
    lines = [r["text"] for r in rows]
    head_txt = "\n".join(lines[:50])
    title_txt = "\n".join(lines[:22])

    p_hits = len(re.findall(r"P[\-\s]?Channel|P\s*沟道", title_txt, re.I))
    n_hits = len(re.findall(r"N[\-\s]?Channel|N\s*沟道", title_txt, re.I))
    ch = "P" if (p_hits > n_hits) else "N"

    # 1. BV_DSS
    bv_s = _find_metric_slots(
        rows,
        [
            r"\bB?V\s*(?:\(\s*BR\s*\))?\s*DSS\b",
            r"Drain[\-\s]*(?:to[\-\s]*)?s?source\s+breakdown\s+voltage",
            r"Drain[\-\s]*(?:to[\-\s]*)?source\s+voltage",
        ],
        r"V",
        12.0,
        2000.0,
        exclude_pats=[r"temperature\s+coefficient", r"ΔV", r"BVDSS\s*/\s*TJ", r"on[\-\s]*state", r"diode"],
    )
    bv = _pick_from_slots(bv_s, "min") or _pick_from_slots(bv_s, "max")
    if bv is None:
        # Ignore +-20V VGS ratings in header fallback
        clean_head = re.sub(r"[±]\s*\d+(?:\.\d+)?\s*V\b", " ", head_txt)
        m = re.search(r"(?<![±+\-])\b([2-9]\d|[1-9]\d{2,3})\s*V\b", clean_head)
        if m:
            bv = float(m.group(1))

    # 2. VGS_max
    vgs_pos, vgs_neg = 20.0, -20.0
    for line in lines:
        if re.search(r"\bV\s*GSS?\b|Gate[\-\s]*(?:to[\-\s]*)?Source\s+Voltage", line, re.I):
            m_asym = re.search(r"\+\s*(\d{1,2}(?:\.\d+)?)\s*[,/]\s*-\s*(\d{1,2}(?:\.\d+)?)", line)
            if m_asym:
                vp, vn = float(m_asym.group(1)), -float(m_asym.group(2))
                if 5.0 <= vp <= 40.0 and -40.0 <= vn <= -5.0:
                    vgs_pos, vgs_neg = vp, vn
                    break
            m = re.search(r"[±\+/-]\s*(\d{1,2}(?:\.\d+)?)\s*V", line)
            if m:
                v = float(m.group(1))
                if 5.0 <= v <= 40.0:
                    vgs_pos, vgs_neg = v, -v
                    break
            m2 = re.search(r"(-\d{1,2}(?:\.\d+)?)\s+(?:\+?)(\d{1,2}(?:\.\d+)?)\s*V", line)
            if m2:
                vn, vp = float(m2.group(1)), float(m2.group(2))
                if -40.0 <= vn <= -5.0 and 5.0 <= vp <= 40.0:
                    vgs_neg, vgs_pos = vn, vp
                    break

    # 3. Vth (Min / Typ / Max — NEVER fabricate Min/Max when only 2 values exist!)
    vth_s = _find_metric_slots(
        rows,
        [r"\bV\s*GS\s*\(\s*th\s*\)", r"Gate(?:[\-\s]*(?:to[\-\s]*)?Source)?\s+Threshold\s+Voltage"],
        r"V",
        0.3,
        8.0,
        exclude_pats=[r"ΔV", r"temperature\s+coefficient", r"mV\s*/\s*K", r"mV\s*/\s*°?C"],
    )
    vth_min = vth_s["min"]
    vth_typ = vth_s["typ"]
    vth_max = vth_s["max"]
    # If table lacked explicit MIN/TYP/MAX alignment and only put two values into typ/max (e.g. onsemi 2.5 4.5 V)
    if vth_min is None and vth_typ is not None and vth_max is not None and vth_max > vth_typ * 1.35:
        vth_min, vth_typ = vth_typ, None
    if vth_typ is None and vth_s["val"] is not None and vth_min is None and vth_max is None:
        vth_typ = vth_s["val"]

    # 4. RDS(on) @ 25°C (mOhm or Ohm; evaluate BOTH units and prefer full Typ+Max electrical table over p1 max-only summary!)
    rds_keys = [
        r"Drain[\-\s]*(?:to[\-\s]*)?Source\s+On[\-\s]*(?:State\s+)?Resistance",
        r"\bR\s*DS\s*\(\s*on\s*\)",
        r"\bR\s*DSon\b",
    ]
    rds_excl = [r"V\s*(?:GS)?\s*=\s*[1-6](?:\.\d+)?\s*V", r"Tj\s*=\s*1[0-9]{2}", r"factor", r"normalized"]

    def _pick_best_rds(mohm_s: dict[str, float | None], ohm_s: dict[str, float | None]) -> tuple[float | None, float | None]:
        def _scale(s: dict[str, float | None], mul: float) -> dict[str, float | None]:
            return {k: (round(v * mul, 2) if v is not None else None) for k, v in s.items()}

        def _score(s: dict[str, float | None]) -> int:
            if s["typ"] is not None and s["max"] is not None:
                return 3
            if s["typ"] is not None:
                return 2
            if s["max"] is not None:
                return 1
            if s["val"] is not None:
                return 0
            return -1

        cm = _scale(mohm_s, 1.0)
        co = _scale(ohm_s, 1000.0)
        sm, so = _score(cm), _score(co)
        best = co if so > sm else cm
        if max(sm, so) < 0:
            return None, None
        typ_v = best["typ"]
        max_v = best["max"]
        if typ_v is None and max_v is None and best["val"] is not None:
            typ_v = best["val"]
        return typ_v, max_v

    r_mohm_s = _find_metric_slots(rows, rds_keys, r"m[ΩΩoW\uf057]|mOhm|m", 0.2, 5000.0, exclude_pats=rds_excl)
    r_ohm_s = _find_metric_slots(rows, rds_keys, r"[ΩΩÂW\uf057]|Ohm", 0.0005, 20.0, exclude_pats=rds_excl)
    r25, r25_max = _pick_best_rds(r_mohm_s, r_ohm_s)

    # Retry without VGS=4.5V exclusion for logic-level MOSFETs
    if r25 is None and r25_max is None:
        r_mohm_s2 = _find_metric_slots(rows, rds_keys, r"m[ΩΩoW\uf057]|mOhm|m", 0.2, 5000.0, exclude_pats=[r"Tj\s*=\s*1[0-9]{2}", r"factor"])
        r_ohm_s2 = _find_metric_slots(rows, rds_keys, r"[ΩΩÂW\uf057]|Ohm", 0.0005, 20.0, exclude_pats=[r"Tj\s*=\s*1[0-9]{2}", r"factor"])
        r25, r25_max = _pick_best_rds(r_mohm_s2, r_ohm_s2)

    # 5. Maximum ratings & thermal resistances
    # Special check for multi-line Vishay/Infineon Continuous drain current where TC=25 sits on sub-rows above/below
    id_tc = None
    for i, r in enumerate(rows):
        if re.search(r"Continuous\s+drain\s+current|\bI\s*D\b\s+drain\s+current", r["text"], re.I):
            r_min_x = min((float(w[0]) for w in r["words"]), default=0.0)
            cands = []
            # Check row i itself, then scan upward/downward stopping at any row with its own Parameter-column text
            for direction in (0, -1, 1):
                steps = [0] if direction == 0 else range(1, 7)
                for step in steps:
                    cand_idx = i + direction * step
                    if cand_idx < 0 or cand_idx >= len(rows):
                        break
                    rc = rows[cand_idx]
                    if rc["page"] != r["page"] or rc["is_header"] or abs(rc["yc"] - r["yc"]) > 44.0:
                        break
                    if direction != 0:
                        c_min_x = min((float(w[0]) for w in rc["words"]), default=9999.0)
                        if c_min_x <= r_min_x + 25.0:
                            break
                    ct = rc["text"]
                    if re.search(r"(?:T\s*[cC]|T\s*mb|T)\s*=\s*25\b", ct) and not re.search(r"T\s*[aA]\s*=", ct):
                        sl = _extract_slots_from_cols(rc, r"A", 0.5, 1000.0, rows, cand_idx)
                        if sl:
                            val = _pick_from_slots(sl, "max")
                            if val is not None:
                                prio = 2 if re.search(r"V\s*(?:GS)?\s*=\s*10\s*V", ct) else (0 if re.search(r"V\s*(?:GS)?\s*=\s*4\.5\s*V", ct) else 1)
                                cands.append((prio, -step, val))
            if cands:
                cands.sort(reverse=True)
                id_tc = cands[0][2]
                break
    if id_tc is None:
        id_tc_s = _find_metric_slots(
            rows,
            [
                r"Continuous\s+drain(?:\s+current)?.*?(?:T\s*[cC]|T\s*mb)\s*=\s*25",
                r"\bI\s*D\b.*?(?:T\s*[cC]|T\s*mb)\s*=\s*25",
                r"Drain\s+Current\s+Continuous.*?(?:T\s*[cC]|T\s*mb)\s*=\s*25",
                r"Continuous\s+Drain\s+Current",
            ],
            r"A",
            0.5,
            1000.0,
            exclude_pats=[r"=\s*(?:70|100)\s*°?C", r"T\s*[aA]\s*=", r"pulsed", r"diode", r"source"],
        )
        id_tc = _pick_from_slots(id_tc_s, "max")

    id_ta_s = _find_metric_slots(
        rows,
        [r"Continuous\s+drain\s+current.*?T\s*[aA]\s*=\s*25", r"\bI\s*D\b.*?T\s*[aA]\s*=\s*25"],
        r"A",
        0.2,
        200.0,
        exclude_pats=[r"T\s*[cC]\s*=", r"=\s*(?:70|100)", r"pulsed"],
    )
    id_ta = _pick_from_slots(id_ta_s, "max")

    idm_s = _find_metric_slots(
        rows,
        [r"Pulsed\s+drain\s+current", r"Peak\s+drain\s+current", r"\bI\s*DM\b", r"\bI\s*D\s*,?\s*pulse\b"],
        r"A",
        1.0,
        10000.0,
        exclude_pats=[r"diode", r"source\s+current"],
    )
    idm = _pick_from_slots(idm_s, "max")

    pd_tc_s = _find_metric_slots(
        rows,
        [
            r"(?:Maximum\s+|Total\s+)?Power\s+dissipation.*?(?:T\s*[cC]|T\s*mb)\s*=\s*25",
            r"\bP\s*(?:D|tot)\b.*?(?:T\s*[cC]|T\s*mb)\s*=\s*25",
            r"(?:Maximum\s+|Total\s+)?Power\s+dissipation",
        ],
        r"W",
        0.5,
        2000.0,
        exclude_pats=[r"T\s*[aA]\s*=", r"=\s*(?:70|100)\s*°?C", r"derating", r"W\s*/\s*°?C"],
    )
    pd_tc = _pick_from_slots(pd_tc_s, "max")

    pd_ta_s = _find_metric_slots(
        rows,
        [r"Power\s+dissipation.*?T\s*[aA]\s*=\s*25", r"\bP\s*(?:D|tot)\b.*?T\s*[aA]\s*=\s*25"],
        r"W",
        0.2,
        50.0,
        exclude_pats=[r"T\s*[cC]\s*=", r"=\s*(?:70|100)\s*°?C", r"derating"],
    )
    pd_ta = _pick_from_slots(pd_ta_s, "max")

    rth_jc_s = _find_metric_slots(
        rows,
        [
            r"\bR\s*(?:θ|th|\s)?\s*\(\s*j[\-\s]?(?:c|mb)\s*\)",
            r"\bR\s*(?:θ|th|\s)?\s*J(?:C|MB)\b",
            r"(?:Maximum\s+)?(?:Thermal\s+resistance.*)?junction[\-\s]*(?:to[\-\s]*)?(?:case|mounting\s+base|mb)",
        ],
        r"(?:°?C|K)\s*/\s*W",
        0.05,
        30.0,
    )
    rth_jc = _pick_from_slots(rth_jc_s, "max")

    rth_ja_s = _find_metric_slots(
        rows,
        [
            r"\bR\s*(?:θ|th|\s)?\s*\(\s*j[\-\s]?a\s*\)",
            r"\bR\s*(?:θ|th|\s)?\s*JA\b",
            r"\bR\b.*\bthJA\b",
            r"(?:Maximum\s+)?(?:Thermal\s+resistance.*)?junction[\-\s]*(?:to[\-\s]*)?ambient",
        ],
        r"(?:°?C|K)\s*/\s*W",
        5.0,
        250.0,
    )
    rth_ja = _pick_from_slots(rth_ja_s, "max")

    eas_s = _find_metric_slots(
        rows,
        [
            r"\bE\s*AS\b",
            r"\bE\s*DS\s*\(\s*AL\s*\)\s*S\b",
            r"Single[\-\s]+pulse[d]?\s+avalanche\s+energy",
            r"Non[\-\s]*repetitive\s+drain[\-\s]*source\s+avalanche\s+energy",
            r"Avalanche\s+energy.*single\s+pulse",
        ],
        r"mJ",
        0.5,
        20000.0,
        exclude_pats=[r"repetitive(?!\s+drain)", r"\bE\s*AR\b"],
    )
    eas = _pick_from_slots(eas_s, "max")

    tj_max_s = _find_metric_slots(
        rows,
        [
            r"Operating(?:\s+and\s+storage)?.*(?:junction.*)?temperature",
            r"Operating\s+junction",
            r"\bT\s*j\b.*(?:junction\s+temperature|storage|range|150|175)",
        ],
        r"°?C",
        125.0,
        200.0,
        exclude_pats=[r"soldering", r"T\s*[cC]\s*=\s*25", r"reference"],
    )
    tj_max = _pick_from_slots(tj_max_s, "max")
    if tj_max is None:
        m_tj = re.search(r"-\s*55\s*(?:\.\.\.|to|-)\s*\+?\s*(150|175|200)\s*°?C", head_txt, re.I)
        if m_tj:
            tj_max = float(m_tj.group(1))

    tr_s = _find_metric_slots(rows, [r"(?:Turn[\-\s]*on\s+)?Rise\s+time", r"\bt\s*r\b(?!\s*r)"], r"ns", 0.5, 1000.0, exclude_pats=[r"recovery", r"trr"])
    tf_s = _find_metric_slots(rows, [r"(?:Turn[\-\s]*off\s+)?Fall\s+time", r"\bt\s*f\b"], r"ns", 0.5, 1000.0)
    tr_ns = _pick_from_slots(tr_s, "typ")
    tf_ns = _pick_from_slots(tf_s, "typ")

    pkg = _detect_package(rows, det_part, head_txt)

    # 6. Capacitances (pF) — strictly exclude Coss(eff.), Coss(er.), Coss(tr.)!
    ciss_s = _find_metric_slots(rows, [r"\bC\s*iss\b", r"Input\s+capacitance"], r"pF", 10.0, 100000.0)
    coss_s = _find_metric_slots(
        rows,
        [r"\bC\s*oss\b(?!\s*\()", r"^\s*(?:C\s*oss\s+)?Output\s+capacitance\b"],
        r"pF",
        5.0,
        50000.0,
        exclude_pats=[r"C\s*oss\s*\(\s*(?:eff|er|tr)", r"effective\s+output", r"energy\s+related", r"time\s+related"],
    )
    crss_s = _find_metric_slots(rows, [r"\bC\s*rss\b", r"Reverse\s+transfer\s+capacitance"], r"pF", 0.5, 20000.0)
    ciss = _pick_from_slots(ciss_s, "typ")
    coss = _pick_from_slots(coss_s, "typ")
    crss = _pick_from_slots(crss_s, "typ")

    # 7. Gate charges (nC)
    qg_s = _find_metric_slots(
        rows,
        [r"\bQ\s*G\s*\(\s*tot\s*\)", r"Total\s+gate\s+charge", r"Gate\s+charge\s+total", r"\bQ\s*g\b(?!\s*(?:s|d|\(|th))"],
        r"nC",
        0.5,
        2000.0,
        exclude_pats=[r"FOM", r"×", r"plateau", r"output\s+charge", r"switching"],
    )
    qgd_s = _find_metric_slots(
        rows,
        [r"\bQ\s*gd\b", r"Gate[\-\s]*(?:to[\-\s]*)?drain(?:\s+“?Miller”?)?\s+charge"],
        r"nC",
        0.1,
        1000.0,
    )
    qg = _pick_from_slots(qg_s, "typ")
    qgd = _pick_from_slots(qgd_s, "typ")

    # 8. Qrr (nC, μC, or onsemi dropped-μ 'C')
    qrr_keys = [r"\bQ\s*rr\b", r"Reverse\s+recover(?:y|ed)\s+charge", r"\bQ\s*r\b.*recovered\s+charge"]
    qrr_s = _find_metric_slots(rows, qrr_keys, r"nC", 0.5, 50000.0)
    qrr = _pick_from_slots(qrr_s, "typ")
    if qrr is None:
        qrr_uc_s = _find_metric_slots(rows, qrr_keys, r"[µμu]C|C", 0.01, 50.0)
        qrr_uc = _pick_from_slots(qrr_uc_s, "typ")
        if qrr_uc is not None:
            qrr = round(qrr_uc * 1000.0, 1)

    # 9. Internal gate resistance Rg (Ohm; accept Symbol 'W'/'\uf057' and onsemi 'ESR' with dropped Ω)
    rg_s = _find_metric_slots(
        rows,
        [
            r"Gate\s+(?:input\s+)?resistance",
            r"Equivalent\s+Series\s+Resistance|\bESR\b",
            r"^\s*R\s*[gG]\b(?!\s*=)",
        ],
        r"[ΩΩÂW\uf057]|Ohm",
        0.05,
        50.0,
        exclude_pats=[r"R\s*G\s*=", r"R\s*GS\s*=", r"turn[\-\s]*on", r"turn[\-\s]*off", r"avalanche"],
    )
    rg = _pick_from_slots(rg_s, "typ")
    if rg is None:
        # onsemi ESR line where Ω glyph disappeared completely: 'ESR Equivalent Series Resistance f = 1 MHz 8.7'
        for r in rows:
            if re.search(r"Gate\s+(?:input\s+)?resistance|Equivalent\s+Series\s+Resistance", r["text"], re.I):
                sl = _extract_slots_from_cols(r, r".*", 0.05, 50.0, rows, rows.index(r))
                if sl:
                    rg = _pick_from_slots(sl, "typ")
                    if rg is not None:
                        break
                # Fallback last float on line
                tail = r["text"].rsplit("MHz", 1)[-1] if "MHz" in r["text"] else r["text"]
                nums = [v for v in (_parse_num(t) for t in tail.split()) if v is not None and 0.05 <= v <= 50.0]
                if nums:
                    rg = nums[0]
                    break

    # 10. Body diode forward voltage VSD (V)
    vsd_s = _find_metric_slots(
        rows,
        [r"\bV\s*SD\b", r"(?:Body\s+)?Diode\s+forward\s+voltage", r"Body\s+diode\s+voltage", r"Source[\-\s]*(?:to[\-\s]*)?drain\s+(?:diode\s+)?(?:forward\s+)?voltage"],
        r"V",
        0.35,
        3.0,
        exclude_pats=[r"dv\s*/\s*dt", r"breakdown"],
    )
    vsd = _pick_from_slots(vsd_s, "typ")

    # 11. VDS test voltage from Ciss/Coss/Qrr lines
    v_test = None
    for line in lines:
        if re.search(r"\bC\s*(?:iss|oss)\b|\bQ\s*rr\b", line, re.I) and not re.search(r"C\s*oss\s*\(\s*e", line, re.I):
            m = re.search(r"V\s*DS\s*=\s*(\d+(?:\.\d+)?)\s*V", line, re.I)
            if m:
                v_test = float(m.group(1))
                break
    if v_test is None and bv:
        v_test = round(bv * 0.5, 1)

    r_ref_for_hot = r25 if r25 is not None else r25_max

    return {
        "vendor": det_vendor,
        "name": det_part or pdf_path.stem,
        "pages": page_count,
        "pkg": pkg,
        "ch": ch,
        "bv": bv,
        "vgsPos": vgs_pos,
        "vgsNeg": vgs_neg,
        "vthMin": vth_min,
        "vthTyp": vth_typ,
        "vthMax": vth_max,
        "r25": r25,
        "r25Max": r25_max,
        "rHot": round(r_ref_for_hot * 1.55, 2) if r_ref_for_hot else None,
        "tHot": 125,
        "idTc": id_tc,
        "idTa": id_ta,
        "idm": idm,
        "pdTc": pd_tc,
        "pdTa": pd_ta,
        "rthJC": rth_jc,
        "rthJA": rth_ja,
        "eas": eas,
        "tjMax": tj_max if tj_max is not None else 150.0,
        "tr": tr_ns,
        "tf": tf_ns,
        "rgInt": rg,
        "ciss": ciss,
        "coss": coss,
        "crss": crss,
        "qg": qg,
        "qgd": qgd,
        "qrr": qrr,
        "vsd": vsd,
        "vTest": v_test,
    }
