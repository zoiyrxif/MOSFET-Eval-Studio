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
/* 第三部分实时仿真台 + 原 7 拓扑基准波形切换脚本 */
(() => {
  const DEFAULTS = {
    buck:    { vin: 12, vout: 1.8, iload: 30, fs_kHz: 600, L_uH: 0.3, C_uF: 700, rOn_mOhm: 5.0, dead_ns: 15, extra1: 2.1, extra2: 0.5, lVin: '输入电压 VIN (V)', lL: '输出电感 L (µH)', lE1: '下管 Q2 RDS(on) (mΩ)', lE2: '输出电容 ESR (mΩ)' },
    bq:      { vin: 10, vout: 8.4, iload: 1, fs_kHz: 800, L_uH: 2.2, C_uF: 70, rOn_mOhm: 4.6, dead_ns: 10, extra1: 0, extra2: 20.3, lVin: '输入电压 VIN (V)', lL: '桥臂电感 L (µH)', lE1: '模式提示 (0=自动)', lE2: '电感 DCR (mΩ)' },
    fly:     { vin: 24, vout: 5, iload: 4, fs_kHz: 250, L_uH: 21, C_uF: 560, rOn_mOhm: 10.5, dead_ns: 0, extra1: 2.0, extra2: 13.5, lVin: '输入电压 VIN (V)', lL: '原边励磁 Lp (µH)', lE1: '变压器匝比 Np/Ns', lE2: '输出电容 ESR (mΩ)' },
    forward: { vin: 48, vout: 11.97, iload: 9.99, fs_kHz: 200, L_uH: 8.3, C_uF: 564, rOn_mOhm: 7.4, dead_ns: 0, extra1: 1.0, extra2: 153, lVin: '输入电压 VIN (V)', lL: '输出电感 Lo (µH)', lE1: '匝比 Ns/Np', lE2: '原边励磁 Lm (µH)' },
    pfc:     { vin: 85, vout: 390, iload: 0.7692, fs_kHz: 200, L_uH: 140, C_uF: 200, rOn_mOhm: 470, dead_ns: 0, extra1: 60, extra2: 1.10, lVin: '交流输入 VIN (Vac RMS)', lL: '每相电感 L (µH)', lE1: '工频 f_line (Hz)', lE2: '120 Hz 并联 ESR (Ω)' },
    llc:     { vin: 390, vout: 12, iload: 25, fs_kHz: 110, L_uH: 59.5, C_uF: 1330, rOn_mOhm: 89, dead_ns: 310.4, extra1: 24, extra2: 280, lVin: '直流母线 VBUS (V)', lL: '谐振电感 Lr (µH)', lE1: '谐振电容 Cr (nF)', lE2: '励磁电感 Lm (µH)' },
    load:    { vin: 36, vout: 36, iload: 4, fs_kHz: 0, L_uH: 0, C_uF: 200, rOn_mOhm: 38, dead_ns: 0, extra1: 10, extra2: 44.8, lVin: '输入电压 VIN (V)', lL: '无电感 (0)', lE1: '采样电阻 R10 (mΩ)', lE2: '恒功率上限 PLIM (W)' },
  };
  const TOPO_NAMES = { buck: '同步 Buck', bq: 'NVDC Buck-Boost', fly: '反激 Flyback', forward: '有源钳位正激', pfc: '交错 PFC', llc: '半桥 LLC', load: 'Load Switch' };

  // 原第三部分卡片下拉切图
  document.querySelectorAll('#gecko-part3 .g3-wavebox').forEach(box => {
    const sel = box.querySelector('.g3-pick'), img = box.querySelector('.g3-img');
    const pre = box.dataset.svgPrefix || 'web/demo_gecko/svg/';
    if (sel && img) sel.onchange = () => { img.src = pre + sel.value + '.svg'; };
  });

  const API_BASE = location.protocol === 'file:' ? 'http://127.0.0.1:8765' : '';
  const assetUrl = (rel) => location.protocol === 'file:' ? (API_BASE + '/' + rel.replace(/^\//, '')) : rel;

  const urlParams = new URLSearchParams(location.search);
  let activeRunId = urlParams.get('run') || '';
  let activeS1Spec = null;
  let s3Runs = [];

  function syncS3Nav(rid) {
    const n1 = document.getElementById('nav-s1');
    const n2 = document.getElementById('nav-s2');
    if (rid) {
      n1.href = assetUrl('runs/' + encodeURIComponent(rid) + '/stage1_result.html');
      n1.hidden = false;
      n2.href = 'stage2_loss.html?run=' + encodeURIComponent(rid) + '&autofill=1';
    } else {
      n1.hidden = true;
      n2.href = 'stage2_loss.html';
    }
  }
  syncS3Nav(activeRunId);

  const gTopo = document.getElementById('g-topo');
  const setFields = (topo, vals = {}) => {
    const d = { ...DEFAULTS[topo], ...vals };
    // Preserve explicitly applied Stage 1 device RDS(on) across topology changes (only when armed via apply/autofill)
    if (!Object.prototype.hasOwnProperty.call(vals, 'rOn_mOhm') && activeS1Spec) {
      const rEff = activeS1Spec.r25 ?? activeS1Spec.r25Max;
      d.rOn_mOhm = (rEff != null && Number.isFinite(Number(rEff)) && Number(rEff) >= 0) ? Number(rEff) : '';
    }
    gTopo.value = topo;
    document.getElementById('lbl-vin').textContent = d.lVin;
    document.getElementById('lbl-L').textContent = d.lL;
    document.getElementById('lbl-e1').textContent = d.lE1;
    document.getElementById('lbl-e2').textContent = d.lE2;
    document.getElementById('g-vin').value = d.vin ?? '';
    document.getElementById('g-vout').value = d.vout ?? '';
    document.getElementById('g-iload').value = d.iload ?? '';
    document.getElementById('g-fs').value = d.fs_kHz ?? '';
    document.getElementById('g-L').value = d.L_uH ?? '';
    document.getElementById('g-C').value = d.C_uF ?? '';
    document.getElementById('g-ron').value = d.rOn_mOhm ?? '';
    document.getElementById('g-dead').value = d.dead_ns ?? '';
    document.getElementById('g-e1').value = d.extra1 ?? '';
    document.getElementById('g-e2').value = d.extra2 ?? '';
  };
  gTopo.onchange = () => setFields(gTopo.value);

  // 预设方案导入与手动选择
  let s3Presets = [];
  const s3Pick = document.getElementById('s3-preset-pick');
  const s3Msg = document.getElementById('s3-preset-msg');
  function syncS3Pick() {
    s3Pick.replaceChildren(new Option('— 选择预设方案填充至 Gecko 仿真 (' + s3Presets.length + ') —', ''));
    for (const p of s3Presets) s3Pick.add(new Option('[' + (TOPO_NAMES[p.topology] || p.topology) + '] ' + p.name, p.id));
    document.getElementById('btn-s3-apply').disabled = !s3Pick.value;
  }
  s3Pick.onchange = () => { document.getElementById('btn-s3-apply').disabled = !s3Pick.value; };
  function ingestPresets(obj, srcName) {
    const arr = Array.isArray(obj) ? obj : Array.isArray(obj?.presets) ? obj.presets : [];
    s3Presets = arr.filter(x => x && DEFAULTS[x.topology]);
    syncS3Pick();
    if (s3Presets.length) { s3Pick.value = s3Presets[0].id; document.getElementById('btn-s3-apply').disabled = false; }
    s3Msg.textContent = '已从 ' + srcName + ' 载入 ' + s3Presets.length + ' 个跨拓扑预设方案，请在下拉框手动选择并点击“填充所选预设工况”。';
    s3Msg.className = 'presetMsg';
  }
  document.getElementById('btn-s3-load-json').onclick = () => {
    const inp = document.createElement('input'); inp.type = 'file'; inp.accept = '.json';
    inp.onchange = async () => {
      const f = inp.files?.[0]; if (!f) return;
      try { ingestPresets(JSON.parse(await f.text()), f.name); }
      catch (err) { s3Msg.textContent = '加载失败：' + err.message; s3Msg.className = 'presetMsg warn'; }
    };
    inp.click();
  };
  document.getElementById('btn-s3-load-sample').onclick = async () => {
    try {
      let data = window.SAMPLE_PRESETS || null;
      if (location.protocol !== 'file:') {
        const r = await fetch('/api/sample-presets');
        if (r.ok) data = await r.json();
      }
      if (!data) throw Error('未找到内置预设数据');
      ingestPresets(data, '内置示例预设');
    } catch (err) { s3Msg.textContent = '加载失败：' + err.message; s3Msg.className = 'presetMsg warn'; }
  };
  document.getElementById('btn-s3-apply').onclick = () => {
    const item = s3Presets.find(x => x.id === s3Pick.value);
    if (!item) return;
    const op = item.operating || {};
    const q1 = item.plans?.[0]?.Q1 || {}, q2 = item.plans?.[0]?.Q2 || {};
    const t = item.topology;
    setFields(t, {
      vin: op.vin ?? DEFAULTS[t].vin,
      vout: op.vout ?? DEFAULTS[t].vout,
      iload: op.amps ?? DEFAULTS[t].iload,
      fs_kHz: op.khz ?? DEFAULTS[t].fs_kHz,
      L_uH: op.ind ?? DEFAULTS[t].L_uH,
      C_uF: op.cap ?? DEFAULTS[t].C_uF,
      rOn_mOhm: Number(q1.r25) || DEFAULTS[t].rOn_mOhm,
      dead_ns: op.dead ?? DEFAULTS[t].dead_ns,
      extra1: t === 'buck' ? (Number(q2.r25) || DEFAULTS.buck.extra1) : t === 'fly' || t === 'forward' ? (op.ratio ?? DEFAULTS[t].extra1) : t === 'llc' ? (op.extra ?? 24) : DEFAULTS[t].extra1,
      extra2: t === 'buck' || t === 'fly' ? (op.esr ?? DEFAULTS[t].extra2) : t === 'llc' ? (op.lm ?? 280) : DEFAULTS[t].extra2,
    });
    s3Msg.textContent = '已将预设“' + item.name + '”填入仿真参数，请点击“▶ 执行第三阶段 GeckoCIRCUITS 仿真”。';
  };

  try {
    const saved = JSON.parse(localStorage.getItem('mosfet_studio_presets_v1') || 'null');
    if (Array.isArray(saved?.presets) && saved.presets.length) ingestPresets(saved, '本地预设库');
  } catch {}

  const s3RunPick = document.getElementById('s3-run-pick');
  const s3S1Msg = document.getElementById('s3-s1-msg');
  const btnS3ApplyS1 = document.getElementById('btn-s3-apply-s1');

  function applyS1ToGecko(sp, updateFields = true) {
    if (!sp) return;
    const rEff = sp.r25 ?? sp.r25Max;
    const hasR = rEff != null && Number.isFinite(Number(rEff)) && Number(rEff) >= 0;
    const rTag = sp.r25 != null ? (sp.r25 + ' mΩ (typ)') : (sp.r25Max != null ? (sp.r25Max + ' mΩ (max)') : '缺失');
    if (updateFields) {
      activeS1Spec = sp;
      document.getElementById('g-ron').value = hasR ? Number(rEff) : '';
    }
    s3S1Msg.textContent = (updateFields ? '已带入器件：' : '已预览器件（点击右侧按钮带入）：') +
      (sp.vendor ? sp.vendor + ' ' : '') + (sp.name || '') +
      ' · BV=' + (sp.bv ?? '—') + ' V · RDS(on)=' + rTag +
      (updateFields ? (hasR ? '（切换拓扑时将自动保留）' : '（规格书未检出 RDS(on)，已清空防串味，请手动填写）') : '');
    s3S1Msg.className = 'presetMsg' + (!hasR ? ' warn' : '');
  }

  async function selectS3Run(rid, applyNow = false) {
    activeRunId = rid || '';
    syncS3Nav(activeRunId);
    btnS3ApplyS1.disabled = !activeRunId;
    if (!activeRunId) {
      if (applyNow) activeS1Spec = null;
      s3S1Msg.textContent = s3Runs.length ? '请选择已识别器件并点击“带入 RDS(on)”。' : '暂无第一阶段已识别记录。';
      s3S1Msg.className = 'presetMsg';
      return;
    }
    let sp = s3Runs.find(x => x.run_id === activeRunId)?.specs || null;
    if (!sp) {
      try {
        const r = await fetch(API_BASE + '/runs/' + encodeURIComponent(activeRunId) + '/specs.json');
        if (r.ok) sp = await r.json();
      } catch {}
    }
    if (!sp) {
      btnS3ApplyS1.disabled = true;
      s3S1Msg.textContent = '未能读取记录 ' + activeRunId + ' 的 specs.json。';
      s3S1Msg.className = 'presetMsg warn';
      return;
    }
    applyS1ToGecko(sp, applyNow);
  }

  async function loadS3RunsLibrary(autoApply = false) {
    let fetchErr = '';
    try {
      const r = await fetch(API_BASE + '/api/runs');
      if (!r.ok) {
        s3Runs = [];
        fetchErr = 'HTTP ' + r.status;
      } else {
        const d = await r.json();
        s3Runs = Array.isArray(d?.runs) ? d.runs : [];
        s3Runs.sort((a, b) => String(b.created_at || '').localeCompare(String(a.created_at || '')));
      }
    } catch { s3Runs = []; fetchErr = '无法连接本地服务'; }
    s3RunPick.replaceChildren(new Option('— 选择第一阶段已识别器件 (' + s3Runs.length + ' 条记录) —', ''));
    for (const item of s3Runs) {
      const sp = item.specs || {};
      const rVal = sp.r25 != null ? (sp.r25 + 'mΩ') : (sp.r25Max != null ? (sp.r25Max + 'mΩ max') : 'R未知');
      s3RunPick.add(new Option((item.vendor ? '[' + item.vendor + '] ' : '') + (item.part || sp.name || item.run_id) + ' · ' + (sp.bv ?? '—') + 'V / ' + rVal, item.run_id));
    }
    if (activeRunId && s3Runs.some(x => x.run_id === activeRunId)) {
      s3RunPick.value = activeRunId;
      await selectS3Run(activeRunId, autoApply);
    } else if (activeRunId) {
      await selectS3Run(activeRunId, autoApply);
    } else if (s3Runs.length) {
      s3RunPick.value = s3Runs[0].run_id;
      await selectS3Run(s3Runs[0].run_id, false);
    } else {
      s3S1Msg.textContent = fetchErr
        ? ('拉取第一阶段记录失败（' + fetchErr + '），可点击“刷新记录”重试。')
        : '未检测到第一阶段历史解析记录（可先在首页上传/输入 PDF 链接完成解析）。';
    }
  }
  s3RunPick.onchange = () => selectS3Run(s3RunPick.value, false);
  btnS3ApplyS1.onclick = () => selectS3Run(s3RunPick.value, true);
  document.getElementById('btn-s3-refresh-s1').onclick = () => loadS3RunsLibrary(false);

  const initTopo = urlParams.get('topo') && DEFAULTS[urlParams.get('topo')] ? urlParams.get('topo') : 'buck';
  setFields(initTopo);
  if (urlParams.get('from') === 's2') {
    try {
      const ho = JSON.parse(sessionStorage.getItem('mosfet_s2_to_s3') || 'null');
      if (ho && DEFAULTS[ho.topology]) {
        setFields(ho.topology, ho);
        s3Msg.textContent = '已自动承接第二阶段当前工况（' + TOPO_NAMES[ho.topology] + '），点击“▶ 执行第三阶段 GeckoCIRCUITS 仿真”即可运行。';
      }
    } catch {}
    loadS3RunsLibrary(false);
  } else {
    loadS3RunsLibrary(urlParams.get('autofill') === '1');
  }

  document.getElementById('btn-run-gecko').onclick = async () => {
    const btn = document.getElementById('btn-run-gecko');
    const st = document.getElementById('s3-status');
    const outSec = document.getElementById('s3-output');
    btn.disabled = true;
    st.className = 'opstatus show';
    st.textContent = '正在调用 GeckoCIRCUITS 1.0 MNA 引擎求解 ' + TOPO_NAMES[gTopo.value] + ' 时域波形，请稍候...';

    try {
      const payload = {
        topology: gTopo.value,
        vin: +document.getElementById('g-vin').value,
        vout: +document.getElementById('g-vout').value,
        iload: +document.getElementById('g-iload').value,
        fs_kHz: +document.getElementById('g-fs').value,
        L_uH: +document.getElementById('g-L').value,
        C_uF: +document.getElementById('g-C').value,
        rOn_mOhm: +document.getElementById('g-ron').value,
        dead_ns: +document.getElementById('g-dead').value,
        extra1: +document.getElementById('g-e1').value,
        extra2: +document.getElementById('g-e2').value,
      };
      const resp = await fetch(API_BASE + '/api/stage3/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      const res = await resp.json();
      if (!resp.ok || !res.ok) throw new Error(res.error || '仿真失败');

      const m = res.metrics || {};
      const rows = [];
      const add = (k, v) => { if (v !== undefined && v !== null) rows.push([k, v]); };
      add('求解引擎', m.engine);
      add('拓扑 / 模式', (TOPO_NAMES[m.topology] || m.topology) + (m.mode ? ' · ' + m.mode : ''));
      if (m.fs_kHz) add('开关频率 fs', Number(m.fs_kHz).toFixed(2) + ' kHz' + (m.fr_kHz ? '（串联谐振 fr = ' + Number(m.fr_kHz).toFixed(2) + ' kHz）' : ''));
      if (m.duty_pct != null) add('稳态占空比 D', Number(m.duty_pct).toFixed(2) + ' %');
      if (m.duty_at_peak_pct != null) add('线峰占空比 D_peak', Number(m.duty_at_peak_pct).toFixed(2) + ' %');
      if (m.iL_peak_A != null) add('电感峰值 / 谷值电流', Number(m.iL_peak_A).toFixed(3) + ' A / ' + Number(m.iL_valley_A ?? m.iL_valley_at_peak_A ?? 0).toFixed(3) + ' A');
      if (m.vout_ripple_mVpp != null) add('输出电压峰峰值纹波', Number(m.vout_ripple_mVpp).toFixed(2) + ' mVpp');
      if (m.v_reflected_V != null) add('关断反射平台电压', Number(m.v_reflected_V).toFixed(2) + ' V');
      if (m.v_clamp_V != null) add('原边有源钳位电压', Number(m.v_clamp_V).toFixed(2) + ' V');
      if (m.vbus_2f_ripple_Vpp != null) add('母线总峰峰值纹波（120 Hz + 400 kHz ESR）', Number(m.vbus_2f_ripple_Vpp).toFixed(2) + ' Vpp（120 Hz 中心 ' + Number(m.vbus_120Hz_ripple_Vpp).toFixed(2) + ' Vpp）');
      if (m.ripple_cancel_pct != null) add('180° 交错纹波抵消率', Number(m.ripple_cancel_pct).toFixed(1) + ' %（单相 ' + Number(m.single_phase_ripple_App).toFixed(2) + ' App → 合成 ' + Number(m.interleaved_sum_ripple_App).toFixed(2) + ' App）');
      if (m.iout_achieved_A != null) add('LLC 收敛输出电流 / ZVS 判定', Number(m.iout_achieved_A).toFixed(3) + ' A · ir(t_on) = ' + Number(m.ir_at_Q1_turnon_A).toFixed(3) + ' A（' + (m.zvs_inductive ? '感性 ZVS 成立' : '失 ZVS 风险') + '）');
      if (m.startup_ms != null) add('热插拔启动时间 / 单脉冲能量', Number(m.startup_ms).toFixed(2) + ' ms / ' + Number(m.startup_energy_mJ).toFixed(1) + ' mJ（峰值 ' + Number(m.peak_I_A).toFixed(2) + ' A / ' + Number(m.peak_P_W).toFixed(1) + ' W）');
      if (m.rms_A) add('开关管 RMS（Q1 起编）', Object.entries(m.rms_A).sort().map(([k, v]) => k + ': ' + Number(v).toFixed(3) + ' A').join(' ｜ '));
      if (m.p_mos_cond_W != null) add('MOSFET 时域通态总损耗', Number(m.p_mos_cond_W).toFixed(4) + ' W');
      if (m.period_residual_mA != null) add('周期首尾电流残差', Number(m.period_residual_mA).toFixed(4) + ' mA');

      document.getElementById('s3-metrics').innerHTML = rows.map(([k, v]) => '<tr><th>' + k + '</th><td>' + v + '</td></tr>').join('');
      document.getElementById('s3-downloads').innerHTML =
        '<a href="' + assetUrl(res.csv_url) + '" download>⬇ 下载开关波形 CSV</a>' +
        (res.line_csv_url ? ' · <a href="' + assetUrl(res.line_csv_url) + '" download>⬇ 下载 120 Hz 工频 CSV</a>' : '');
      document.getElementById('s3-waves').innerHTML =
        '<figure><img src="' + assetUrl(res.svg_url) + '?t=' + Date.now() + '" alt="Gecko waveform"><figcaption>实时开关周期时域波形（GeckoCIRCUITS 1.0 MNA）</figcaption></figure>' +
        (res.line_svg_url ? '<figure><img src="' + assetUrl(res.line_svg_url) + '?t=' + Date.now() + '" alt="PFC 120Hz waveform"><figcaption>60 Hz / 120 Hz 母线纹波与工频电流（对照 TI 图 7）</figcaption></figure>' : '');

      outSec.hidden = false;
      st.className = 'opstatus show';
      st.textContent = 'GeckoCIRCUITS 1.0 仿真收敛完成（任务目录：' + res.sim_id + '）。';
      outSec.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    } catch (err) {
      st.className = 'opstatus show err';
      if (String(err.message || '').toLowerCase().includes('failed to fetch')) {
        st.innerHTML = '未检测到本地后端服务（<code>http://127.0.0.1:8765</code>）：' +
          '<button type="button" onclick="window.location.href=\'mosfet-studio://start-bg\'" style="margin:0 6px">⚡ 一键启动本地服务</button>' +
          '（首次使用请先双击根目录 <code>注册网页一键启动协议.bat</code>，或直接双击 <code>launch_studio.vbs</code>）。';
      } else {
        st.textContent = '仿真失败：' + err.message;
      }
    } finally {
      btn.disabled = false;
    }
  };
})();
