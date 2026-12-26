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
/* 第二部分交互控制器：保留原 7 拓扑排版与预设库机制，改为“输入条件/导入预设后点击执行”并支持阶段一自动预填与阶段三工况移交 */
(() => {
  const E = window.LOSS_ENGINE;
  const { PKG_PRESETS, CONFIGS, SLOTS, DEV_FIELDS, TOPO_LABELS, show, defaultPlanFor, slotGateSpec, evalOnResistance, compute, presetTotalLabel, buildLossSnapshot } = E;

  const API_BASE = location.protocol === 'file:' ? 'http://127.0.0.1:8765' : '';
  const urlParams = new URLSearchParams(location.search);
  let activeRunId = urlParams.get('run') || '';
  const shouldAutoFill = urlParams.get('autofill') === '1';
  function syncNavLinks(rid) {
    const n1 = document.getElementById('nav-s1');
    const n3 = document.getElementById('nav-s3');
    const openBtn = document.getElementById('btn-open-s1');
    if (rid) {
      const s1Href = (location.protocol === 'file:' ? API_BASE + '/' : '') + 'runs/' + encodeURIComponent(rid) + '/stage1_result.html';
      n1.href = s1Href;
      n1.hidden = false;
      if (openBtn) { openBtn.href = s1Href; openBtn.hidden = false; }
      n3.href = 'stage3_gecko.html?run=' + encodeURIComponent(rid) + '&autofill=1';
    } else {
      n1.hidden = true;
      if (openBtn) openBtn.hidden = true;
      n3.href = 'stage3_gecko.html';
    }
  }
  syncNavLinks(activeRunId);

  const sectionApis = {};

  function setupManualSection(sec) {
    const t = sec.id;
    const [defaults, modes, drv] = CONFIGS[t];
    const [vin, vo, i, limit, f, l, c] = defaults;
    const load = t === 'load', power = t !== 'pfc' && !load && t !== 'llc';

    const svg = sec.querySelector('svg.circuit');
    svg.innerHTML = window.SCHEMATICS[t] || '';
    svg.setAttribute('viewBox', '0 0 450 270');
    const svgns = 'http://www.w3.org/2000/svg';
    const labels = [240, 260].map(y => {
      const z = document.createElementNS(svgns, 'text');
      z.setAttribute('x', '225'); z.setAttribute('y', y);
      svg.append(z);
      return z;
    });

    const opBox = sec.querySelector('.opbox');
    const devPanel = sec.querySelector('.devpanel');
    const article = sec.querySelector('article');
    const table = sec.querySelector('table.restable');
    const liveHead = table.tHead;
    const liveBody = table.tBodies[0];

    const plans = [defaultPlanFor(t), defaultPlanFor(t)];
    const planIds = [1, 2];
    const enabled = [true, true];
    let nextId = 3;
    let lastCalc = null;

    const field = (id, label, val) => '<label>' + label + '<input type="number" step="any" data-key="' + id + '" value="' + val + '"></label>';
    const select = (id, label, arr) => '<label>' + label + '<select class="' + id + '">' + arr.map((v, j) => '<option value="' + j + '">' + v + '</option>').join('') + '</select></label>';

    let opHtml = select('regime', '工作模式', modes) +
      field('vin', t === 'pfc' ? 'VIN（Vac RMS）' : 'VIN（V）', vin) +
      field('vout', load ? '最低 VOUT（V）' : '目标 VOUT（V）', vo) +
      field('amps', 'ILOAD（A）', Number(i.toPrecision(13))) +
      field('limit', load ? '最大电压变化（mV）' : '最大输出纹波（mVpp）', limit) +
      field('cap', '有效输出电容（µF）', c);
    if (!load) opHtml += field('khz', '开关频率（kHz）', f) + field('ind', t === 'llc' ? 'Lr（µH）' : t === 'fly' ? '原边 Lp（µH）' : '每只电感（µH）', l);
    if (power) opHtml += field('esr', '输出电容 ESR（mΩ）', drv.esr ?? 0);
    if (t === 'fly' || t === 'forward') opHtml += field('ratio', t === 'fly' ? '匝比 Np/Ns' : '匝比 Ns/Np', t === 'fly' ? 2 : 1);
    if (t === 'llc') opHtml += field('extra', 'Cr（nF）', 24) + field('lm', '励磁电感 Lm（µH）', 280) + field('nLlc', '变压器匝比 Np/Ns', 17.0);
    if (load) opHtml += field('step', '负载阶跃 ΔI（A）', 1) + field('extra', '启动 / 保持时间（ms）', 1);
    opHtml += select('tempMode', '温度输入口径', ['工作结温 TJ', '环境温度 TA（自动 +10 °C 评估 TJ）']) + field('temp', '设定温度（°C）', 25);
    if (!load) opHtml += field('gate', 'N 管驱动 |VGS|（V）', drv.gate);
    if (load || t === 'bq' || t === 'forward') opHtml += field('pgate', 'P 管驱动 |VGS|（V）', drv.pgate ?? 10);
    if (!load) {
      opHtml += field('rgOn', '驱动开通回路外阻 Rdrv,on（Ω）', drv.rgOn) +
        field('rgOff', '驱动关断回路外阻 Rdrv,off（Ω）', drv.rgOff) +
        field('lCsi', '封装共源电感 Lcsi（nH）', drv.lCsi ?? 0.45) +
        '<label>封装 Lcsi 快捷填入<select class="pkgPreset"><option value="">— 选择封装 —</option>' +
        PKG_PRESETS.map(([lb, v]) => '<option value="' + v + '">' + lb + '</option>').join('') + '</select></label>';
    }
    if (['buck', 'bq', 'fly', 'pfc', 'forward'].includes(t)) opHtml += field('ton', '手填开通时间（ns，留空自动）', '') + field('toff', '手填关断时间（ns，留空自动）', '');
    if (['buck', 'bq', 'forward', 'llc'].includes(t)) opHtml += field('dead', '每边沿死区时间（ns）', drv.dead ?? 15);
    if (t === 'llc') opHtml += field('irms', '手填单管 RMS（A，留空基波估算）', '');

    opBox.innerHTML = '<strong>1. 电路工作点与驱动条件（输入条件或加载预设后点击执行）</strong><div class="opfields">' + opHtml + '</div>' +
      '<div class="topoPreset"><strong>本拓扑预设评估方案</strong>' +
      '<input type="text" class="presetName" placeholder="输入预设名称（留空自动命名）">' +
      '<button type="button" class="savePreset">保存当前为预设方案</button>' +
      '<select class="topoPresetPick"><option value="">— 选择本拓扑已存预设 (0) —</option></select>' +
      '<button type="button" class="applyPreset" disabled>填入选定预设</button>' +
      '<button type="button" class="delPreset" disabled>删除所选</button></div>' +
      '<p class="presetMsg" aria-live="polite"></p>' +
      '<div class="btnrow">' +
        '<button type="button" class="resetOp">恢复默认工况</button>' +
      '</div><p class="opstatus" role="status">请确认下方工作点与器件参数，点击“▶ 执行本拓扑损耗计算”输出结果。</p>';

    const pkgSel = opBox.querySelector('.pkgPreset');
    if (pkgSel) pkgSel.onchange = () => { if (pkgSel.value !== '') opBox.querySelector('[data-key="lCsi"]').value = pkgSel.value; };

    const inputs = [...opBox.querySelectorAll('[data-key]')];
    const reg = opBox.querySelector('.regime'), tMode = opBox.querySelector('.tempMode'), status = opBox.querySelector('.opstatus');
    const presetNameInp = opBox.querySelector('.presetName'), savePresetBtn = opBox.querySelector('.savePreset');
    const topoPick = opBox.querySelector('.topoPresetPick'), applyPresetBtn = opBox.querySelector('.applyPreset');
    const delPresetBtn = opBox.querySelector('.delPreset'), presetMsg = opBox.querySelector('.presetMsg');

    function syncDisabledFields() {
      const k = +reg.value;
      for (const inp of inputs) {
        inp.disabled = (load && inp.dataset.key === 'extra' && k === 0) ||
          (load && inp.dataset.key === 'step' && k === 2) ||
          (t === 'llc' && inp.dataset.key === 'khz' && k === 1);
      }
    }
    reg.onchange = syncDisabledFields;
    syncDisabledFields();

    function renderDevEditors() {
      let html = '<div class="devbar"><strong>2. 开关管关键参数（支持多方案横向对比与阶段一自动预填）</strong>' +
        '<span class="planbtns"><button type="button" class="addplan">＋ 新建对比方案（复制当前）</button>' +
        '<button type="button" class="removeplan" ' + (plans.length === 1 ? 'disabled' : '') + '>移除选中方案</button>' +
        '<button type="button" class="exportJson">导出参数 JSON</button>' +
        '<button type="button" class="importJson">导入参数 JSON</button></span></div>' +
        '<p class="hint">可直接按目标器件规格书表值填入，或在页首点击一键带入阶段一器件电参；配置完成后点击下方“执行本拓扑损耗计算”。</p>';

      plans.forEach((pl, j) => {
        html += '<details class="plancard" ' + (j === 0 ? 'open' : '') + '>' +
          '<summary><label onclick="event.stopPropagation()"><input type="checkbox" class="useplan" data-j="' + j + '" ' + (enabled[j] ? 'checked' : '') + '> 方案 ' + planIds[j] + '</label>' +
          ' <button type="button" class="copyQ1" data-j="' + j + '" onclick="event.stopPropagation()">复制 Q1 参数到同沟道位号</button></summary>' +
          '<div class="slotgrid">';
        for (const [key, roleLabel] of SLOTS[t]) {
          const d = pl[key];
          html += '<div class="slotbox"><div class="slottitle">' + key + ' · ' + roleLabel + '</div><div class="devfields">';
          for (const [fk, flab, ftype] of DEV_FIELDS) {
            if (ftype === 'ch') {
              html += '<label>' + flab + '<select data-j="' + j + '" data-slot="' + key + '" data-f="' + fk + '">' +
                '<option value="N"' + (d[fk] === 'N' ? ' selected' : '') + '>N 沟道</option>' +
                '<option value="P"' + (d[fk] === 'P' ? ' selected' : '') + '>P 沟道</option></select></label>';
            } else if (ftype === 'text') {
              html += '<label class="wide">' + flab + '<input type="text" data-j="' + j + '" data-slot="' + key + '" data-f="' + fk + '" value="' + String(d[fk] ?? '').replaceAll('"', '&quot;') + '"></label>';
            } else {
              html += '<label>' + flab + '<input type="number" step="any" data-j="' + j + '" data-slot="' + key + '" data-f="' + fk + '" value="' + (d[fk] ?? '') + '"></label>';
            }
          }
          html += '</div></div>';
        }
        html += '</div></details>';
      });

      html += '<div class="execBar">' +
        '<span>确认本拓扑工作点与开关管参数无误后，点击执行计算并输出完整明细表：</span>' +
        '<span class="planbtns">' +
          '<button type="button" class="execBtn runCalc">▶ 执行本拓扑损耗计算</button>' +
          '<button type="button" class="handoffBtn toGecko">⏭ 携带本拓扑工况跳转第三阶段 Gecko 仿真</button>' +
        '</span></div>';

      devPanel.innerHTML = html;

      devPanel.querySelector('.addplan').onclick = () => {
        plans.push(structuredClone(plans.at(-1)));
        planIds.push(nextId++);
        enabled.push(true);
        renderDevEditors();
      };
      devPanel.querySelector('.removeplan').onclick = () => {
        const keepFirst = enabled.every(Boolean);
        for (let j = plans.length - 1; j >= 0; j--) {
          if (enabled[j] && !(keepFirst && j === 0)) { plans.splice(j, 1); planIds.splice(j, 1); enabled.splice(j, 1); }
        }
        enabled[0] = true;
        renderDevEditors();
      };
      devPanel.querySelector('.exportJson').onclick = () => {
        const blob = new Blob([JSON.stringify({ topology: t, plans }, null, 2)], { type: 'application/json' });
        const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = t + '_manual_plans.json'; a.click();
      };
      devPanel.querySelector('.importJson').onclick = () => {
        const inp = document.createElement('input'); inp.type = 'file'; inp.accept = '.json';
        inp.onchange = async () => {
          const f0 = inp.files?.[0]; if (!f0) return;
          try {
            const obj = JSON.parse(await f0.text());
            if (!Array.isArray(obj.plans) || !obj.plans.length) throw Error('JSON 缺少 plans 数组');
            plans.length = 0; planIds.length = 0; enabled.length = 0;
            obj.plans.forEach((pItem, idx) => { plans.push(pItem); planIds.push(idx + 1); enabled.push(true); });
            nextId = plans.length + 1;
            renderDevEditors();
          } catch (err) { alert('导入失败：' + err.message); }
        };
        inp.click();
      };
      devPanel.querySelectorAll('.useplan').forEach(cb => cb.onchange = () => {
        enabled[+cb.dataset.j] = cb.checked;
        if (!enabled.some(Boolean)) enabled[+cb.dataset.j] = cb.checked = true;
      });
      devPanel.querySelectorAll('.copyQ1').forEach(btn => btn.onclick = () => {
        const j = +btn.dataset.j, q1 = plans[j].Q1;
        for (const [key] of SLOTS[t]) {
          if (key !== 'Q1' && plans[j][key].ch === q1.ch) plans[j][key] = structuredClone(q1);
        }
        renderDevEditors();
      });
      devPanel.querySelectorAll('[data-f]').forEach(el => {
        const sync = () => {
          const j = +el.dataset.j, sl = el.dataset.slot, fk = el.dataset.f;
          plans[j][sl][fk] = el.type === 'number' ? (el.value === '' ? '' : el.valueAsNumber) : el.value;
        };
        el.addEventListener('input', sync);
        el.addEventListener('change', sync);
      });

      devPanel.querySelector('.runCalc').onclick = () => {
        executeCalc();
        if (lastCalc) article.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      };
      devPanel.querySelector('.toGecko').onclick = () => {
        try {
          const { p } = readParams();
          const q1 = plans[0]?.Q1 || {}, q2 = plans[0]?.Q2 || {};
          const handoff = {
            topology: t, runId: activeRunId,
            vin: p.vin, vout: p.vout, iload: p.amps, fs_kHz: p.khz ?? 200,
            L_uH: p.ind ?? 0, C_uF: p.cap ?? 100,
            rOn_mOhm: Number(q1.r25) || 10, dead_ns: p.dead ?? 15,
            extra1: t === 'buck' ? (Number(q2.r25) || 3) : t === 'fly' || t === 'forward' ? (p.ratio ?? 2) : t === 'llc' ? (p.extra ?? 24) : t === 'pfc' ? 60 : 10,
            extra2: t === 'buck' || t === 'fly' ? (p.esr ?? 0) : t === 'llc' ? (p.lm ?? 280) : t === 'forward' ? 153 : t === 'pfc' ? 1.10 : 44.8,
          };
          sessionStorage.setItem('mosfet_s2_to_s3', JSON.stringify(handoff));
          window.location.href = 'stage3_gecko.html?from=s2&topo=' + encodeURIComponent(t) + (activeRunId ? '&run=' + encodeURIComponent(activeRunId) : '');
        } catch (err) {
          status.textContent = err.message;
          status.className = 'opstatus exceed';
        }
      };
    }

    let activePart = null;
    function applyPartHighlight() {
      for (const r of liveBody.rows) {
        r.classList.toggle('related', !!activePart && (r.dataset.tags || '').split(' ').includes(activePart));
      }
    }
    for (const g of sec.querySelectorAll('.part')) {
      g.onclick = () => {
        const key = g.dataset.part;
        activePart = activePart === key ? null : key;
        for (const x of sec.querySelectorAll('.part')) x.setAttribute('aria-pressed', String(x.dataset.part === activePart));
        applyPartHighlight();
      };
    }

    function readParams() {
      syncDisabledFields();
      const k = +reg.value, tempMode = tMode.value === '1' ? 'TA' : 'TJ';
      const p = { esr: 0, ratio: 1, extra: 1, lm: 280, nLlc: 17.0, rgOn: drv.rgOn ?? 3, rgOff: drv.rgOff ?? 1.5, lCsi: drv.lCsi ?? 0, dead: drv.dead ?? 0, ton: null, toff: null, irms: null };
      for (const inp of inputs) {
        const key = inp.dataset.key, xVal = inp.valueAsNumber;
        if (['ton', 'toff', 'irms', 'dead'].includes(key) && inp.value === '') { p[key] = null; continue; }
        if (!inp.disabled && (!Number.isFinite(xVal) || (key === 'temp' ? false : ['ton', 'toff', 'dead', 'esr', 'step', 'rgOn', 'rgOff', 'lCsi'].includes(key) ? xVal < 0 : xVal <= 0))) {
          throw Error('请填写有效的 ' + inp.parentNode.firstChild.textContent + '。');
        }
        p[key] = xVal;
      }
      return { p, k, tempMode };
    }

    function executeCalc() {
      liveHead.innerHTML = '<tr class="resulthead"><th>计算参数（含公式与代入明细）</th>' +
        plans.map((pl, j) => '<th class="' + (enabled[j] ? '' : 'planblank') + '">方案 ' + planIds[j] + '<small>' + SLOTS[t].map(([sk]) => sk + ':' + (pl[sk].name || '未命名')).slice(0, 3).join(' / ') + '</small></th>').join('') + '</tr>';
      table.style.setProperty('--plan-min', (230 + plans.length * 290) + 'px');
      liveBody.replaceChildren();

      try {
        const { p, k, tempMode } = readParams();
        const effTJ = tempMode === 'TA' ? p.temp + 10 : p.temp;
        const models = plans.map(pl => Object.fromEntries(SLOTS[t].map(([key]) => {
          const d = { ...pl[key] };
          d.gateSpec = slotGateSpec(t, key, d, p);
          const ro = evalOnResistance(d, effTJ);
          d.r = ro.r; d.r25Val = ro.r25; d.kVal = ro.k; d.rNote = ro.note;
          return [key, d];
        })));
        const res = compute(t, p, k, models, effTJ, tempMode);
        lastCalc = { p: { ...p }, k, tempMode, effTJ, models, res };

        for (const r of res.rows) {
          const tr = liveBody.insertRow();
          tr.dataset.tags = r.tags || '';
          tr.dataset.rank = r.rank || '';
          if (r.loss) tr.classList.add('lossrow');
          if (r.first) tr.classList.add('lossfirst');
          if (r.total) tr.classList.add('losstotal');
          const th = document.createElement('th'); th.textContent = r.label; tr.append(th);

          const numericShown = [];
          models.forEach((_, j) => {
            const td = tr.insertCell();
            if (!enabled[j]) td.classList.add('planblank');
            const z = Array.isArray(r.val) ? r.val[j] : r.val;
            if (res.failed[j] && !r.spec) { td.textContent = '主筛未通过，已拦截'; td.classList.add('exceed'); return; }
            if (z == null && !r.loss) { td.textContent = r.notes?.[j] || '—'; return; }
            td.textContent = z == null ? '待补' : typeof z === 'number' ? show(z) + (r.unit ? ' ' + r.unit : '') : z;
            if (r.formula) { const fm = document.createElement('div'); fm.className = 'cell-formula'; fm.innerHTML = r.formula; td.append(fm); }
            if (r.notes) { const sm = document.createElement('small'); sm.textContent = r.notes[j]; td.append(sm); }
            if (r.rank && typeof z === 'number' && enabled[j]) { td.dataset.v = z; numericShown.push([td, z]); }
            if (r.warnFlags?.[j] || (r.screenSummary && (res.failed[j] || res.vthWarn[j]))) td.classList.add('exceed');
            if ((r.label.includes('BV 耐压余量') && typeof z === 'number' && z <= 0) ||
                ((r.label.includes('VGS 耐压余量') || r.label.includes('VTH 驱动余量') || r.label.includes('纹波限额余量') || r.label.includes('相对最低 VOUT 余量')) && typeof z === 'number' && z < 0)) {
              td.classList.add('exceed');
            }
          });
          if (numericShown.length >= 2 && r.rank) {
            const vs = numericShown.map(z => z[1]), lo = Math.min(...vs), hi = Math.max(...vs);
            if (lo !== hi) {
              for (const [td, val] of numericShown) {
                if (val !== lo && val !== hi) continue;
                const better = r.rank === 'low' ? val === lo : val === hi;
                td.classList.add(better ? 'good' : 'bad');
                const sp = document.createElement('span'); sp.className = 'badge'; sp.textContent = better ? '较优' : '较差'; td.append(sp);
              }
            }
          }
        }
        labels[0].textContent = show(p.vin) + (t === 'pfc' ? ' Vac' : ' V') + ' → ' + (load ? '最低 ' : '目标 ') + show(p.vout) + ' V · ' + show(p.amps) + ' A';
        labels[1].textContent = res.summary + ' · TJ=' + show(effTJ) + ' °C' + (tempMode === 'TA' ? '(估)' : '');
        status.textContent = [res.status, ...res.tips].filter(Boolean).join('　');
        status.className = 'opstatus' + (res.status.includes('超出限额') ? ' exceed' : '');
        article.hidden = false;
        applyPartHighlight();
      } catch (err) {
        lastCalc = null;
        liveBody.replaceChildren();
        article.hidden = true;
        status.textContent = err.message;
        status.className = 'opstatus exceed';
        labels[0].textContent = '当前工况未计算';
        labels[1].textContent = '请检查输入参数';
      }
    }

    opBox.querySelector('.resetOp').onclick = () => {
      inputs.forEach(z => z.value = z.defaultValue);
      reg.selectedIndex = 0; tMode.selectedIndex = 0;
      if (pkgSel) pkgSel.selectedIndex = 0;
      syncDisabledFields();
      status.textContent = '已恢复默认工况，请点击“▶ 执行本拓扑损耗计算”输出结果。';
      status.className = 'opstatus';
    };

    function capturePreset(customName) {
      if (!lastCalc) executeCalc();
      if (!lastCalc) throw Error('当前工况尚未完成有效计算，请先修正红色提示的输入项。');
      const op = { regime: +reg.value, tempMode: +tMode.value };
      for (const inp of inputs) op[inp.dataset.key] = inp.value === '' ? null : inp.valueAsNumber;
      const snap = buildLossSnapshot(t, lastCalc, plans, enabled);
      const autoName = TOPO_LABELS[t] + ' ' + show(lastCalc.p.vin) + (t === 'pfc' ? 'Vac' : 'V') + '→' + show(lastCalc.p.vout) + 'V ' + show(lastCalc.p.amps) + 'A TJ' + show(lastCalc.effTJ) + '°C';
      return {
        id: t + '-' + Date.now() + '-' + Math.random().toString(36).slice(2, 6),
        name: (customName || '').trim() || autoName,
        topology: t, topologyLabel: TOPO_LABELS[t],
        savedAt: new Date().toISOString(), operating: op,
        plans: structuredClone(plans), enabled: [...enabled], lossSnapshot: snap,
      };
    }
    function applyPreset(item) {
      if (!item || item.topology !== t) return false;
      if (item.operating) {
        if (item.operating.regime != null) reg.value = String(item.operating.regime);
        if (item.operating.tempMode != null) tMode.value = String(item.operating.tempMode);
        for (const inp of inputs) {
          const key = inp.dataset.key;
          if (Object.prototype.hasOwnProperty.call(item.operating, key)) {
            inp.value = item.operating[key] == null ? '' : String(item.operating[key]);
          }
        }
      }
      if (Array.isArray(item.plans) && item.plans.length) {
        plans.length = 0; planIds.length = 0; enabled.length = 0;
        item.plans.forEach((pl, idx) => {
          const clean = defaultPlanFor(t);
          for (const [sk] of SLOTS[t]) {
            if (pl && pl[sk] && typeof pl[sk] === 'object') clean[sk] = { ...clean[sk], ...structuredClone(pl[sk]) };
          }
          plans.push(clean); planIds.push(idx + 1);
          enabled.push(item.enabled?.[idx] !== false);
        });
        if (!enabled.some(Boolean)) enabled[0] = true;
        nextId = plans.length + 1;
        renderDevEditors();
      }
      syncDisabledFields();
      status.textContent = '已填入预设“' + item.name + '”，请点击“▶ 执行本拓扑损耗计算”输出结果。';
      status.className = 'opstatus';
      return true;
    }
    function fillStage1Specs(specs, allSameChannel, targetPlan = '0') {
      const effR25 = (specs.r25 != null && specs.r25 !== '') ? specs.r25 : (specs.r25Max != null && specs.r25Max !== '' ? specs.r25Max : '');
      const usedMaxR = (specs.r25 == null || specs.r25 === '') && effR25 !== '';
      const mapped = {
        name: ((specs.vendor ? specs.vendor + ' ' : '') + (specs.name || '')).trim(),
        ch: specs.ch || 'N',
        bv: specs.bv ?? '',
        vgsPos: specs.vgsPos ?? 20,
        vgsNeg: specs.vgsNeg ?? -20,
        vthMin: specs.vthMin ?? '',
        vthTyp: specs.vthTyp ?? (specs.vthMin != null && specs.vthMax != null ? Number(((specs.vthMin + specs.vthMax) / 2).toFixed(2)) : ''),
        vthMax: specs.vthMax ?? '',
        r25: effR25,
        rHot: specs.rHot ?? '',
        tHot: specs.tHot ?? 125,
        kManual: '',
        rgInt: specs.rgInt ?? '',
        ciss: specs.ciss ?? '',
        coss: specs.coss ?? '',
        crss: specs.crss ?? '',
        qg: specs.qg ?? '',
        qgd: specs.qgd ?? '',
        vpl: '',
        qoss: '',
        eoss: '',
        qrr: specs.qrr ?? '',
        vsd: specs.vsd ?? '',
        vTest: specs.vTest ?? '',
      };
      const missing = [
        ['bv', 'BV'], ['r25', 'RDS(on)'], ['coss', 'Coss'], ['qg', 'Qg'], ['qgd', 'Qgd'], ['rgInt', 'Rg'], ['vsd', 'VSD'],
      ].filter(([k]) => mapped[k] === '' || mapped[k] == null).map(([, lb]) => lb);

      const planIdxs = targetPlan === 'all'
        ? plans.map((_, j) => j).filter(j => enabled[j])
        : [Math.min(plans.length - 1, Math.max(0, Number(targetPlan) || 0))];

      for (const j of planIdxs) {
        const applySlot = (sk) => {
          const dst = plans[j][sk];
          for (const [k, v] of Object.entries(mapped)) dst[k] = v;
        };
        if (allSameChannel) {
          for (const [sk] of SLOTS[t]) if (plans[j][sk].ch === mapped.ch) applySlot(sk);
        } else {
          applySlot('Q1');
        }
      }
      renderDevEditors();
      const planLabel = targetPlan === 'all' ? '全部已启用方案' : ('方案 ' + planIds[planIdxs[0]]);
      const notes = [];
      if (usedMaxR) notes.push('RDS(on) 已采用表列最大值 ' + effR25 + ' mΩ');
      if (missing.length) notes.push('规格书表缺失项已清空防串味：' + missing.join('、'));
      status.textContent = '已将阶段一器件 ' + mapped.name + ' 电参填入本拓扑' + planLabel + '（' + (allSameChannel ? '同沟道全部位号' : 'Q1') + '）' +
        (notes.length ? '；' + notes.join('；') : '') + '。点击“▶ 执行本拓扑损耗计算”即可评估。';
      status.className = 'opstatus';
    }
    function setMsg(text, warn = false) { presetMsg.textContent = text; presetMsg.className = 'presetMsg' + (warn ? ' warn' : ''); }
    function syncTopoDropdown(list) {
      const cur = topoPick.value;
      topoPick.replaceChildren(new Option('— 选择本拓扑已存预设 (' + list.length + ') —', ''));
      for (const item of list) {
        const tot = presetTotalLabel(item);
        topoPick.add(new Option(item.name + (tot ? ' · ' + tot : ''), item.id));
      }
      if (list.some(x => x.id === cur)) topoPick.value = cur;
      const has = !!topoPick.value;
      applyPresetBtn.disabled = !has; delPresetBtn.disabled = !has;
    }
    topoPick.onchange = () => { const has = !!topoPick.value; applyPresetBtn.disabled = !has; delPresetBtn.disabled = !has; };
    savePresetBtn.onclick = () => {
      try {
        const item = capturePreset(presetNameInp.value);
        PRESET_MGR.upsert(item);
        topoPick.value = item.id; applyPresetBtn.disabled = false; delPresetBtn.disabled = false;
        presetNameInp.value = '';
        const tot = presetTotalLabel(item);
        setMsg('已保存预设“' + item.name + '”' + (tot ? '（' + tot + '）' : '') + '，可随时通过顶部“导出全部预设及损耗 JSON”完整保存。');
      } catch (err) { setMsg(err.message, true); }
    };
    applyPresetBtn.onclick = () => {
      const item = PRESET_MGR.getById(topoPick.value);
      if (!item) return;
      applyPreset(item);
      setMsg('已填入预设“' + item.name + '”，请点击“▶ 执行本拓扑损耗计算”输出结果。');
    };
    delPresetBtn.onclick = () => {
      const item = PRESET_MGR.getById(topoPick.value);
      if (!item) return;
      PRESET_MGR.remove(item.id);
      setMsg('已删除预设“' + item.name + '”。');
    };

    const api = { section: sec, capturePreset, applyPreset, executeCalc, fillStage1Specs, syncTopoDropdown, setMsg };
    sectionApis[t] = api;
    PRESET_MGR.register(t, api);
    renderDevEditors();
    labels[0].textContent = show(vin) + (t === 'pfc' ? ' Vac' : ' V') + ' → ' + show(vo) + ' V · ' + show(i) + ' A';
    labels[1].textContent = '待执行计算（点击下方执行按钮）';
  }

  const PRESET_MGR = (() => {
    const KEY = 'mosfet_studio_presets_v1';
    const MODE = 'manual-params';
    const registry = {};
    let presets = [];
    let ui = null;
    function loadStorage() {
      try {
        const raw = localStorage.getItem(KEY);
        if (!raw) return;
        const obj = JSON.parse(raw);
        if (Array.isArray(obj)) presets = obj;
        else if (Array.isArray(obj?.presets)) presets = obj.presets;
      } catch {}
    }
    function saveStorage() {
      try { localStorage.setItem(KEY, JSON.stringify({ schema: 'mosfet-loss-presets-v1', mode: MODE, presets })); } catch {}
    }
    function syncAll() {
      for (const [t, api] of Object.entries(registry)) {
        api.syncTopoDropdown(presets.filter(x => x.topology === t));
      }
      if (!ui) return;
      const cur = ui.globalPick.value;
      ui.globalPick.replaceChildren(new Option('— 选择任意拓扑已存预设 (' + presets.length + ') —', ''));
      for (const item of presets) {
        const tot = presetTotalLabel(item);
        ui.globalPick.add(new Option('[' + (TOPO_LABELS[item.topology] || item.topology) + '] ' + item.name + (tot ? ' · ' + tot : ''), item.id));
      }
      if (presets.some(x => x.id === cur)) ui.globalPick.value = cur;
      const hasSel = !!ui.globalPick.value;
      ui.applyGlobal.disabled = !hasSel;
      ui.delGlobal.disabled = !hasSel;
      ui.exportBtn.disabled = presets.length === 0;
      ui.clearBtn.disabled = presets.length === 0;
      const counts = {};
      for (const x of presets) counts[x.topology] = (counts[x.topology] || 0) + 1;
      const breakdown = Object.entries(counts).map(([k, n]) => (TOPO_LABELS[k] || k) + ' ' + n).join('、');
      ui.countSpan.textContent = presets.length
        ? '当前已存 ' + presets.length + ' 个预设方案（' + breakdown + '）'
        : '当前预设库为空：可点击“加载内置示例预设”或导入 JSON，也可在下方任一拓扑保存当前方案。';
    }
    function upsert(item) {
      const idx = presets.findIndex(x => x.id === item.id || (x.topology === item.topology && x.name === item.name));
      if (idx >= 0) presets[idx] = item; else presets.push(item);
      saveStorage(); syncAll();
    }
    function remove(id) { presets = presets.filter(x => x.id !== id); saveStorage(); syncAll(); }
    function getById(id) { return presets.find(x => x.id === id) || null; }
    function exportPayload() {
      return { schema: 'mosfet-loss-presets-v1', mode: MODE, exportedAt: new Date().toISOString(), presets: structuredClone(presets) };
    }
    function importPayload(obj, replace = false) {
      const arr = Array.isArray(obj) ? obj : Array.isArray(obj?.presets) ? obj.presets : null;
      if (!arr) throw Error('JSON 格式无效：缺少 presets 数组。');
      const valid = arr.filter(x => x && typeof x === 'object' && TOPO_LABELS[x.topology] && x.name);
      if (!valid.length) throw Error('JSON 中未找到可识别的拓扑预设方案。');
      if (replace) presets = [];
      for (const item of valid) {
        const copy = structuredClone(item);
        if (!copy.id) copy.id = copy.topology + '-' + Date.now() + '-' + Math.random().toString(36).slice(2, 6);
        const idx = presets.findIndex(x => x.id === copy.id || (x.topology === copy.topology && x.name === copy.name));
        if (idx >= 0) presets[idx] = copy; else presets.push(copy);
      }
      saveStorage(); syncAll();
      return valid.length;
    }
    function applyById(id, scroll = true) {
      const item = getById(id);
      if (!item || !registry[item.topology]) return false;
      const cb = document.querySelector('#application-picker input[value="' + item.topology + '"]');
      if (cb && !cb.checked) { cb.checked = true; cb.dispatchEvent(new Event('change', { bubbles: true })); }
      const ok = registry[item.topology].applyPreset(item);
      if (ok) {
        registry[item.topology].syncTopoDropdown(presets.filter(x => x.topology === item.topology));
        const tp = registry[item.topology].section.querySelector('.topoPresetPick');
        if (tp) { tp.value = item.id; tp.dispatchEvent(new Event('change')); }
        registry[item.topology].setMsg('已填入预设“' + item.name + '”，点击“▶ 执行本拓扑损耗计算”即可输出结果。');
        if (scroll) registry[item.topology].section.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
      return ok;
    }
    function mountGlobalBar(anchor) {
      loadStorage();
      const bar = document.createElement('fieldset'); bar.className = 'presetBar'; bar.id = 'preset-library-bar';
      bar.innerHTML = '<legend>全拓扑预设评估方案库（单文件 JSON 存取 · 含完整计算损耗数据）</legend>' +
        '<div class="presetRow"><select class="globalPresetPick"><option value="">— 选择任意拓扑已存预设 (0) —</option></select>' +
        '<button type="button" class="applyGlobal" disabled>填入选定预设并跳转</button>' +
        '<button type="button" class="delGlobal" disabled>删除该预设</button>' +
        '<button type="button" class="loadPresetsJson">加载预设方案 JSON</button>' +
        '<button type="button" class="loadSamplePresets">✨ 加载内置 4 拓扑示例预设</button>' +
        '<button type="button" class="exportPresetsJson" disabled>导出全部预设及损耗 JSON</button>' +
        '<button type="button" class="clearPresets" disabled>清空预设库</button></div>' +
        '<p class="presetMsg globalMsg" aria-live="polite"></p>';
      anchor.after(bar);
      ui = {
        bar,
        globalPick: bar.querySelector('.globalPresetPick'),
        applyGlobal: bar.querySelector('.applyGlobal'),
        delGlobal: bar.querySelector('.delGlobal'),
        loadBtn: bar.querySelector('.loadPresetsJson'),
        sampleBtn: bar.querySelector('.loadSamplePresets'),
        exportBtn: bar.querySelector('.exportPresetsJson'),
        clearBtn: bar.querySelector('.clearPresets'),
        countSpan: bar.querySelector('.globalMsg'),
      };
      ui.globalPick.onchange = () => { const has = !!ui.globalPick.value; ui.applyGlobal.disabled = !has; ui.delGlobal.disabled = !has; };
      ui.applyGlobal.onclick = () => {
        const item = getById(ui.globalPick.value);
        if (item && applyById(item.id, true)) ui.countSpan.textContent = '已填入预设“' + item.name + '”（' + (TOPO_LABELS[item.topology] || item.topology) + '），请点击该拓扑的“执行”按钮输出结果。';
      };
      ui.delGlobal.onclick = () => {
        const item = getById(ui.globalPick.value);
        if (!item) return;
        remove(item.id);
        ui.countSpan.textContent = '已删除预设“' + item.name + '”。';
      };
      ui.exportBtn.onclick = () => {
        const payload = exportPayload();
        const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
        const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'MOSFET_全拓扑预设评估方案.json'; a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 1000);
        ui.countSpan.textContent = '已导出 ' + payload.presets.length + ' 个预设方案及完整计算损耗数据。';
      };
      ui.loadBtn.onclick = () => {
        const inp = document.createElement('input'); inp.type = 'file'; inp.accept = '.json';
        inp.onchange = async () => {
          const f0 = inp.files?.[0]; if (!f0) return;
          try {
            const n = importPayload(JSON.parse(await f0.text()), false);
            ui.countSpan.textContent = '已从 ' + f0.name + ' 加载 ' + n + ' 个预设方案，请在下拉框中选择需要评估的方案。';
            ui.countSpan.className = 'presetMsg globalMsg';
          } catch (err) {
            ui.countSpan.textContent = '加载失败：' + err.message;
            ui.countSpan.className = 'presetMsg globalMsg warn';
          }
        };
        inp.click();
      };
      ui.sampleBtn.onclick = async () => {
        try {
          let data = window.SAMPLE_PRESETS || null;
          if (location.protocol !== 'file:') {
            const r = await fetch('/api/sample-presets');
            if (r.ok) data = await r.json();
          }
          if (!data) throw Error('未找到内置预设数据');
          const n = importPayload(data, false);
          ui.countSpan.textContent = '已加载内置 ' + n + ' 个跨拓扑示例预设，请在下拉框中手动选定并填入。';
          ui.countSpan.className = 'presetMsg globalMsg';
        } catch (err) {
          ui.countSpan.textContent = '加载内置预设失败：' + err.message;
          ui.countSpan.className = 'presetMsg globalMsg warn';
        }
      };
      ui.clearBtn.onclick = () => {
        if (!confirm('确定清空当前浏览器中的全部预设评估方案？（未导出的预设将丢失）')) return;
        presets = []; saveStorage(); syncAll();
      };
      syncAll();
    }
    function register(t, api) { registry[t] = api; syncAll(); }
    return { register, mountGlobalBar, upsert, remove, getById, applyById, exportPayload, importPayload };
  })();
  window.__PRESET_MGR__ = PRESET_MGR;

  let stage1Runs = [];
  let activeStage1Spec = null;

  function formatSpecsSummary(sp) {
    if (!sp) return '未选中已识别器件。';
    const rTxt = sp.r25 != null ? (sp.r25 + ' mΩ') : (sp.r25Max != null ? (sp.r25Max + ' mΩ (Max)') : '—');
    const vthTxt = sp.vthTyp != null ? (sp.vthTyp + ' V') : ((sp.vthMin != null || sp.vthMax != null) ? ((sp.vthMin ?? '—') + '~' + (sp.vthMax ?? '—') + ' V') : '—');
    const miss = [['bv', 'BV'], ['r25', 'RDS(on)'], ['coss', 'Coss'], ['qg', 'Qg'], ['qgd', 'Qgd'], ['qrr', 'Qrr']].filter(([k]) => sp[k] == null && !(k === 'r25' && sp.r25Max != null)).map(([, lb]) => lb);
    return '自动提取电参：BV=' + (sp.bv ?? '—') + ' V · VGS=' + (sp.vgsNeg ?? '—') + '~+' + (sp.vgsPos ?? '—') +
      ' V · Vth=' + vthTxt + ' · RDS(on)@25°C=' + rTxt +
      ' · Ciss/Coss/Crss=' + (sp.ciss ?? '—') + '/' + (sp.coss ?? '—') + '/' + (sp.crss ?? '—') +
      ' pF · Qg/Qgd=' + (sp.qg ?? '—') + '/' + (sp.qgd ?? '—') + ' nC · Qrr=' + (sp.qrr ?? '—') + ' nC' +
      (miss.length ? (' ｜ ⚠ 规格书表缺失：' + miss.join('、') + '（填入时将留空，不混用旧模板值）') : '');
  }

  async function selectStage1Run(rid, autoFillNow = false) {
    const sumEl = document.getElementById('s1-summary');
    const btnQ1 = document.getElementById('btn-fill-q1');
    const btnAll = document.getElementById('btn-fill-all');
    activeRunId = rid || '';
    syncNavLinks(activeRunId);
    if (!activeRunId) {
      activeStage1Spec = null;
      btnQ1.disabled = true;
      btnAll.disabled = true;
      sumEl.textContent = stage1Runs.length
        ? '请在上方下拉框选择任意第一阶段已识别器件，一键填入下方展开拓扑。'
        : '本地尚无第一阶段解析记录：请先在首页上传或输入规格书 PDF 链接完成识别。';
      return;
    }
    const found = stage1Runs.find(x => x.run_id === activeRunId);
    let sp = found?.specs || null;
    if (!sp) {
      try {
        const r = await fetch(API_BASE + '/runs/' + encodeURIComponent(activeRunId) + '/specs.json');
        if (r.ok) sp = await r.json();
      } catch {}
    }
    if (!sp) {
      activeStage1Spec = null;
      btnQ1.disabled = true;
      btnAll.disabled = true;
      sumEl.textContent = '未能读取记录 ' + activeRunId + ' 的 specs.json。';
      return;
    }
    activeStage1Spec = sp;
    btnQ1.disabled = false;
    btnAll.disabled = false;
    sumEl.textContent = formatSpecsSummary(sp);
    if (autoFillNow) {
      // Fill ALL topology sections (including currently hidden ones) so enabling another topology later never leaves stale defaults
      const tgt = document.getElementById('s1-plan-pick')?.value || '0';
      for (const t of Object.keys(sectionApis)) sectionApis[t]?.fillStage1Specs(sp, false, tgt);
    }
  }

  async function loadStage1RunsLibrary(autoFillRequested = false) {
    const pick = document.getElementById('s1-run-pick');
    const sumEl = document.getElementById('s1-summary');
    let fetchErr = '';
    try {
      const r = await fetch(API_BASE + '/api/runs');
      if (!r.ok) {
        stage1Runs = [];
        fetchErr = 'HTTP ' + r.status;
      } else {
        const data = await r.json();
        stage1Runs = Array.isArray(data?.runs) ? data.runs : [];
        stage1Runs.sort((a, b) => String(b.created_at || '').localeCompare(String(a.created_at || '')));
      }
    } catch {
      stage1Runs = [];
      fetchErr = '无法连接本地服务';
    }
    pick.replaceChildren(new Option('— 选择第一阶段已识别器件 (' + stage1Runs.length + ' 条记录) —', ''));
    for (const item of stage1Runs) {
      const sp = item.specs || {};
      const rVal = sp.r25 != null ? (sp.r25 + 'mΩ') : (sp.r25Max != null ? (sp.r25Max + 'mΩ max') : 'R未知');
      const bvVal = sp.bv != null ? (sp.bv + 'V') : 'BV未知';
      const label = (item.vendor ? '[' + item.vendor + '] ' : '') + (item.part || sp.name || item.run_id) +
        ' · ' + bvVal + ' / ' + rVal + ' (' + (item.plots_ok ?? 0) + '图 · ' + (item.created_at || '').slice(5, 16) + ')';
      pick.add(new Option(label, item.run_id));
    }
    if (activeRunId && stage1Runs.some(x => x.run_id === activeRunId)) {
      pick.value = activeRunId;
      await selectStage1Run(activeRunId, autoFillRequested);
    } else if (activeRunId) {
      await selectStage1Run(activeRunId, autoFillRequested);
    } else if (stage1Runs.length) {
      pick.value = stage1Runs[0].run_id;
      await selectStage1Run(stage1Runs[0].run_id, false);
    } else {
      sumEl.textContent = fetchErr
        ? ('拉取历史记录失败（' + fetchErr + '），可点击“刷新记录”重试或直接在下方手填参数。')
        : '未检测到第一阶段历史解析记录（可先在首页上传/输入 PDF 链接完成解析，或直接在下方手填参数）。';
    }
  }

  function bindStage1Controls() {
    const pick = document.getElementById('s1-run-pick');
    const planPick = document.getElementById('s1-plan-pick');
    const getVisibleTopos = () => [...document.querySelectorAll('#application-picker input[type=checkbox]:checked')].map(c => c.value);
    pick.onchange = () => selectStage1Run(pick.value, false);
    document.getElementById('btn-s1-refresh').onclick = () => loadStage1RunsLibrary(false);
    document.getElementById('btn-fill-q1').onclick = () => {
      if (!activeStage1Spec) return;
      for (const t of getVisibleTopos()) sectionApis[t]?.fillStage1Specs(activeStage1Spec, false, planPick.value);
    };
    document.getElementById('btn-fill-all').onclick = () => {
      if (!activeStage1Spec) return;
      for (const t of getVisibleTopos()) sectionApis[t]?.fillStage1Specs(activeStage1Spec, true, planPick.value);
    };
  }

  function initAll() {
    const sections = [...document.querySelectorAll('main section')];
    const bar = document.getElementById('application-picker');
    const picks = [...bar.querySelectorAll('input[type=checkbox]')];
    const apply = () => {
      let count = 0;
      picks.forEach((p, i) => { sections[i].hidden = !p.checked; if (p.checked) count++; });
      bar.querySelector('span').textContent = '已选 ' + count + ' / ' + sections.length;
    };
    bar.onchange = apply;
    bar.querySelector('.all').onclick = () => { picks.forEach(x => x.checked = true); apply(); };
    bar.querySelector('.none').onclick = () => { picks.forEach(x => x.checked = false); apply(); };
    const reqTopo = urlParams.get('topo');
    if (reqTopo && CONFIGS[reqTopo]) {
      picks.forEach(x => { x.checked = (x.value === reqTopo); });
    }
    apply();
    sections.forEach(setupManualSection);
    PRESET_MGR.mountGlobalBar(bar);
    bindStage1Controls();
    loadStage1RunsLibrary(shouldAutoFill);
  }
  window.addEventListener('DOMContentLoaded', initAll);
})();
