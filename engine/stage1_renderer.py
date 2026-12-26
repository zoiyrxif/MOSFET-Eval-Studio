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
"""生成完整版第一阶段规格书解析结果网页（runs/<run_id>/stage1_result.html）。

完整保留原《器件与电源应用综合报告.html》第一部分的全部排版与交互分析功能：
1. 图 3 风格深青顶栏（返回首页 / 跳转第二部分 / 跳转第三部分 / 中英文切换）
2. #finder 器件参数筛选（列排序 / 数值筛选 / 比较模式红黄绿自动分级 / 自动并入历史器件）
3. #max-ratings 器件最大额定值 + PD 核对与连续电流反推（含公式与蓝/红达标着色）
4. #all-curves 参数与曲线读数对照（表值 vs 曲线插值，>10% 标红）
5. #curve-compare 交互式曲线对比（含 IdT–Id / Crss/Ciss / Coss(er) / Coss(tr) / 截线拖动读数 / CSV 导出）
6. .soabox 安全工作区 SOA 逐线读数器（原图编号定位 + 缩放 + CSV 导出）
7. #gallery-review 4 列逐图核对画廊（实时 SVG 识别点叠加 + 隐藏/显示识别点 + 单曲线勾选导出）
"""
from __future__ import annotations

import html
import json
import math
from pathlib import Path
from typing import Any

INK_HEX = ["#00b8e6", "#ff3c9e", "#4ec714", "#f08a14", "#8f54f5", "#0e7c7b", "#c93b2b", "#2864b8"]

KIND_ZH = {
    "IDVD": "输出特性 ID–VDS",
    "IDVDVG": "输出特性 ID–VDS",
    "IDVG": "转移特性 ID–VGS",
    "IDVG_TEMP": "转移特性 ID–VGS",
    "CV": "电容族／漏压",
    "QG": "栅电荷／栅压",
    "Qg": "栅电荷／栅压",
    "RDSON_TEMP": "导通电阻／温度",
    "RDSON_NORM": "归一化导通电阻／温度",
    "Rnorm": "归一化导通电阻／温度",
    "Rabs": "导通电阻／温度",
    "RDSON_ID": "导通电阻／电流",
    "RONID": "导通电阻／电流",
    "RDSON_VGS": "导通电阻／栅压",
    "RONVG": "导通电阻／栅压",
    "VFSD": "体二极管正向特性",
    "VFSD_TEMP": "体二极管正向特性",
    "SOA": "安全工作区 SOA",
    "ZTH": "瞬态热阻 Zth",
    "VTH_TEMP": "阈值电压／温度",
    "BV_TEMP": "击穿电压／温度",
    "EOSS": "输出电容储能 Eoss",
    "UIS": "雪崩特性／单脉冲能力",
    "DERATING": "电流／功耗降额曲线",
    "GFS": "正向跨导 gfs–ID",
    "LEAKAGE": "漏源漏电流 IDSS",
    "SW_TIME": "开关时间／栅极电阻",
}


def _interp_curve(points: list[list[float]], x_target: float, logy: bool = False) -> float | None:
    if not points or len(points) < 2:
        return None
    pts = sorted(points, key=lambda p: p[0])
    if x_target < pts[0][0] * 0.98 or x_target > pts[-1][0] * 1.02:
        return None
    x_clamped = max(pts[0][0], min(pts[-1][0], x_target))
    for i in range(1, len(pts)):
        x0, y0 = pts[i - 1]
        x1, y1 = pts[i]
        if x0 <= x_clamped <= x1:
            if abs(x1 - x0) < 1e-12:
                return y0
            f = (x_clamped - x0) / (x1 - x0)
            if logy and y0 > 0 and y1 > 0:
                return math.exp(math.log(y0) + f * (math.log(y1) - math.log(y0)))
            return y0 + f * (y1 - y0)
    return None


def render_stage1_page(
    run_dir: Path,
    run_id: str,
    vendor: str,
    part: str,
    crawl_info: dict[str, Any],
    specs: dict[str, Any],
    extract_res: dict[str, Any],
    enable_stage2: bool = True,
    enable_stage3: bool = True,
) -> Path:
    qs = f"run={html.escape(run_id)}&autofill=1&s2={int(enable_stage2)}&s3={int(enable_stage3)}"
    s2_url = f"../../stage2_loss.html?{qs}"
    s3_url = f"../../stage3_gecko.html?{qs}"

    def fv(val: Any) -> str:
        if val is None or val == "":
            return "—"
        return str(val)

    summaries = extract_res.get("summaries", [])
    records = extract_res.get("records")
    if records is None:
        rec_file = run_dir / "曲线族逐点数据.json"
        records = json.loads(rec_file.read_text(encoding="utf-8")) if rec_file.is_file() else []
    rec_by_id = {r["id"]: r for r in records}
    ok_plots = [s for s in summaries if s.get("status") == "ok"]

    src_type_map = {
        "direct_url": "PDF 直链下载",
        "local_cache": "本地规格书缓存命中",
        "vendor_direct": "厂商官网直链自动爬取",
        "web_search": "网页搜索自动发现并下载",
        "upload": "用户本地上传 PDF",
    }
    src_label = src_type_map.get(crawl_info.get("source_type", ""), crawl_info.get("source_type", ""))
    pdf_name = Path(crawl_info.get("pdf_path", f"{part}.pdf")).name

    s2_cls = "phasejump primary" if enable_stage2 else "phasejump muted"
    s3_cls = "phasejump accent" if enable_stage3 else "phasejump muted"
    s2_suffix = "" if enable_stage2 else "（未勾选，仍可进入）"
    s3_suffix = "" if enable_stage3 else "（未勾选，仍可进入）"

    dev_name = str(specs.get("name") or part)
    r25 = specs.get("r25")
    r25_max = specs.get("r25Max")
    qg = specs.get("qg")
    qrr = specs.get("qrr")
    id_cont = specs.get("idTc") if specs.get("idTc") is not None else specs.get("idTa")
    fom_qg = f"{r25 * qg:.1f}" if (r25 and qg) else "—"
    fom_qrr = f"{r25 * qrr:.1f}" if (r25 and qrr) else "—"

    # --- 1. PD 核对与连续电流反推 rows ---
    tj_max = float(specs.get("tjMax") or 150.0)
    r_base = float(r25_max or r25 or 0.0)
    k_hot = 1.65 if (specs.get("bv") or 0) <= 100 else 2.40
    r_hot_est = r_base * k_hot if r_base > 0 else None

    pd_rows_html = []
    for bnd, rth_val, pd_tbl, id_tbl in [
        ("TC", specs.get("rthJC"), specs.get("pdTc"), specs.get("idTc")),
        ("TA", specs.get("rthJA"), specs.get("pdTa"), specs.get("idTa")),
    ]:
        if rth_val is None and pd_tbl is None:
            continue
        pd_calc = (tj_max - 25.0) / float(rth_val) if rth_val and float(rth_val) > 0 else None
        id_from_rth = math.sqrt(pd_calc / (r_hot_est * 1e-3)) if (pd_calc and r_hot_est) else None
        id_from_pd = math.sqrt(float(pd_tbl) / (r_hot_est * 1e-3)) if (pd_tbl and r_hot_est) else None

        def _fmt_id_cell(val: float | None) -> str:
            if val is None:
                return "—"
            if id_tbl is not None and float(id_tbl) > 0:
                cls = "id-ok" if val <= abs(float(id_tbl)) * 1.02 else "id-over"
                tip = f"{'未超出' if cls == 'id-ok' else '超出'}手册幅值 {id_tbl} A"
                return f"<span class='{cls}' title='{html.escape(tip)}'>{val:.1f}</span>"
            return f"{val:.1f}"

        r_hot_txt = f"{r_base:g} × {k_hot:.2f} = {r_hot_est:.1f}<small>按 {tj_max:g} °C 热态温漂系数估算</small>" if r_hot_est else "—"
        pd_rows_html.append(
            f"<tr><td>{html.escape(dev_name)}</td><td>{bnd}</td><td>{fv(pd_tbl)}</td><td>{fv(rth_val)}</td>"
            f"<td>{f'{pd_calc:.1f}' if pd_calc else '—'}</td><td>{r_hot_txt}</td>"
            f"<td>{_fmt_id_cell(id_from_rth)}</td><td>{_fmt_id_cell(id_from_pd)}</td><td>{fv(id_tbl)}</td>"
            f"<td>{'结温/封装热核对' if bnd == 'TC' else '板级散热核对'}</td></tr>"
        )
    if not pd_rows_html:
        pd_rows_html.append(f"<tr><td colspan='10'>规格书首页未自动检出 RθJC / RθJA 或 PD，可直接对照 PDF 原文核对。</td></tr>")

    # --- 2. 参数与曲线读数（表列典型值 vs 曲线插值，>10% 标红） ---
    coss_tbl = specs.get("coss")
    v_test = specs.get("vTest")
    coss_curve = None
    coss_rec = next((r for r in records if r.get("family") == "CV" and "coss" in str(r.get("trace", "")).lower()), None)
    if coss_rec and v_test:
        coss_curve = _interp_curve(coss_rec.get("points", []), float(v_test), logy=("log10" in str(coss_rec.get("scale", "")).split("/")[-1]))
    coss_diff_html = "—"
    coss_diff_cls = ""
    if coss_tbl and coss_curve:
        pct = (coss_curve - float(coss_tbl)) / float(coss_tbl) * 100.0
        coss_diff_html = f"{pct:+.1f}%"
        if abs(pct) > 10.0:
            coss_diff_cls = " class='exceed'"

    qg_curve = None
    qg_rec = next((r for r in records if r.get("family") in ("QG", "Qg")), None)
    if qg_rec and qg_rec.get("points"):
        vgs_ref = 10.0 if (specs.get("bv") or 0) >= 60 else 4.5
        # QG curve X=Qg, Y=VGS -> find X where Y crosses vgs_ref
        pts_sw = [[p[1], p[0]] for p in qg_rec["points"]]
        qg_curve = _interp_curve(pts_sw, vgs_ref, logy=False)
    qg_diff_html = "—"
    qg_diff_cls = ""
    if qg and qg_curve:
        pct_q = (qg_curve - float(qg)) / float(qg) * 100.0
        qg_diff_html = f"{pct_q:+.1f}%"
        if abs(pct_q) > 10.0:
            qg_diff_cls = " class='exceed'"

    # --- 3. 4 列逐图核对画廊 cards（洁净原图 + 实时 SVG 识别点叠加 + 隐藏/显示 + 曲线勾选导出） ---
    gallery_cards = []
    for pl in ok_plots:
        kind = str(pl.get("kind", ""))
        title_zh = KIND_ZH.get(kind, kind)
        raw_img = pl.get("raw_image") or pl.get("overlay") or ""
        cw, ch = pl.get("crop_wh") or [600, 450]
        rec_ids = pl.get("record_ids") or []
        svg_groups = []
        checks = []
        for idx_s, rid in enumerate(rec_ids):
            rec = rec_by_id.get(rid)
            if not rec:
                continue
            col = INK_HEX[idx_s % len(INK_HEX)]
            fracs = rec.get("points_frac") or []
            if fracs:
                poly_pts = " ".join(f"{fx * cw:.1f},{fy * ch:.1f}" for fx, fy in fracs)
                step = max(1, len(fracs) // 18)
                dots = "".join(
                    f"<circle cx='{fx * cw:.1f}' cy='{fy * ch:.1f}' r='4' fill='none' stroke='{col}' stroke-width='2'/>"
                    for fx, fy in fracs[::step]
                )
                svg_groups.append(
                    f"<g data-rid='{html.escape(rid)}'>"
                    f"<polyline fill='none' stroke='{col}' stroke-width='2.2' points='{poly_pts}'/>"
                    f"{dots}</g>"
                )
            checks.append(
                f"<label><input type='checkbox' value='{html.escape(rid)}' checked>"
                f"<span class='swatch' style='background:{col}'></span>{html.escape(str(rec.get('trace')))} ({len(rec.get('points', []))}点)</label>"
            )
        axf = pl.get("axis_frac")
        ax_rect = ""
        if axf and len(axf) == 4:
            ax_rect = f"<rect x='{axf[0]*cw:.1f}' y='{axf[1]*ch:.1f}' width='{(axf[2]-axf[0])*cw:.1f}' height='{(axf[3]-axf[1])*ch:.1f}' fill='none' stroke='#f0af00' stroke-width='2'/>"
        rng = pl.get("range") or [0, 0, 0, 0]
        pid_esc = html.escape(str(pl.get("plot_id", "")))
        page_esc = html.escape(str(pl.get("page", "")))
        rng_esc = [html.escape(str(v)) for v in (list(rng) + [0, 0, 0, 0])[:4]]
        gallery_cards.append(
            f"<article class='card' data-kind='{html.escape(kind)}'>"
            f"<h3>#{pid_esc} · {html.escape(title_zh)}</h3>"
            f"<p><a href='{html.escape(pdf_name)}#page={page_esc}' target='_blank'>p.{page_esc} · {html.escape(str(pl.get('figure') or kind))}</a>"
            f" ({html.escape(str(pl.get('source')))}) · X={rng_esc[0]}..{rng_esc[1]}, Y={rng_esc[2]}..{rng_esc[3]}</p>"
            f"<div class='plot'>"
            f"<img src='{html.escape(raw_img)}' loading='lazy' alt='{html.escape(title_zh)}'>"
            f"<svg viewBox='0 0 {cw} {ch}' preserveAspectRatio='none'>{ax_rect}{''.join(svg_groups)}</svg>"
            f"</div>"
            f"<div class='checks'>{''.join(checks)}</div>"
            f"<div class='tools'>"
            f"<button type='button' class='toggle' aria-pressed='true'>隐藏识别点</button>"
            f"<button type='button' class='export'>导出本图所选曲线 CSV</button>"
            f"</div>"
            f"</article>"
        )

    embedded_data = json.dumps(
        {
            "currentRunId": run_id,
            "device": dev_name,
            "specs": specs,
            "summaries": summaries,
            "records": records,
        },
        ensure_ascii=False,
        separators=(",", ":"),
    ).replace("</", "<\\/")

    r_disp = f"{r25} mΩ" if r25 is not None else (f"{r25_max} mΩ (Max)" if r25_max is not None else "缺失")
    handoff_summary = (
        f"BV={fv(specs.get('bv'))} V · RDS(on)@25°C={r_disp} · "
        f"Ciss/Coss/Crss={fv(specs.get('ciss'))}/{fv(specs.get('coss'))}/{fv(specs.get('crss'))} pF · "
        f"Qg/Qgd={fv(qg)}/{fv(specs.get('qgd'))} nC · Qrr={fv(qrr)} nC"
    )
    missing_fields = [
        lbl for key, lbl in [
            ("bv", "BV"), ("r25", "RDS(on)_typ"), ("coss", "Coss"), ("qg", "Qg"), ("qgd", "Qgd"), ("qrr", "Qrr"),
        ]
        if specs.get(key) is None and not (key == "r25" and r25_max is not None)
    ]
    missing_note = (
        f" <span class='handoff-warn'>（规格书表未直接列出：{'、'.join(missing_fields)}，进入第二部分后将留空供核补，不会混用默认模板旧值）</span>"
        if missing_fields else ""
    )

    doc = f"""<!doctype html>
<!--
  MOSFET Eval Studio V1.11
  Copyright (C) 2026 Aaron Fang (https://github.com/zoiyrxif/)
  本工具由 Aaron Fang 发起、编著及开发。 / Initiated, authored, and developed by Aaron Fang.
  License: GNU General Public License v3.0 (GPL-3.0) — see LICENSE file for details.
  Integrates / 集成调用：
    - GeckoCIRCUITS (https://github.com/geckocircuits/GeckoCIRCUITS, GPL-3.0)
  Inspired by & Acknowledgements / 设计思路参考与致谢 (no source code copied):
    - fetlib (https://github.com/fl4p/fetlib)
    - transistordatabase (https://github.com/upb-lea/transistordatabase, GPL-3.0)
  Provided "AS-IS" without warranty, for engineering evaluation reference only.
-->
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>第一部分　器件规格与曲线核对 · {html.escape(dev_name)} | MOSFET Eval Studio</title>
<link rel="stylesheet" href="../../web/part1.css">
</head>
<body>
<header>
  <small>器件评估工作流 / 第一部分　规格书自动爬取、电参提取与曲线族数字化</small>
  <h1>{html.escape(vendor)} {html.escape(dev_name)} — 器件规格与曲线核对</h1>
  <nav class="step-nav">
    <a class="phasejump" href="../../index.html">🏠 返回首页</a>
    <a class="{s2_cls}" href="{s2_url}">⚡ 携带本器件电参 → 进入第二部分（自动填入损耗计算）{s2_suffix}</a>
    <a class="{s3_cls}" href="{s3_url}">🔬 携带本器件电参 → 进入第三部分（自动带入 Gecko 仿真）{s3_suffix}</a>
  </nav>
</header>

<main>
  <section class="handoff-bar" aria-label="阶段参数移交">
    <div class="handoff-info">
      <strong>📤 一键带入下游评估阶段（{html.escape(vendor)} {html.escape(dev_name)}）</strong>
      <p>{html.escape(handoff_summary)}{missing_note}</p>
    </div>
    <div class="handoff-actions">
      <a class="phasejump primary" href="{s2_url}">⚡ 自动带参进入第二部分：拓扑损耗计算 →</a>
      <a class="phasejump accent" href="{s3_url}">🔬 自动带参进入第三部分：Gecko 仿真验证 →</a>
    </div>
  </section>

  <section class="block" id="finder">
    <h2>器件参数筛选</h2>
    <div class="hint">
      <b>获取方式：</b>{html.escape(src_label)} ·
      <b>来源：</b><code>{html.escape(str(crawl_info.get('source_url', '')))}</code> ·
      <b>曲线识别：</b>{extract_res.get('plots_ok', 0)} 张原图 / {extract_res.get('series_count', 0)} 条曲线 ·
      <a href="{html.escape(pdf_name)}" target="_blank">打开原始 PDF</a> ·
      <a href="specs.json" download>下载提取电参 JSON</a> ·
      <a href="曲线族逐点数据.json" download>完整逐点 JSON</a>
    </div>
    <p>点击型号打开本地规格书。点击列名排序，在列下输入筛选条件；数值支持例如 <code>&lt;=30</code>。开启“比较模式”可将当前器件与本工作台历史解析器件按列自动红黄绿分级。</p>
    <div class="controls">
      <label class="mode-switch"><input id="compare-mode" type="checkbox"> 比较模式</label>
      <span id="compare-info" hidden></span>
      <button type="button" id="reset-grid">重置筛选与排序</button>
      <output id="shown">1 / 1 个器件对象</output>
    </div>
    <div class="scroll">
      <table id="devices">
        <thead>
          <tr>
            <th><button type="button">厂商 <span>↕</span></button></th>
            <th><button type="button">型号 <span>↕</span></button></th>
            <th><button type="button">沟道 <span>↕</span></button></th>
            <th><button type="button">封装 <span>↕</span></button></th>
            <th><button type="button">V<sub>DS</sub> (V) <span>↕</span></button></th>
            <th><button type="button">R<sub>DS(on)_typ</sub> (mΩ) <span>↕</span></button></th>
            <th><button type="button">R<sub>DS(on)_max</sub> (mΩ) <span>↕</span></button></th>
            <th><button type="button">I<sub>D</sub> (A) <span>↕</span></button></th>
            <th><button type="button">I<sub>DM</sub> (A) <span>↕</span></button></th>
            <th><button type="button">R<sub>θJC</sub> (K/W) <span>↕</span></button></th>
            <th><button type="button">R<sub>θJA</sub> (K/W) <span>↕</span></button></th>
            <th><button type="button">E<sub>AS</sub> (mJ) <span>↕</span></button></th>
            <th><button type="button">Q<sub>g_typ</sub> (nC) <span>↕</span></button></th>
            <th><button type="button">Q<sub>gd_typ</sub> (nC) <span>↕</span></button></th>
            <th><button type="button">Q<sub>rr_typ</sub> (nC) <span>↕</span></button></th>
            <th><button type="button">V<sub>GS(th)_typ</sub> (V) <span>↕</span></button></th>
            <th><button type="button">R<sub>DS(on)_typ</sub>×Q<sub>g_typ</sub> <span>↕</span></button></th>
            <th><button type="button">R<sub>DS(on)_typ</sub>×Q<sub>rr_typ</sub> <span>↕</span></button></th>
          </tr>
          <tr>
            <td><input aria-label="筛选 厂商" placeholder="筛选"></td>
            <td><input aria-label="筛选 型号" placeholder="筛选"></td>
            <td><input aria-label="筛选 沟道" placeholder="筛选"></td>
            <td><input aria-label="筛选 封装" placeholder="筛选"></td>
            <td><input aria-label="筛选 VDS (V)" placeholder="筛选"></td>
            <td><input aria-label="筛选 RDS(on)_typ (mΩ)" placeholder="筛选"></td>
            <td><input aria-label="筛选 RDS(on)_max (mΩ)" placeholder="筛选"></td>
            <td><input aria-label="筛选 ID (A)" placeholder="筛选"></td>
            <td><input aria-label="筛选 IDM (A)" placeholder="筛选"></td>
            <td><input aria-label="筛选 RθJC (K/W)" placeholder="筛选"></td>
            <td><input aria-label="筛选 RθJA (K/W)" placeholder="筛选"></td>
            <td><input aria-label="筛选 EAS (mJ)" placeholder="筛选"></td>
            <td><input aria-label="筛选 Qg_typ (nC)" placeholder="筛选"></td>
            <td><input aria-label="筛选 Qgd_typ (nC)" placeholder="筛选"></td>
            <td><input aria-label="筛选 Qrr_typ (nC)" placeholder="筛选"></td>
            <td><input aria-label="筛选 VGS(th)_typ (V)" placeholder="筛选"></td>
            <td><input aria-label="筛选 RDS(on)_typ×Qg_typ" placeholder="筛选"></td>
            <td><input aria-label="筛选 RDS(on)_typ×Qrr_typ" placeholder="筛选"></td>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>{html.escape(vendor or '—')}</td>
            <td><input type="checkbox" class="pick-device" hidden checked aria-label="比较 {html.escape(dev_name)}"> <a href="{html.escape(pdf_name)}" target="_blank"><b>{html.escape(dev_name)}</b></a></td>
            <td>{html.escape(str(specs.get('ch', 'N')))}</td>
            <td>{html.escape(str(specs.get('pkg', '—')))}</td>
            <td>{html.escape(fv(specs.get('bv')))}</td>
            <td>{html.escape(fv(r25))}</td>
            <td>{html.escape(fv(r25_max))}</td>
            <td>{html.escape(fv(id_cont))}</td>
            <td>{html.escape(fv(specs.get('idm')))}</td>
            <td>{html.escape(fv(specs.get('rthJC')))}</td>
            <td>{html.escape(fv(specs.get('rthJA')))}</td>
            <td>{html.escape(fv(specs.get('eas')))}</td>
            <td>{html.escape(fv(qg))}</td>
            <td>{html.escape(fv(specs.get('qgd')))}</td>
            <td>{html.escape(fv(qrr))}</td>
            <td>{html.escape(fv(specs.get('vthTyp')))}</td>
            <td>{fom_qg}</td>
            <td>{fom_qrr}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>

  <section class="block" id="max-ratings">
    <h2>器件最大额定值</h2>
    <div class="scroll">
      <table>
        <thead>
          <tr>
            <th>型号</th><th>V<sub>DS</sub> (V)</th><th>V<sub>GS</sub> 静态 (V)</th><th>I<sub>D</sub> @T<sub>A</sub>=25°C (A)</th><th>I<sub>D</sub> @T<sub>C</sub>=25°C (A)</th>
            <th>I<sub>DM</sub> (A)</th><th>P<sub>D</sub> @T<sub>C</sub> (W)</th><th>P<sub>D</sub> @T<sub>A</sub> (W)</th><th>E<sub>AS</sub> (mJ)</th><th>T<sub>J_max</sub> (°C)</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td><a href="{html.escape(pdf_name)}" target="_blank">{html.escape(dev_name)}</a></td>
            <td>{html.escape(fv(specs.get('bv')))}</td>
            <td>{html.escape(str(specs.get('vgsNeg', -20)))} 至 +{html.escape(str(specs.get('vgsPos', 20)))}</td>
            <td>{html.escape(fv(specs.get('idTa')))}</td>
            <td>{html.escape(fv(specs.get('idTc')))}</td>
            <td>{html.escape(fv(specs.get('idm')))}</td>
            <td>{html.escape(fv(specs.get('pdTc')))}</td>
            <td>{html.escape(fv(specs.get('pdTa')))}</td>
            <td>{html.escape(fv(specs.get('eas')))}</td>
            <td>{html.escape(fv(specs.get('tjMax')))}</td>
          </tr>
        </tbody>
      </table>
    </div>

    <h3>PD 核对与连续电流反推</h3>
    <p class="example"><b>反推公式</b>：PD = (TJ,max − 25) / Rθ，|ID| = √(PD / R热态)。反推 |ID| 对照本行手册幅值：<span class="id-ok">蓝色 ≤ 额定</span>，<span class="id-over">红色 &gt; 额定</span>，缺少限值不着色。</p>
    <div class="scroll">
      <table>
        <thead>
          <tr>
            <th>器件</th><th>边界 @25 °C</th><th>表列 PD (W)</th><th>Rθ (K/W)</th><th>温差/Rθ (W)</th>
            <th>热态 R 估算 (mΩ) · 来源</th><th>热阻反推 |ID| (A)</th><th>表列 PD 反推 |ID| (A)</th><th>手册适用 |ID| (A)</th><th>限制类型</th>
          </tr>
        </thead>
        <tbody>{''.join(pd_rows_html)}</tbody>
      </table>
    </div>
  </section>

  <details id="all-curves" open>
    <summary>展开规格书曲线读取结果、曲线对比与逐图核对（共 {len(ok_plots)} 张原图 / {len(records)} 条曲线）</summary>
    <nav class="subnav">
      <a href="#param-curve-check">参数与曲线读数</a>
      <a href="#curve-compare">交互式曲线对比与计算指标</a>
      <a href="#soa-section">SOA 安全工作区逐线读数</a>
      <a href="#gallery-review">逐图核对画廊 ({len(ok_plots)})</a>
    </nav>

    <section class="block" id="param-curve-check">
      <h2>参数与曲线读数</h2>
      <p>电阻列来自直流参数表（典型 / 最大，mΩ）。Qg、Coss 列分别列出手册电参表典型值和数字化曲线插值；偏差以表列值为分母，超出 ±10% 标红提示。</p>
      <div class="scroll">
        <table>
          <thead>
            <tr>
              <th>器件</th><th>V<sub>DS</sub> (V)</th><th>R<sub>DS(on)_typ</sub> / R<sub>DS(on)_max</sub> (mΩ)</th><th>Q<sub>g_typ</sub> 表/图 (nC)</th><th>Q<sub>g</sub> 图−表</th>
              <th>C<sub>oss</sub> 漏压</th><th>C<sub>oss_typ</sub> 表/图 (pF)</th><th>C<sub>oss</sub> 图−表</th><th>识别曲线图数</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>{html.escape(dev_name)}</td>
              <td>{html.escape(fv(specs.get('bv')))}</td>
              <td>{html.escape(fv(r25))} / {html.escape(fv(r25_max))}</td>
              <td>{html.escape(fv(qg))} / {f'{qg_curve:.2f}' if qg_curve else '—'}</td>
              <td{qg_diff_cls}>{qg_diff_html}</td>
              <td>{f'{v_test:g} V' if v_test else '—'}</td>
              <td>{html.escape(fv(coss_tbl))} / {f'{coss_curve:.1f}' if coss_curve else '—'}</td>
              <td{coss_diff_cls}>{coss_diff_html}</td>
              <td>{len(ok_plots)} 图 / {len(records)} 曲线</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <section class="block" id="curve-compare">
      <h2>曲线对比</h2>
      <div class="soabox" id="comparator"></div>

      <details class="soabox" id="soa-section" open>
        <summary>查看主器件的规格书 SOA（输入横坐标逐线读数）</summary>
        <div class="controls">
          <select aria-label="选择 SOA 原图" id="panelpick"></select>
          <select aria-label="选择 SOA 曲线" id="branch"></select>
          <label><span id="cut-label">|V<sub>DS</sub>| (V)</span> <input id="cut-at" step="any" style="width:7em" type="number" value="10"></label>
          <button type="button" id="soacsv">导出所选 SOA 曲线</button>
        </div>
        <div class="soa-layout">
          <div class="soa-view">
            <div class="snap" style="cursor:default">
              <img alt="规格书 SOA" id="simg">
              <div id="cut-marks" style="position:absolute;inset:0;pointer-events:none"></div>
            </div>
          </div>
          <div class="soa-readbar">
            <p id="scond" style="margin:0 0 6px;font-size:12.5px;color:#446966"></p>
            <output aria-live="polite" id="readout"></output>
            <p style="margin-top:8px;font-size:12px;color:#4c6569">输入电压后，图中编号对应右侧各条曲线的允许电流。对数轴按对数刻度插值，不跨断笔连线。</p>
          </div>
        </div>
      </details>
    </section>

    <details id="gallery-review" open>
      <summary>逐图核对（共 {len(ok_plots)} 张原图）</summary>
      <p>展开后显示所有识别点。点击“隐藏识别点”可只看规格书底图；复选框决定显示与导出哪些曲线。</p>
      <div class="gallery">
        {''.join(gallery_cards) if gallery_cards else "<p class='hint'>该 PDF 中未检测到标准坐标曲线图，您仍可直接跳转第二部分手动校核参数。</p>"}
      </div>
    </details>
  </details>

  <section class="handoff-bar bottom" aria-label="底部阶段参数移交">
    <div class="handoff-info">
      <strong>完成曲线与规格核对后，可直接携带 {html.escape(dev_name)} 电参进入后续评估：</strong>
      <p>{html.escape(handoff_summary)}</p>
    </div>
    <div class="handoff-actions">
      <a class="phasejump primary" href="{s2_url}">⚡ 携带电参进入第二部分（自动填入 Q1）→</a>
      <a class="phasejump accent" href="{s3_url}">🔬 携带电参进入第三部分（Gecko 仿真）→</a>
    </div>
  </section>
</main>

<script id="stage1-data" type="application/json">{embedded_data}</script>
<script src="../../web/stage1_app.js"></script>
<script src="../../web/brand_footer.js"></script>
<script src="../../web/i18n_zh_en.js"></script>
</body>
</html>
"""
    out_html = run_dir / "stage1_result.html"
    out_html.write_text(doc, encoding="utf-8")
    return out_html
