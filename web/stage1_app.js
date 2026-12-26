/*
 * MOSFET Eval Studio V1.11
 * Copyright (C) 2026 Aaron Fang (https://github.com/zoiyrxif/)
 * 本工具由 Aaron Fang 发起、编著及开发。 / Initiated, authored, and developed by Aaron Fang.
 * License: GNU General Public License v3.0 (GPL-3.0) — see LICENSE file for details.
 * Integrates / 集成调用：
 *   - GeckoCIRCUITS (https://github.com/geckocircuits/GeckoCIRCUITS, GPL-3.0)
 * Inspired by & Acknowledgements / 设计思路参考与致谢 (no source code copied):
 *   - fetlib (https://github.com/fl4p/fetlib)
 *   - transistordatabase (https://github.com/upb-lea/transistordatabase, GPL-3.0)
 * Provided "AS-IS" without warranty, for engineering evaluation reference only.
 */
/* 第一部分完整交互分析引擎（沿用原报告 SCRIPT 0 + SCRIPT 2 全部功能，适配任意爬取解析的规格书） */
(() => {
  const payload = JSON.parse(document.getElementById('stage1-data').textContent);
  const { currentRunId, device, specs, summaries, records } = payload;
  const q = s => document.querySelector(s);
  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const fmt = x => Number.isFinite(x) ? Number(Number(x).toPrecision(6)).toString() : '—';
  const COLORS = ['#006a72', '#be4018', '#6845a5', '#127532', '#ac275f', '#665407', '#215ca3', '#883b27'];
  const DASHES = ['', '8 3', '2 3', '9 3 2 3'];

  function downloadCsv(name, rows) {
    const content = '\uFEFF' + rows.map(r => r.map(x => '"' + String(x ?? '').replaceAll('"', '""') + '"').join(',')).join('\r\n');
    const url = URL.createObjectURL(new Blob([content], { type: 'text/csv;charset=utf-8' }));
    const a = document.createElement('a'); a.href = url; a.download = name + '.csv'; a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  /* =========================================================================
   * 1. #finder 器件参数筛选、排序与比较模式（支持自动并入同库已解析历史器件横向分级）
   * ========================================================================= */
  (function initFinder() {
    const t = q('#devices');
    if (!t) return;
    const body = t.tBodies[0];
    const ins = [...t.querySelectorAll('thead input')];
    const hs = [...t.querySelectorAll('thead tr:first-child th')];
    // Numeric columns: 4=VDS, 5=R典, 6=R最大, 7=连续ID, 8=IDM, 9=RthJC, 10=RthJA, 11=EAS, 12=Qg, 13=Qgd, 14=Qrr, 15=Vth, 16=R*Qg, 17=R*Qrr
    const numeric = new Set([4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17]);
    const higher = new Set([4, 7, 8, 11]);
    const lower = [5, 6, 9, 10, 12, 13, 14, 16, 17];
    let key = -1, dir = 1;
    const mode = q('#compare-mode'), info = q('#compare-info');

    const getOrig = () => [...body.rows];

    function compare() {
      const orig = getOrig();
      const on = mode.checked;
      const chosen = orig.filter(r => !r.hidden && r.querySelector('.pick-device')?.checked);
      info.hidden = !on;
      info.textContent = '已选 ' + chosen.length + ' 个可见器件 · 绿：较优　黄：居中　橙红：较差。按表列值比较，不代表同工况表现。';
      for (const r of orig) {
        const cb = r.querySelector('.pick-device');
        if (cb) cb.hidden = !on;
        r.classList.toggle('selected-device', on && chosen.includes(r));
        for (const c of r.querySelectorAll('[data-grade]')) {
          c.style.removeProperty('background-color'); delete c.dataset.grade; c.removeAttribute('title');
        }
      }
      if (!on || chosen.length < 2) return;
      for (const col of [...higher, ...lower]) {
        const entries = [];
        for (const r of chosen) {
          const c = r.cells[col], s = c.textContent.trim();
          if (s === '—' || !s || !Number.isFinite(Number(s))) continue;
          entries.push([c, Math.abs(Number(s))]);
        }
        if (entries.length < 2) continue;
        const levels = [...new Set(entries.map(e => e[1]))].sort((a, b) => higher.has(col) ? a - b : b - a);
        for (const [c, v] of entries) {
          const rank = levels.indexOf(v), same = levels.length === 1, frac = same ? 0.5 : rank / (levels.length - 1);
          c.dataset.grade = same ? '相同' : frac === 1 ? '较优' : frac === 0 ? '较差' : '居中';
          c.title = c.dataset.grade + ' · ' + (higher.has(col) ? '幅值越大' : '数值越小') + '，按所选器件表值排序';
          c.style.backgroundColor = same ? '#e6ecea' : ['#f6bdad', '#f7d2b3', '#f8e7b4', '#dce9b5', '#b9e2c4'][Math.round(frac * 4)];
        }
      }
    }

    function render() {
      const rows = getOrig();
      const queries = ins.map(e => e.value.trim().toLowerCase());
      if (key >= 0) {
        rows.sort((a, b) => {
          const x = a.cells[key].textContent.trim(), y = b.cells[key].textContent.trim();
          if (x === '—' || y === '—') return Number(x === '—') - Number(y === '—');
          return dir * (numeric.has(key) ? Number(x) - Number(y) : x.localeCompare(y, 'zh-CN', { numeric: true }));
        });
      }
      let count = 0;
      for (const row of rows) {
        const show = queries.every((qv, i) => {
          if (!qv) return true;
          const v = row.cells[i].textContent.trim().toLowerCase();
          const m = numeric.has(i) && qv.match(/^(<=|>=|=|<|>)?\s*(-?\d+(?:\.\d+)?)$/);
          if (!m) return v.includes(qv);
          if (v === '—') return false;
          const x = Number(v), y = Number(m[2]);
          return m[1] === '<' ? x < y : m[1] === '>' ? x > y : m[1] === '<=' ? x <= y : m[1] === '>=' ? x >= y : x === y;
        });
        row.hidden = !show;
        if (show) count++;
        body.append(row);
      }
      q('#shown').textContent = count + ' / ' + rows.length + ' 个器件对象';
      compare();
      hs.forEach((h, i) => {
        h.setAttribute('aria-sort', i === key ? (dir === 1 ? 'ascending' : 'descending') : 'none');
        const sp = h.querySelector('span');
        if (sp) sp.textContent = i === key ? (dir === 1 ? '▲' : '▼') : '↕';
      });
    }

    mode.onchange = compare;
    body.addEventListener('change', ev => { if (ev.target.classList.contains('pick-device')) compare(); });
    hs.forEach((h, i) => {
      const b = h.querySelector('button');
      if (b) b.onclick = () => { dir = key === i ? -dir : 1; key = i; render(); };
    });
    ins.forEach(x => x.oninput = render);
    q('#reset-grid').onclick = () => { ins.forEach(x => x.value = ''); key = -1; dir = 1; render(); };
    render();

    // 自动加载同工作台已解析过的其他器件用于“比较模式”横向对比（不影响当前主器件）
    if (location.protocol !== 'file:') {
      fetch('/api/runs').then(r => r.ok ? r.json() : null).then(async data => {
        const list = (data?.runs || []).filter(x => x.run_id && x.run_id !== currentRunId).slice(0, 12);
        const seenNames = new Set([String(specs.name || '').toLowerCase()]);
        for (const item of list) {
          if (seenNames.has(String(item.part || '').toLowerCase())) continue;
          try {
            const sr = await fetch('../../runs/' + encodeURIComponent(item.run_id) + '/specs.json');
            if (!sr.ok) continue;
            const sp = await sr.json();
            seenNames.add(String(sp.name || item.part).toLowerCase());
            const v = x => (x == null || x === '') ? '—' : String(x);
            const idCont = sp.idTc ?? sp.idTa;
            const fomQg = (sp.r25 && sp.qg) ? (sp.r25 * sp.qg).toFixed(1) : '—';
            const fomQrr = (sp.r25 && sp.qrr) ? (sp.r25 * sp.qrr).toFixed(1) : '—';
            const tr = document.createElement('tr');
            tr.innerHTML =
              '<td>' + esc(sp.vendor || item.vendor || '—') + '</td>' +
              '<td><input type="checkbox" class="pick-device" hidden checked aria-label="比较 ' + esc(sp.name) + '"> ' +
                '<a href="../../' + esc(item.result_url) + '">' + esc(sp.name || item.part) + '</a></td>' +
              '<td>' + esc(sp.ch || 'N') + '</td>' +
              '<td>' + esc(sp.pkg || '—') + '</td>' +
              '<td>' + v(sp.bv) + '</td>' +
              '<td>' + v(sp.r25) + '</td>' +
              '<td>' + v(sp.r25Max) + '</td>' +
              '<td>' + v(idCont) + '</td>' +
              '<td>' + v(sp.idm) + '</td>' +
              '<td>' + v(sp.rthJC) + '</td>' +
              '<td>' + v(sp.rthJA) + '</td>' +
              '<td>' + v(sp.eas) + '</td>' +
              '<td>' + v(sp.qg) + '</td>' +
              '<td>' + v(sp.qgd) + '</td>' +
              '<td>' + v(sp.qrr) + '</td>' +
              '<td>' + v(sp.vthTyp) + '</td>' +
              '<td>' + fomQg + '</td>' +
              '<td>' + fomQrr + '</td>';
            body.append(tr);
          } catch {}
        }
        render();
      }).catch(() => {});
    }
  })();

  /* =========================================================================
   * 2. #gallery-review 逐图核对卡片（隐藏/显示识别点 + 单曲线勾选 + CSV 导出）
   * ========================================================================= */
  const recById = Object.fromEntries(records.map(r => [r.id, r]));
  document.querySelectorAll('#gallery-review .card').forEach(card => {
    const toggleBtn = card.querySelector('.toggle');
    const expBtn = card.querySelector('.export');
    const svg = card.querySelector('.plot svg');
    const cbs = [...card.querySelectorAll('.checks input[type=checkbox]')];

    function syncSvgVisibility() {
      let any = false;
      cbs.forEach(cb => {
        const g = svg?.querySelector('g[data-rid="' + cb.value + '"]');
        if (g) g.style.display = cb.checked ? '' : 'none';
        if (cb.checked) any = true;
      });
      if (expBtn) expBtn.disabled = !any;
    }

    if (toggleBtn) {
      toggleBtn.onclick = () => {
        const hide = card.classList.toggle('nopoints');
        toggleBtn.setAttribute('aria-pressed', String(!hide));
        toggleBtn.textContent = hide ? '显示识别点' : '隐藏识别点';
      };
    }
    cbs.forEach(cb => cb.onchange = syncSvgVisibility);
    syncSvgVisibility();

    if (expBtn) {
      expBtn.onclick = () => {
        const sel = cbs.filter(c => c.checked).map(c => recById[c.value]).filter(Boolean);
        if (!sel.length) return;
        const rows = [['器件', '曲线族', '页', '图', '线别', '测试条件', 'X量及单位', 'Y量及单位', 'X', 'Y']];
        for (const z of sel) {
          for (const pt of z.points) rows.push([z.device, z.family, z.pdf_page, z.figure, z.trace, z.conditions, z.x, z.y, pt[0], pt[1]]);
        }
        downloadCsv(sel[0].device + '_' + sel[0].family + '_p' + sel[0].pdf_page, rows);
      };
    }
  });

  /* =========================================================================
   * 3. 通用 1% 加密插值与衍生物理量计算（完整保留原 SCRIPT 2 的 IdT–Id / Coss(er) / Coss(tr) / d(Coss⁻²)/dVDS）
   * ========================================================================= */
  function mixPoint(a, b, t, logCols = []) {
    if (t === 0) return a;
    if (t === 1) return b;
    return a.map((v, j) => logCols.includes(j) && v > 0 && b[j] > 0
      ? Math.exp(Math.log(v) + t * (Math.log(b[j]) - Math.log(v)))
      : v + t * (b[j] - v));
  }
  function denseRun(src, j, logCols = [], floor = 0) {
    if (!src.length) return [];
    const out = [src[0]];
    floor = floor || src.reduce((m, p) => Math.max(m, Math.abs(p[j])), 0) * 1e-6;
    let guard = 0;
    function split(a, b, depth) {
      if (depth > 8 || ++guard > 3000 || Math.abs(a[j] - b[j]) <= 0.0099 * Math.max(floor, Math.min(Math.abs(a[j]), Math.abs(b[j])))) {
        out.push(b); return;
      }
      const m = mixPoint(a, b, 0.5, logCols);
      split(a, m, depth + 1); split(m, b, depth + 1);
    }
    for (let i = 1; i < src.length; i++) {
      const a = src[i - 1], b = src[i];
      if (a[j] * b[j] < 0) {
        const z = mixPoint(a, b, a[j] / (a[j] - b[j]), logCols); z[j] = 0;
        split(a, z, 0); split(z, b, 0);
      } else split(a, b, 0);
    }
    return out;
  }
  function distinctPts(points) {
    const out = []; let n = 0;
    for (const [v, c] of [...points].sort((a, b) => a[0] - b[0])) {
      const last = out.at(-1);
      if (last && Math.abs(v - last[0]) < 1e-12) last[1] += (c - last[1]) / ++n;
      else { out.push([v, c]); n = 1; }
    }
    return out;
  }
  function lookupLin(a, x) {
    if (!a.length || x < a[0][0] || x > a.at(-1)[0]) return null;
    let lo = 0, hi = a.length - 1;
    while (hi - lo > 1) { const m = (lo + hi) >> 1; if (a[m][0] <= x) lo = m; else hi = m; }
    const [v, c] = a[lo], [w, b] = a[hi];
    return w === v ? c : c + (b - c) * (x - v) / (w - v);
  }
  function diffFeatures(pts) {
    if (!pts.length) return null;
    const peak = pts.reduce((a, b) => b[1] > a[1] ? b : a);
    const zeros = [], positive = []; let chain = [];
    const finish = () => { if (chain.some(p => p[1] > 0)) positive.push(chain); chain = []; };
    for (let i = 0; i < pts.length; i++) {
      const p = pts[i], a = pts[i - 1];
      if (a && ((a[1] < 0 && p[1] > 0) || (a[1] > 0 && p[1] < 0))) {
        const t = -a[1] / (p[1] - a[1]), z = a.map((v, j) => j === 1 ? 0 : v + (p[j] - v) * t);
        zeros.push(z); chain.push(z); if (a[1] > 0) finish();
      }
      if (p[1] > 0) chain.push(p);
      else if (p[1] === 0) {
        if (!a || a[1] !== 0 || i === pts.length - 1 || pts[i + 1][1] !== 0) zeros.push(p);
        if (chain.length) { chain.push(p); finish(); }
        if (pts[i + 1]?.[1] > 0) chain = [p];
      }
    }
    finish();
    return { peak, zeros, positive };
  }
  function lookupCurve(a, x, logY = false) {
    if (!a.length || x < a[0][0] || x > a.at(-1)[0]) return null;
    let lo = 0, hi = a.length - 1;
    while (hi - lo > 1) { const m = (lo + hi) >> 1; if (a[m][0] <= x) lo = m; else hi = m; }
    const [v, c] = a[lo], [w, b] = a[hi];
    if (w === v) return c;
    const t = (x - v) / (w - v);
    if (logY && c > 0 && b > 0) return Math.exp(Math.log(c) + t * (Math.log(b) - Math.log(c)));
    return c + (b - c) * t;
  }
  function parseTraceTempC(rec) {
    const m = String(rec.trace || '').match(/([−-]?\d+(?:\.\d+)?)\s*°\s*C/i);
    return m ? Number(m[1].replace('−', '-')) : null;
  }
  function vgsAtCurrent(pts, targetId, logY = false) {
    for (let i = 1; i < pts.length; i++) {
      const [x0, y0] = pts[i - 1], [x1, y1] = pts[i];
      if ((y0 <= targetId && y1 >= targetId) || (y0 >= targetId && y1 <= targetId)) {
        const dy = y1 - y0;
        if (Math.abs(dy) < 1e-12) return x0;
        if (logY && y0 > 0 && y1 > 0 && targetId > 0) {
          const denom = Math.log(y1) - Math.log(y0);
          return Math.abs(denom) < 1e-12 ? x0 : x0 + (x1 - x0) * (Math.log(targetId) - Math.log(y0)) / denom;
        }
        return x0 + (x1 - x0) * (targetId - y0) / dy;
      }
    }
    return null;
  }
  function tailTangent(pts) {
    if (!pts || pts.length < 2) return { x: pts?.[0]?.[0] ?? 0, y: pts?.[0]?.[1] ?? 0, s: 0 };
    const sorted = distinctPts(pts);
    if (sorted.length < 2) return { x: sorted[0]?.[0] ?? 0, y: sorted[0]?.[1] ?? 0, s: 0 };
    const xEnd = sorted.at(-1)[0];
    const xMin = sorted[0][0], span = Math.max(1e-9, xEnd - xMin);
    const yMax = sorted.reduce((m, p) => Math.max(m, p[1]), 0);
    // Use upper conduction tail (last 8% of VGS span with ID >= 65% max, 4..12 pts) for stable tangent slope
    let tail = sorted.filter(p => p[0] >= xEnd - 0.08 * span && p[1] >= 0.65 * yMax);
    if (tail.length < 4) tail = sorted.slice(-Math.min(6, sorted.length));
    if (tail.length > 12) tail = tail.slice(-12);
    // Drop a top-border clipped final segment whose slope suddenly collapses (<72% of preceding median slope)
    let fit = tail;
    if (tail.length >= 4) {
      const segS = [];
      for (let i = 1; i < tail.length; i++) {
        const dx = tail[i][0] - tail[i - 1][0];
        if (dx > 1e-9) segS.push((tail[i][1] - tail[i - 1][1]) / dx);
      }
      if (segS.length >= 3) {
        const prev = segS.slice(0, -1).sort((a, b) => a - b);
        const med = prev[Math.floor(prev.length / 2)];
        if (med > 0 && segS.at(-1) < 0.72 * med) fit = tail.slice(0, -1);
      }
    }
    const n = fit.length;
    const xm = fit.reduce((a, p) => a + p[0], 0) / n;
    const ym = fit.reduce((a, p) => a + p[1], 0) / n;
    let num = 0, den = 0;
    for (const [x, y] of fit) { num += (x - xm) * (y - ym); den += (x - xm) * (x - xm); }
    const s = den > 1e-12 ? num / den : 0;
    // Anchor tangent at the last unclipped inlier so border-clipped points never offset the extrapolated ZTC
    const [xa, ya] = fit.at(-1);
    return { x: xa, y: ya, s };
  }
  function absPoints(points) {
    return (points || []).map(([x, y]) => [Math.abs(Number(x)), Math.abs(Number(y))]).filter(([x, y]) => Number.isFinite(x) && Number.isFinite(y));
  }
  function selectPrimaryTransferCurves(idvgList) {
    if (!idvgList.length) return [];
    // Never mix normal high-current transfer curves with sub-threshold (uA/mA) plots on another figure/page
    const groups = new Map();
    for (const r of idvgList) {
      const key = String(r.pdf_page || '') + '|' + String(r.figure || '');
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(r);
    }
    let best = idvgList, bestScore = -Infinity;
    for (const list of groups.values()) {
      const maxId = list.reduce((mx, r) => Math.max(mx, ...(r.points || []).map(p => Math.abs(p[1]))), 0);
      const isSub = /sub[\-\s]?threshold/i.test(String(list[0].figure || ''));
      const score = (list.length >= 2 ? 1e6 : 0) + (isSub ? -5e5 : 0) + maxId;
      if (score > bestScore) { bestScore = score; best = list; }
    }
    return best;
  }
  function pickRoomAndHotTransfer(list) {
    if (list.length < 2) return null;
    // 1. If at least 2 curves carry explicit °C labels, pick room (closest to 25°C) and hot (highest T) from that labeled subset
    const labeled = list.map(r => ({ rec: r, t: parseTraceTempC(r) })).filter(x => x.t !== null);
    if (labeled.length >= 2) {
      labeled.sort((a, b) => a.t - b.t);
      const hot = labeled.at(-1).rec;
      const roomPool = labeled.slice(0, -1);
      const room = roomPool.reduce((best, cur) => Math.abs(cur.t - 25) < Math.abs(best.t - 25) ? cur : best).rec;
      return { roomRec: room, hotRec: hot, roomTag: room.trace, hotTag: hot.trace };
    }
    // 2. Universal MOSFET physics ranking (works for unnamed curves like 黑色曲线_1/2/3):
    //    Below ZTC (low current, ~12% ID_max): higher Tj has LOWER Vth -> SMALLER |VGS| (leftmost curve).
    //    Above ZTC (high current, ~85% ID_max): higher Tj has lower mobility -> LARGER |VGS| (wider VGS span).
    const prepped = list.map(r => {
      const pts = distinctPts(absPoints(r.points));
      const maxY = pts.reduce((m, p) => Math.max(m, p[1]), 0);
      const logY = String(r.scale || '').split('/')[1] === 'log10';
      return { rec: r, pts, maxY, logY };
    }).filter(x => x.pts.length >= 3 && x.maxY > 0);
    if (prepped.length < 2) return null;
    const refIdMax = Math.min(...prepped.map(x => x.maxY));
    const lowTarget = refIdMax * 0.12;
    const highTarget = refIdMax * 0.85;
    for (const item of prepped) {
      item.vgsLow = vgsAtCurrent(item.pts, lowTarget, item.logY) ?? vgsAtCurrent(item.pts, refIdMax * 0.05, item.logY) ?? item.pts[0][0];
      item.vgsHigh = vgsAtCurrent(item.pts, highTarget, item.logY) ?? item.pts.at(-1)[0];
      item.span = item.vgsHigh - item.vgsLow;
    }
    // Sort hottest-first: smallest vgsLow (lowest Vth), tie-break by largest VGS span (lowest high-current mobility)
    prepped.sort((a, b) => (a.vgsLow - b.vgsLow) || (b.span - a.span));
    const hot = prepped[0].rec;
    // With 3 curves (e.g. -55°C / 25°C / 125-175°C), middle curve is 25°C room temp; with 2 curves, index 1 is 25°C room temp
    const room = prepped.length >= 3 ? prepped[Math.floor(prepped.length / 2)].rec : prepped[1].rec;
    return {
      roomRec: room,
      hotRec: hot,
      roomTag: room.trace + ' (常温推断)',
      hotTag: hot.trace + ' (热态推断)',
    };
  }
  function computeIdtFromPair(roomRec, hotRec) {
    const cPts = distinctPts(absPoints(roomRec.points));
    const hPts = distinctPts(absPoints(hotRec.points));
    if (cPts.length < 3 || hPts.length < 3) return { pts: [], ext: [], roomExt: [], hotExt: [], tc: null, th: null, ztc: null };
    const logY = String(roomRec.scale || '').split('/')[1] === 'log10' || String(hotRec.scale || '').split('/')[1] === 'log10';
    const x0 = Math.max(cPts[0][0], hPts[0][0]), x1 = Math.min(cPts.at(-1)[0], hPts.at(-1)[0]);
    if (x1 <= x0) return { pts: [], ext: [], roomExt: [], hotExt: [], tc: null, th: null, ztc: null };
    const xs = [...new Set([...cPts, ...hPts].map(p => p[0]).filter(v => v >= x0 && v <= x1))].sort((a, b) => a - b);
    const pts = [];
    for (const vg of xs) {
      const ic = lookupCurve(cPts, vg, logY), ih = lookupCurve(hPts, vg, logY);
      if (ic != null && ih != null) pts.push([ic, ih - ic, vg, ih]);
    }
    // 末端切线虚拟 ZTC 外推：对常温/热态各自实测末段做稳健 OLS 切线拟合（自动剔除触顶截断折点），求两切线精确交点
    const ext = [], roomExt = [], hotExt = [];
    let tc = null, th = null, ztc = null;
    const feat = diffFeatures(pts);
    const maxRoomId = pts.reduce((m, p) => Math.max(m, p[0]), 0);
    const hasHighZtc = !!(feat && feat.zeros.some(z => z[0] > maxRoomId * 0.05 && z[2] >= (feat.peak?.[2] ?? -Infinity)));
    if (pts.length >= 2 && feat && !hasHighZtc && pts.at(-1)[1] > 0) {
      tc = tailTangent(cPts);
      th = tailTangent(hPts);
      if (tc.s > th.s + 1e-6 && th.s > 0) {
        const vZtc = ((th.y - th.s * th.x) - (tc.y - tc.s * tc.x)) / (tc.s - th.s);
        const iZtc = tc.y + tc.s * (vZtc - tc.x);
        const maxEndV = Math.max(tc.x, th.x), maxEndI = Math.max(tc.y, th.y);
        if (Number.isFinite(vZtc) && Number.isFinite(iZtc) && vZtc > maxEndV && (vZtc - maxEndV) < 15 && iZtc > maxEndI) {
          ztc = { v: vZtc, i: iZtc };
          for (let k = 0; k <= 12; k++) {
            const f = k / 12;
            roomExt.push([tc.x + (vZtc - tc.x) * f, tc.y + (iZtc - tc.y) * f]);
            hotExt.push([th.x + (vZtc - th.x) * f, th.y + (iZtc - th.y) * f]);
          }
          // 右侧 IdT-Id 外推：从共同终点 x1 平滑连续过渡到虚拟 ZTC（在各自实测范围内用真实曲线，超出后用切线）
          const vSpan = vZtc - x1;
          for (let k = 0; k <= 16; k++) {
            const vg = x1 + vSpan * (k / 16);
            const ic = (vg <= tc.x) ? (lookupCurve(cPts, vg, logY) ?? (tc.y + tc.s * (vg - tc.x))) : (tc.y + tc.s * (vg - tc.x));
            const ih = (vg <= th.x) ? (lookupCurve(hPts, vg, logY) ?? (th.y + th.s * (vg - th.x))) : (th.y + th.s * (vg - th.x));
            const dI = ih - ic;
            ext.push([ic, (k === 16 && Math.abs(dI) <= 1e-6 * Math.max(1, iZtc)) ? 0 : dI, vg, ih]);
          }
        }
      }
    }
    return { pts, ext, roomExt, hotExt, tc, th, ztc };
  }
  function capMetric(m, cvMap) {
    const cossRec = cvMap.coss, cissRec = cvMap.ciss, crssRec = cvMap.crss;
    if (m === 'ratio') {
      if (!cissRec || !crssRec) return [[], '缺少 Ciss 或 Crss 曲线'];
      const logY = String(cissRec.scale || '').split('/')[1] === 'log10' || String(crssRec.scale || '').split('/')[1] === 'log10';
      const b = distinctPts(absPoints(cissRec.points)), r = distinctPts(absPoints(crssRec.points)), pts = [];
      for (const x of [...new Set([...r, ...b].map(p => p[0]))].sort((i, j) => i - j)) {
        const ci = lookupCurve(b, x, logY), cr = lookupCurve(r, x, logY);
        if (ci > 0 && cr != null) pts.push([x, cr / ci]);
      }
      return [pts, 'Crss/Ciss；共同电压范围内插值'];
    }
    if (!cossRec) return [[], '缺少 Coss 曲线'];
    const a = distinctPts(absPoints(cossRec.points)).filter(p => Number.isFinite(p[0]) && Number.isFinite(p[1]) && p[0] >= 0 && p[1] > 0);
    if (a.length < 2) return [[], 'Coss 点数不足'];
    if (m === 'deriv') {
      const dpts = [];
      for (let i = 1; i < a.length; i++) {
        const [v, c] = a[i], [u, b] = a[i - 1];
        if (c > 0 && b > 0 && v > u) dpts.push([(v + u) / 2, (1 / (c * c) - 1 / (b * b)) / (v - u)]);
      }
      return [dpts, '相邻采样点的割线斜率，横坐标为区间中点'];
    }
    const [v0, c0] = a[0];
    const vMax = a.at(-1)[0];
    if (!(c0 > 0) || v0 < 0 || vMax <= 0 || v0 > Math.max(0.5, 0.08 * vMax)) {
      return [[], '首个可读 Coss 点在 ' + fmt(v0) + ' V，缺少低压积分段'];
    }
    // Estimate C(0) for non-zero start voltage (e.g. log-X 0.1 V or 1-2 V datasheet start):
    // - When v0 <= 0.2 V: constant c0 over [0, v0] is accurate within <0.5%
    // - When v0 > 0.2 V: extrapolate non-decreasing C(0) from initial negative dC/dV slope, clamped to [c0, 1.5*c0]
    let cZero = c0;
    let lowNote = '原始曲线包含 0 V';
    if (v0 > 0) {
      if (v0 > 0.2 && a.length >= 2) {
        const idx15 = a.findIndex(p => p[0] >= v0 * 1.5);
        const kEnd = Math.min(a.length - 1, Math.max(1, idx15 > 0 ? idx15 : 1));
        const dvInit = a[kEnd][0] - v0;
        const dcInit = a[kEnd][1] - c0;
        if (dvInit > 1e-9 && dcInit < 0) {
          const s0 = dcInit / dvInit; // negative dC/dV
          cZero = Math.min(c0 * 1.5, Math.max(c0, c0 - s0 * v0));
        }
        lowNote = '0 至 ' + fmt(v0) + ' V 采用低压结电容外推近似（C0≈' + fmt(cZero) + ' pF）';
      } else {
        lowNote = '0 至 ' + fmt(v0) + ' V 采用首点电容近似';
      }
    }
    let Q = v0 > 0 ? (v0 * (cZero + c0) / 2) : 0;
    let E = v0 > 0 ? (v0 * v0 * (cZero + 2 * c0) / 6) : 0;
    const pts = v0 > 0 ? [[v0, m === 'er' ? (2 * E / (v0 * v0)) : (Q / v0)]] : [];
    for (let i = 1; i < a.length; i++) {
      const [v, c] = a[i], [u, b] = a[i - 1], h = v - u;
      if (!(h > 0) || !(c > 0) || !(b > 0)) continue;
      Q += h * (b + c) / 2;
      E += h * (u * (b + c) / 2 + h * (b + 2 * c) / 6);
      if (v > 0) pts.push([v, m === 'er' ? 2 * E / (v * v) : Q / v]);
    }
    return [pts, '分段线性积分；' + lowNote];
  }

  /* =========================================================================
   * 4. #comparator 交互式曲线对比（严格对齐原单页版 comparator.js：仅展示 Id–Vgs/IdT–Id、C–V 派生、Qg）
   * ========================================================================= */
  (function initComparator() {
    const box = q('#comparator');
    if (!box) return;
    const famMap = {
      IDVG_TEMP: { label: 'Id–Vgs · 转移特性（含 IdT–Id 热稳定性）', raw: ['idvg'], derived: ['idt'] },
      CV:        { label: 'C–V · 电容特性（含 Crss/Ciss · Coss(er) · Coss(tr)）', raw: ['ciss', 'coss', 'crss'], derived: ['ratio', 'er', 'tr', 'deriv'] },
      QG:        { label: 'Qg · 栅电荷', raw: ['qg'], derived: [] },
    };
    const metricLabels = {
      idvg: 'Id–Vgs', idt: 'IdT–Id',
      ciss: 'Ciss', coss: 'Coss', crss: 'Crss',
      ratio: 'Crss/Ciss', er: 'Coss(er)', tr: 'Coss(tr)', deriv: 'd(Coss⁻²)/d|VDS|',
      qg: 'Qg–Vgs',
    };
    const axesLabel = {
      idvg: ['|VGS| (V)', '|ID| (A)'],
      idt: ['常温 |ID| (A)', 'Δ|ID| (A)'],
      cap: ['|VDS| (V)', '电容 (pF)'],
      ratio: ['|VDS| (V)', 'Crss/Ciss (1)'],
      deriv: ['|VDS| (V)', 'd(Coss⁻²)/d|VDS| (pF⁻²/V)'],
      qg: ['Qg (nC)', '|VGS| (V)'],
    };

    const primaryIdvg = selectPrimaryTransferCurves(records.filter(r => r.family === 'IDVG_TEMP' || r.family === 'IDVG'));
    const byFam = {
      IDVG_TEMP: primaryIdvg,
      CV: records.filter(r => r.family === 'CV'),
      QG: records.filter(r => r.family === 'QG' || r.family === 'Qg'),
    };
    const availFams = Object.keys(famMap).filter(k => byFam[k].length > 0);
    if (!availFams.length) {
      box.innerHTML = '<p class="hint">该规格书暂未识别出 Id–Vgs / C–V / Qg 对比曲线族（其余曲线请见下方“逐图核对”）。</p>';
      return;
    }

    box.innerHTML =
      '<div class="controls"><label>对比对象 <select id="cmpFamily">' +
        availFams.map(k => '<option value="' + k + '">' + esc(famMap[k].label) + ' (' + byFam[k].length + ')</option>').join('') +
      '</select></label>' +
      '<label><input type="checkbox" id="cmpDots"> 显示采样点</label>' +
      '<button type="button" id="cmpExport">导出所选数据 CSV</button></div>' +
      '<fieldset><legend>规格书曲线</legend><div id="cmpRaw"></div></fieldset>' +
      '<fieldset id="cmpDerivedBox"><legend>计算指标</legend><div id="cmpDerived"></div></fieldset>' +
      '<details id="cmpTraceBox"><summary>选择具体温度、偏置或曲线</summary><div id="cmpTraces"></div></details>' +
      '<small>拖动截线或输入指定值，可同时读取各条曲线的交点。CSV 含 1% 间距插值点；这里核对的是数字化曲线，不是器件实测精度。</small>' +
      '<div id="cmpWarnings"></div><div id="cmpPlots"></div>' +
      '<details><summary>计算方法与读数范围</summary>' +
      '<p>Δ|ID| = 同一 VGS 下的热态 |ID| − 常温 |ID|，不除以温差。左侧为转移特性 Id–Vgs，右侧为 Δ|ID| 对常温 |ID|；标记给出采样峰值和采样折线的零点（ZTC），填色表示热态电流较大的正温度系数区段（Δ|ID| > 0）。无零点时按末段斜率切线外推虚拟 ZTC。</p>' +
      '<p>Crss/Ciss 只在两条曲线的共同范围内作线性插值。Coss(tr) = ∫Coss dv / V，Coss(er) = 2∫v Coss dv / V²，按采样点分段线性积分；若首点 VDS > 0 且不超过 0.5 V 或末端电压的 8%，0 至首点段自动采用首点电容（≤0.2 V）或受限结电容斜率外推（>0.2 V）补齐低压积分，确保对数横轴与非零起点规格书均可稳定输出 Coss(er) 与 Coss(tr)。</p></details>';

    const wanted = new Set(Object.keys(metricLabels));
    const muted = new Set();
    const cutPositions = new Map();
    let activeSeries = [];

    const mkChoices = (entries, attr, set) => entries.map(([k, lb]) =>
      '<label><input type="checkbox" ' + attr + '="' + esc(k) + '" ' + (set.has(k) ? 'checked' : '') + '> ' + esc(lb) + '</label>'
    ).join(' ');

    const vgsSign = String(specs.ch || 'N').toUpperCase().startsWith('P') ? -1 : 1;
    const ptKey = p => Number(p[0]).toPrecision(10) + ',' + Number(p[1]).toPrecision(10);

    function collectFamily(fk) {
      const fam = famMap[fk], list = byFam[fk] || [], items = [];
      const add = (m, z, tag, rawPts, method, opts = {}) => {
        const group = ['ciss', 'coss', 'crss', 'er', 'tr'].includes(m) ? 'cap' : m;
        // Plot & denseRun ALWAYS operate in magnitude coordinates (|VGS|, |ID|, |VDS|), preserving signed ΔId on idt
        const pts = (m === 'idt' || m === 'deriv') ? rawPts : absPoints(rawPts);
        const logCols = z.scale ? z.scale.split('/').flatMap((v, i) => v === 'log10' ? [i] : []) : [];
        const tempFromCond = (String(z.conditions || '').match(/T[ACJ]\s*=\s*[−-]?\d+(?:\.\d+)?\s*°C/i) || [])[0] || '';
        const tempFromTrace = parseTraceTempC(z) !== null ? (parseTraceTempC(z) + ' °C') : '';
        const t = {
          u: device, m, group, key: [fk, m, z.id, tag].join('/'),
          label: device + ' · ' + metricLabels[m] + (tag ? ' · ' + tag : ''),
          temp: opts.temp || tempFromTrace || tempFromCond || '未注明',
          cond: z.conditions || '', page: z.pdf_page, fig: z.figure || '',
          xName: z.x, yName: z.y, points: pts, method, sign: vgsSign, ...opts,
        };
        t.sampleKeys = new Set(pts.map(ptKey));
        t.dense = denseRun(pts, 1, ['ciss', 'coss', 'crss', 'idvg', 'qg'].includes(m) ? logCols : []);
        t.denseExt = denseRun(t.ext || [], 1);
        items.push(t);
      };

      const cvMap = {};
      if (fk === 'CV') {
        for (const z of list) {
          const lb = String(z.trace || '').toLowerCase();
          if (lb.includes('ciss')) cvMap.ciss = z;
          else if (lb.includes('coss')) cvMap.coss = z;
          else if (lb.includes('crss')) cvMap.crss = z;
        }
        // Fallback by HIGH-VDS (rightmost 28%) median |C|: Ciss > Coss > Crss universally (even for SuperJunction)
        if (!cvMap.ciss && list.length >= 3) {
          const hiMedY = rec => {
            const pts = distinctPts(absPoints(rec.points));
            if (!pts.length) return -Infinity;
            const half = pts.slice(Math.floor(pts.length * 0.72)).map(p => p[1]).sort((a, b) => a - b);
            return half[Math.floor(half.length / 2)] ?? -Infinity;
          };
          const ranked = [...list].sort((a, b) => hiMedY(b) - hiMedY(a));
          cvMap.ciss = ranked[0]; cvMap.coss = ranked[1]; cvMap.crss = ranked[2];
        }
      }

      const idtPair = (fk === 'IDVG_TEMP') ? pickRoomAndHotTransfer(list) : null;
      const idtData = idtPair ? computeIdtFromPair(idtPair.roomRec, idtPair.hotRec) : null;

      for (const m of [...fam.raw, ...fam.derived].filter(x => wanted.has(x))) {
        if (fk === 'CV') {
          if (['ciss', 'coss', 'crss'].includes(m)) {
            if (cvMap[m]) add(m, cvMap[m], '', cvMap[m].points, '规格书数字化采样');
          } else {
            const [pts, method] = capMetric(m, cvMap);
            const refZ = m === 'ratio' ? (cvMap.crss || list[0]) : (cvMap.coss || list[0]);
            if (refZ) add(m, refZ, '', pts, method);
          }
        } else if (m === 'idt') {
          if (idtPair && idtData && idtData.pts.length) {
            add('idt', idtPair.roomRec, idtPair.roomTag + ' → ' + idtPair.hotTag, idtData.pts, '转移原图同栅压插值差分', {
              temp: idtPair.roomTag + ' → ' + idtPair.hotTag,
              cold: idtPair.roomTag, hot: idtPair.hotTag,
              features: diffFeatures(idtData.pts), ext: idtData.ext,
            });
          }
        } else if (m === 'idvg') {
          for (const z of list) {
            const zAbs = absPoints(z.points);
            let ext = [];
            if (idtPair && idtData && idtData.ztc && zAbs.length) {
              if (z === idtPair.roomRec) ext = idtData.roomExt;
              else if (z === idtPair.hotRec) ext = idtData.hotExt;
              else if (idtData.tc) {
                // Additional non-crossing cold curve (e.g. -55°C): extrapolate along its own upper-tail tangent only when it passes near the room/hot ZTC
                const tz = tailTangent(zAbs);
                if (tz.s > 0 && idtData.ztc.v > tz.x) {
                  const iAtZtc = tz.y + tz.s * (idtData.ztc.v - tz.x);
                  if (Number.isFinite(iAtZtc) && iAtZtc > tz.y && Math.abs(iAtZtc - idtData.ztc.i) <= 0.15 * Math.max(1, idtData.ztc.i)) {
                    for (let k = 0; k <= 12; k++) {
                      const f = k / 12;
                      ext.push([tz.x + (idtData.ztc.v - tz.x) * f, tz.y + (iAtZtc - tz.y) * f]);
                    }
                  }
                }
              }
            }
            const role = idtPair ? (z === idtPair.hotRec ? ' · 热态' : (z === idtPair.roomRec ? ' · 常温' : '')) : '';
            add(m, z, z.trace + role + ' (p.' + z.pdf_page + ')', zAbs, '规格书数字化采样', { ext });
          }
        } else {
          for (const z of list) add(m, z, z.trace + ' (p.' + z.pdf_page + ')', z.points, '规格书数字化采样');
        }
      }
      return items;
    }

    function paint(group, series) {
      const div = document.createElement('section'); div.className = 'cmpPlot';
      const [xl, yl] = axesLabel[group] || [series[0].xName || 'X', series[0].yName || 'Y'];
      div.innerHTML = '<h4>' + esc(yl) + ' 对 ' + esc(xl) + '</h4>' +
        '<svg viewBox="0 0 660 315" role="img" aria-label="' + esc(yl + ' 对 ' + xl) + '"></svg>' +
        '<div class="cmpLegend"></div><label class="cutLabel"></label><output style="display:block"></output><ul class="cmpFeatures"></ul>';
      q('#cmpPlots').append(div);
      const svg = div.querySelector('svg'), out = div.querySelector('output'), ul = div.querySelector('ul');
      let xmin = Infinity, xmax = -Infinity, ymin = Infinity, ymax = -Infinity;
      for (const t of series) for (const [x, y] of [...t.points, ...(t.ext || [])]) {
        xmin = Math.min(xmin, x); xmax = Math.max(xmax, x); ymin = Math.min(ymin, y); ymax = Math.max(ymax, y);
      }
      if (group === 'idt') { ymin = Math.min(ymin, 0); ymax = Math.max(ymax, 0); }
      const X = x => 85 + 550 * (x - xmin) / (xmax - xmin || 1);
      const Y = y => 256 - 210 * (y - ymin) / (ymax - ymin || 1);
      const xy = p => X(p[0]).toFixed(1) + ',' + Y(p[1]).toFixed(1);

      let grid = '', fills = '', lines = '', marks = '';
      for (let i = 0; i <= 4; i++) {
        const x = xmin + (xmax - xmin) * i / 4, y = ymin + (ymax - ymin) * i / 4;
        grid += '<path d="M' + X(x).toFixed(1) + ' 46V256 M85 ' + Y(y).toFixed(1) + 'H635" stroke="#d8e3df"/>' +
          '<text x="' + X(x).toFixed(1) + '" y="278" text-anchor="middle" font-size="11">' + fmt(x) + '</text>' +
          '<text x="79" y="' + (Y(y) + 4).toFixed(1) + '" text-anchor="end" font-size="11">' + fmt(y) + '</text>';
      }
      const legend = [];
      series.forEach((t, idx) => {
        const color = COLORS[idx % COLORS.length], dash = DASHES[Math.floor(idx / COLORS.length) % DASHES.length];
        legend.push('<span style="display:inline-flex;align-items:center;margin-right:10px"><svg style="width:28px;height:8px;cursor:default" viewBox="0 0 28 8"><path d="M0 4H28" stroke="' + color + '" stroke-width="3" stroke-dasharray="' + dash + '"/></svg>' + esc(t.label) + '</span>');
        lines += '<polyline fill="none" stroke="' + color + '" stroke-width="2.2" stroke-dasharray="' + dash + '" points="' + t.dense.map(xy).join(' ') + '"/>';
        if (q('#cmpDots').checked) lines += '<path fill="none" stroke="' + color + '" stroke-width="3.5" stroke-linecap="round" d="' + t.points.map(pt => 'M' + xy(pt) + 'h.01').join('') + '"/>';
        if (t.ext?.length) {
          lines += '<polyline fill="none" stroke="' + color + '" stroke-width="2.4" stroke-linecap="round" stroke-dasharray="1 5" points="' + t.ext.map(xy).join(' ') + '"/>';
          const z = t.ext.at(-1);
          marks += '<circle cx="' + X(z[0]).toFixed(1) + '" cy="' + Y(z[1]).toFixed(1) + '" r="5" fill="#fff" stroke="' + color + '" stroke-width="2"/>';
        }
        if (t.features) {
          const f = t.features, ranges = [];
          for (const run of f.positive) {
            fills += '<polygon fill="' + color + '" fill-opacity=".16" points="' + X(run[0][0]).toFixed(1) + ',' + Y(0).toFixed(1) + ' ' + run.map(xy).join(' ') + ' ' + X(run.at(-1)[0]).toFixed(1) + ',' + Y(0).toFixed(1) + '"/>';
            const ids = run.map(a => a[0]);
            ranges.push(fmt(Math.min(...ids)) + '–' + fmt(Math.max(...ids)) + ' A');
          }
          const li = document.createElement('li');
          li.innerHTML = '<strong>' + esc(t.label) + '</strong> · p.' + esc(t.page) + '<br>';
          for (const [nm, pt] of [['峰值', f.peak], ...f.zeros.map((p, j) => ['零点 ' + (j + 1), p]), ...(t.ext?.length ? [['虚拟 ZTC', t.ext.at(-1)]] : [])]) {
            const sx = X(pt[0]).toFixed(1), sy = Y(pt[1]).toFixed(1);
            if (nm !== '虚拟 ZTC') marks += '<path transform="translate(' + sx + ' ' + sy + ')" d="' + (nm === '峰值' ? 'M0 -6L6 5H-6Z' : 'M0 -6L6 0 0 6 -6 0Z') + '" fill="' + color + '" stroke="#fff" stroke-width="1.3"/>';
            const btn = document.createElement('button'); btn.type = 'button';
            btn.textContent = (nm === '峰值' ? '▲ ' : nm === '虚拟 ZTC' ? '○ ' : '◆ ') + nm + '：ΔId ' + fmt(pt[1]) + ' A，Id ' + fmt(pt[0]) + ' A，Vgs ' + fmt(pt[2]) + ' V';
            btn.onclick = () => setCut(pt[1]);
            li.append(btn);
          }
          li.append(document.createElement('br'), document.createTextNode((f.zeros.length ? '' : '共同采样区内未见零点。') + 'ΔId > 0 的常温 |ID| 范围：' + (ranges.join('；') || '无') + '。零点本身不计入正区间。'));
          ul.append(li);
        }
      });
      svg.innerHTML = grid + fills + (group === 'idt' ? '<path d="M85 ' + Y(0).toFixed(1) + 'H635" stroke="#4d625d" stroke-dasharray="4 4"/>' : '') +
        lines + marks + '<text x="85" y="28" font-size="12" font-weight="600">' + esc(yl) + '</text><text x="360" y="305" text-anchor="middle" font-size="12" font-weight="600">' + esc(xl) + '</text><g class="cutMarks"></g>';
      div.querySelector('.cmpLegend').innerHTML = legend.join('');
      if (series.some(t => t.ext?.length)) div.querySelector('.cmpLegend').append('　···· 端点切线外推　○ 虚拟 ZTC');
      if (group === 'idt') {
        const btn = document.createElement('button'); btn.type = 'button'; btn.className = 'export-idt';
        btn.textContent = '导出本图 IdT–Id CSV';
        btn.onclick = () => exportCmpSeries(series, device + '_IdT-Id');
        div.append(btn);
      }

      const horizontal = group === 'idvg' || group === 'idt', k = horizontal ? 1 : 0, lo = k ? ymin : xmin, hi = k ? ymax : xmax;
      const label = div.querySelector('.cutLabel'), input = document.createElement('input'), layer = svg.querySelector('.cutMarks');
      input.type = 'number'; input.step = 'any'; input.style.width = '9em';
      label.append((horizontal ? '横截线 · ' : '竖截线 · ') + (k ? yl : xl) + ' ', input);

      function setCut(v, sync = true) {
        if (!Number.isFinite(v)) { layer.replaceChildren(); out.textContent = '请输入截线位置。'; return; }
        if (sync) input.value = Number(v.toPrecision(8));
        cutPositions.set(group, v);
        let ink = (v < lo || v > hi) ? '' : '<path stroke="#29364a" stroke-width="1.6" stroke-dasharray="5 3" d="' + (horizontal ? 'M85 ' + Y(v).toFixed(1) + 'H635' : 'M' + X(v).toFixed(1) + ' 46V256') + '"/>';
        out.replaceChildren();
        series.forEach((t, idx) => {
          let found = false;
          const emittedOther = [];
          for (const [run, tag] of [[t.dense, '曲线内'], [t.denseExt, '切线外推']]) {
            const hits = [];
            for (let j = 1; j < run.length; j++) {
              const a = run[j - 1], b = run[j], d = b[k] - a[k];
              if (v < Math.min(a[k], b[k]) || v > Math.max(a[k], b[k])) continue;
              const u = d ? mixPoint(a, b, (v - a[k]) / d) : a;
              const eps = 1e-6 * Math.max(1, Math.abs(u[1 - k]));
              if (emittedOther.some(prev => Math.abs(prev - u[1 - k]) <= eps)) continue;
              if (!hits.length || Math.abs(hits.at(-1)[1 - k] - u[1 - k]) > eps) hits.push(u);
            }
            for (const u of hits) {
              found = true;
              emittedOther.push(u[1 - k]);
              const row = document.createElement('div');
              const vgSigned = t.m === 'idt' ? fmt(u[2] * t.sign) : (t.m === 'idvg' ? fmt(u[0] * t.sign) : (t.m === 'qg' ? fmt(u[1] * t.sign) : null));
              row.textContent = tag + ' · ' + t.label + '：' + xl + ' ≈ ' + fmt(u[0]) + '，' + yl + ' ≈ ' + fmt(u[1]) +
                (vgSigned !== null && (t.m === 'idt' || t.sign < 0) ? '，VGS ≈ ' + vgSigned + ' V' : '') +
                (t.m === 'idt' ? '，热态 |ID| ≈ ' + fmt(u[3]) + ' A' : '');
              out.append(row);
              ink += '<circle r="4" fill="#fff" stroke="' + COLORS[idx % COLORS.length] + '" stroke-width="2" cx="' + X(u[0]).toFixed(1) + '" cy="' + Y(u[1]).toFixed(1) + '"/>';
            }
          }
          if (!found) {
            const row = document.createElement('div'); row.textContent = t.label + '：该截线无交点'; out.append(row);
          }
        });
        layer.innerHTML = ink;
      }
      input.oninput = () => setCut(input.valueAsNumber, false);
      function move(e) {
        const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(svg.getScreenCTM().inverse());
        const f = Math.min(1, Math.max(0, horizontal ? (256 - p.y) / 210 : (p.x - 85) / 550));
        setCut(lo + f * (hi - lo));
      }
      svg.onpointerdown = e => { if (e.button !== 0) return; svg.setPointerCapture(e.pointerId); move(e); };
      svg.onpointermove = e => { if (svg.hasPointerCapture(e.pointerId)) move(e); };
      svg.onpointerup = e => { if (svg.hasPointerCapture(e.pointerId)) svg.releasePointerCapture(e.pointerId); };
      setCut(cutPositions.get(group) ?? (lo + hi) / 2);
    }

    function renderGraph() {
      const fk = q('#cmpFamily').value, fam = famMap[fk];
      q('#cmpRaw').innerHTML = mkChoices(fam.raw.map(k => [k, metricLabels[k]]), 'data-metric', wanted);
      q('#cmpDerived').innerHTML = mkChoices(fam.derived.map(k => [k, metricLabels[k]]), 'data-metric', wanted);
      q('#cmpDerivedBox').hidden = !fam.derived.length;
      const all = collectFamily(fk), avail = all.filter(t => t.points.length);
      q('#cmpTraces').innerHTML = mkChoices(avail.map(t => [t.key, t.label]), 'data-trace', new Set(avail.filter(t => !muted.has(t.key)).map(t => t.key)));
      activeSeries = avail.filter(t => !muted.has(t.key));
      q('#cmpExport').disabled = !activeSeries.length;
      q('#cmpWarnings').textContent = all.filter(t => !t.points.length).map(t => t.label + '：' + t.method + '。').join(' ');
      q('#cmpPlots').replaceChildren();
      for (const group of new Set(activeSeries.map(t => t.group))) paint(group, activeSeries.filter(t => t.group === group));
      if (!activeSeries.length) q('#cmpPlots').textContent = '没有可绘制的曲线。请选择比较量和对应的曲线。';
    }

    function exportCmpSeries(series, filename) {
      const data = [['器件', '比较量', '线别', '记录类型', '温度', '常温', '高温', '测试条件', '手册页', '原图', 'X量及单位', 'Y量及单位', 'X', 'Y', 'VGS_V（带符号）', '热态_abs_ID_A', 'ΔId>0', '方法']];
      const vgVal = (t, p) => t.m === 'idt' ? (p[2] * t.sign) : (t.m === 'idvg' ? (p[0] * t.sign) : (t.m === 'qg' ? (p[1] * t.sign) : ''));
      for (const t of series) {
        const [xl, yl] = axesLabel[t.group] || [t.xName || 'X', t.yName || 'Y'];
        const append = (p, type, method = t.method, forcePos = null) => {
          const isPos = forcePos !== null ? forcePos : (p[1] > 0);
          data.push([
            t.u, metricLabels[t.m] || t.m, t.label, type, t.temp || '', t.cold || '', t.hot || '',
            t.cond || '', t.page, t.fig, xl, yl, p[0], p[1], vgVal(t, p),
            t.m === 'idt' ? p[3] : '', t.m === 'idt' ? (isPos ? '是' : '否') : '', method,
          ]);
        };
        for (const p of t.dense) append(p, t.sampleKeys.has(ptKey(p)) ? '曲线点' : '曲线插值点');
        if (t.ext?.length) {
          const mExt = '高 |VGS| 端原图末段切线外推；非实测';
          t.denseExt.forEach((p, i) => append(p, i === t.denseExt.length - 1 ? '虚拟 ZTC' : (i === 0 ? '外推起点' : '切线外推点'), mExt));
        }
        if (t.features) {
          append(t.features.peak, '采样峰值');
          for (const z of t.features.zeros) append(z, '零点（采样折线）', t.method, false);
          t.features.positive.forEach((r, i) => {
            append(r[0], '正区段 ' + (i + 1) + ' 起点', t.method, true);
            append(r.at(-1), '正区段 ' + (i + 1) + ' 终点', t.method, true);
          });
        }
      }
      downloadCsv(filename, data);
    }

    box.onchange = e => {
      const el = e.target;
      if (el.dataset.metric !== undefined) wanted[el.checked ? 'add' : 'delete'](el.dataset.metric);
      else if (el.dataset.trace !== undefined) muted[el.checked ? 'delete' : 'add'](el.dataset.trace);
      renderGraph();
    };
    q('#cmpExport').onclick = () => exportCmpSeries(activeSeries, device + '_所选曲线');
    renderGraph();
  })();

  /* =========================================================================
   * 5. .soabox 安全工作区 SOA 逐线读数器（原图编号定位 + 对数插值 + CSV 导出）
   * ========================================================================= */
  (function initSoa() {
    const soaPlots = summaries.filter(s => s.status === 'ok' && s.kind === 'SOA');
    const soaWrap = q('#soa-section');
    if (!soaWrap) return;
    if (!soaPlots.length) {
      soaWrap.innerHTML = '<summary>查看主器件的规格书 SOA（本规格书未检出标准 SOA 图）</summary><p class="hint">本 PDF 中未识别出标准 Safe Operating Area 坐标图。</p>';
      return;
    }
    const pp = q('#panelpick'), branch = q('#branch'), cutInp = q('#cut-at');
    pp.replaceChildren(...soaPlots.map((p, i) => new Option('p.' + p.page + ' · ' + (p.figure || 'SOA #' + p.plot_id), i)));

    const curPlot = () => soaPlots[Number(pp.value) || 0];
    const curLines = () => {
      const p = curPlot();
      return (p.record_ids || []).map(id => recById[id]).filter(Boolean);
    };
    const selLines = () => curLines().filter((_, i) => branch.value === '*' || i === Number(branch.value));

    function loadPanel() {
      const p = curPlot(), lines = curLines();
      q('#simg').src = p.raw_image || p.overlay;
      branch.replaceChildren(new Option('全部曲线 (' + lines.length + ')', '*'), ...lines.map((l, i) => new Option(l.trace, i)));
      q('#scond').textContent = device + ' · p.' + p.page + ' · ' + (p.figure || 'SOA') + '　' + (p.conditions || '');
      const rng = p.range || [1, 100, 0.1, 100];
      if (!cutInp.dataset.touched) {
        const mid = p.logx && rng[0] > 0 ? Math.sqrt(rng[0] * rng[1]) : 0.5 * (rng[0] + rng[1]);
        cutInp.value = Number(mid.toPrecision(2));
      }
      readCut();
    }

    function readCut() {
      const p = curPlot(), v = cutInp.valueAsNumber, marks = q('#cut-marks'), o = q('#readout');
      marks.replaceChildren(); o.replaceChildren();
      const linear = !p.logx;
      if (!Number.isFinite(v) || (!linear && v <= 0)) { o.textContent = '请输入有效的 |VDS| (V)。'; return; }
      let cutX = null, drawn = 0;
      const colors = ['#8f0046', '#005c91', '#00734e', '#7439a8', '#aa4018', '#0f6a73', '#9a5b00'];
      selLines().forEach((l, j) => {
        const pts = l.points || [], fracs = l.points_frac || [];
        const hits = [];
        for (let i = 1; i < pts.length; i++) {
          const a = pts[i - 1], b = pts[i], fa = fracs[i - 1], fb = fracs[i];
          if (!fa || !fb) continue;
          const lo = Math.min(a[0], b[0]), hi = Math.max(a[0], b[0]), tol = 1e-9 * Math.max(1, hi);
          if (v < lo - tol || v > hi + tol) continue;
          const f = (hi - lo <= tol) ? 0 : (linear ? (v - a[0]) / (b[0] - a[0]) : Math.log(v / a[0]) / Math.log(b[0] / a[0]));
          const fc = Math.max(0, Math.min(1, f));
          const yVal = (!p.logy || a[1] <= 0 || b[1] <= 0) ? (a[1] + fc * (b[1] - a[1])) : Math.exp(Math.log(a[1]) + fc * (Math.log(b[1]) - Math.log(a[1])));
          hits.push([fa[0] + fc * (fb[0] - fa[0]), fa[1] + fc * (fb[1] - fa[1]), v, yVal]);
        }
        hits.sort((a, b) => a[3] - b[3]);
        const ded = hits.filter((pt, idx) => !idx || Math.abs(pt[3] - hits[idx - 1][3]) > 1e-4 * Math.max(1, pt[3]));
        const id = j + 1, color = colors[j % colors.length];
        const row = document.createElement('div'); row.style.color = color;
        const xSpan = pts.length ? [Math.min(...pts.map(pt => pt[0])), Math.max(...pts.map(pt => pt[0]))] : null;
        const missMsg = xSpan ? ('生效区间 ' + fmt(xSpan[0]) + '–' + fmt(xSpan[1]) + ' V（当前 ' + fmt(v) + ' V 不在此区间）') : '该横坐标没有数字化线段';
        row.textContent = id + ' · ' + l.trace + '：' + (ded.length ? ded.map(pt => fmt(pt[3]) + ' A').join(' / ') : missMsg);
        o.append(row);
        for (const pt of ded) {
          cutX = pt[0];
          const dot = document.createElement('span');
          dot.textContent = id; dot.title = l.trace + ' ' + fmt(pt[3]) + ' A';
          dot.style.cssText = 'position:absolute;transform:translate(-50%,-50%);border-radius:50%;border:1px solid #fff;color:#fff;font:bold 12px/16px sans-serif;text-align:center;min-width:16px;background:' + color + ';left:' + (100 * pt[0]).toFixed(3) + '%;top:' + (100 * pt[1]).toFixed(3) + '%;z-index:1';
          marks.append(dot); drawn++;
        }
      });
      if (drawn && cutX != null) {
        const bar = document.createElement('i');
        bar.style.cssText = 'position:absolute;top:0;bottom:0;border-left:1.5px dashed #963050;left:' + (100 * cutX).toFixed(3) + '%';
        marks.prepend(bar);
      }
    }

    pp.onchange = loadPanel;
    branch.onchange = readCut;
    cutInp.oninput = () => { cutInp.dataset.touched = '1'; readCut(); };
    q('#soacsv').onclick = () => {
      const p = curPlot();
      const rows = [['器件', '页', '图', '条件', '曲线', 'VDS (V)', 'ID (A)']];
      for (const l of selLines()) for (const pt of l.points) rows.push([device, p.page, p.figure, p.conditions, l.trace, pt[0], pt[1]]);
      downloadCsv(device + '_SOA_p' + p.page, rows);
    };
    loadPanel();
  })();
})();
