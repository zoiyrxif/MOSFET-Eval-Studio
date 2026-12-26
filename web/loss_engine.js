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

// 独立手动参数版核心物理计算引擎（无需第一部分规格书曲线 JSON，全部关键器件参数由使用者手动输入）
const PKG_PRESETS = [
  ['CSP / PowerStage (0.10 nH)', 0.10],
  ['PDFN 5x6 / DFN / LFPAK (0.45 nH)', 0.45],
  ['TO-247-4 开尔文源极 (0.50 nH)', 0.50],
  ['TO-252 / DPAK (1.50 nH)', 1.50],
  ['TO-220 / TO-247 三脚 (4.00 nH)', 4.00],
];

const CONFIGS = {
  buck: [[12, 1.8, 30, 10, 600, 0.3, 700], ['同步整流（允许反向电流）', '二极管仿真（自动 CCM/DCM）'], { gate: 4.5, rgOn: 3.7, rgOff: 1.0, dead: 15, esr: 0, lCsi: 0.10 }],
  bq: [[10, 8.4, 1, 50, 800, 2.2, 70], ['自动 Buck / Boost', '强制 Buck', '强制 Boost', 'OTG：电池 → 适配器'], { gate: 5.2, pgate: 8.33, rgOn: 6.0, rgOff: 1.3, dead: 20, esr: 0, lCsi: 0.45 }],
  fly: [[24, 5, 4, 100, 250, 21, 560], ['自动 CCM / DCM', '仅 CCM', '仅 DCM'], { gate: 10, rgOn: 3.0, rgOff: 2.0, esr: 13.5, lCsi: 0.45 }],
  forward: [[48, 12, 10, 100, 200, 8.3, 564], ['同步整流 CCM', '禁止反向（理想续流）'], { gate: 11.3, pgate: 10, rgOn: 3.0, rgOff: 1.5, dead: 50, esr: 0, lCsi: 0.45 }],
  pfc: [[115, 390, 0.7692, 12000, 200, 140, 200], ['60 Hz · 两相交错', '50 Hz · 两相交错'], { gate: 13, rgOn: 6.11, rgOff: 6.11, esr: 0, lCsi: 4.00 }],
  llc: [[390, 12, 25, 120, 110, 55, 1330], ['指定开关频率', '工作在串联谐振点'], { gate: 10.5, rgOn: 4.3, rgOff: 1.0, dead: 310.4, esr: 0, lCsi: 4.00 }],
  load: [[5, 4.8, 2, 100, 0, 0, 100], ['稳态导通', '线性斜坡启动', '关断保持'], { pgate: 5, rgOn: 20000, rgOff: 20000, esr: 0, lCsi: 0 }],
};

// 默认手动参数样例（仅作初始演示值，使用者可在界面中直接覆盖为任意目标器件的规格书参数）
const SAMPLE_DEVS = {
  lowN_hs: { name: '自定义 N-MOS (30V 控制管)', ch: 'N', bv: 30, vgsPos: 20, vgsNeg: -20, vthMin: 1.1, vthTyp: 1.5, vthMax: 2.1, r25: 5.0, rHot: 7.2, tHot: 125, kManual: '', rgInt: 1.3, ciss: 920, crss: 28, qg: 6.8, qgd: 1.6, vpl: '', coss: 420, vTest: 17, qoss: 9.7, eoss: '', qrr: 12.5, vsd: 0.8 },
  lowN_ls: { name: '自定义 N-MOS (30V 同步管)', ch: 'N', bv: 30, vgsPos: 20, vgsNeg: -20, vthMin: 1.1, vthTyp: 1.5, vthMax: 2.1, r25: 2.1, rHot: 3.1, tHot: 125, kManual: '', rgInt: 1.0, ciss: 2300, crss: 48, qg: 15.5, qgd: 3.6, vpl: '', coss: 1300, vTest: 17, qoss: 28.0, eoss: '', qrr: 32.0, vsd: 0.78 },
  midN:    { name: '自定义 N-MOS (100V 中压管)', ch: 'N', bv: 100, vgsPos: 20, vgsNeg: -20, vthMin: 2.0, vthTyp: 2.8, vthMax: 3.6, r25: 8.5, rHot: 14.5, tHot: 125, kManual: '', rgInt: 1.5, ciss: 2100, crss: 35, qg: 34.0, qgd: 5.4, vpl: '', coss: 650, vTest: 50, qoss: 65.0, eoss: '', qrr: 130.0, vsd: 0.85 },
  highN:   { name: '自定义 N-MOS (600V 高压管)', ch: 'N', bv: 600, vgsPos: 20, vgsNeg: -20, vthMin: 2.5, vthTyp: 3.0, vthMax: 3.5, r25: 190, rHot: 380, tHot: 125, kManual: '', rgInt: 2.0, ciss: 1500, crss: 12, qg: 42.0, qgd: 14.0, vpl: '', coss: 95, vTest: 400, qoss: 90.0, eoss: 7.5, qrr: 1800, vsd: 0.9 },
  lowP:    { name: '自定义 P-MOS (30V 通路管)', ch: 'P', bv: 30, vgsPos: 20, vgsNeg: -20, vthMin: 1.0, vthTyp: 1.6, vthMax: 2.3, r25: 18.0, rHot: 26.0, tHot: 125, kManual: '', rgInt: 2.5, ciss: 1200, crss: 80, qg: 16.0, qgd: 4.5, vpl: '', coss: 220, vTest: 15, qoss: 8.0, eoss: '', qrr: 12.0, vsd: 0.85 },
  midP:    { name: '自定义 P-MOS (150V 钳位管)', ch: 'P', bv: 150, vgsPos: 20, vgsNeg: -20, vthMin: 2.0, vthTyp: 3.0, vthMax: 4.0, r25: 280, rHot: 520, tHot: 125, kManual: '', rgInt: 3.0, ciss: 600, crss: 40, qg: 18.0, qgd: 6.0, vpl: '', coss: 110, vTest: 75, qoss: 12.0, eoss: '', qrr: 60.0, vsd: 0.9 },
};

const SLOTS = {
  buck: [['Q1', '上管（控制管）', 'hi', 'lowN_hs'], ['Q2', '下管（同步管）', 'lo', 'lowN_ls']],
  bq: [
    ['Q1', '输入上管', 'hi', 'lowN_hs'], ['Q2', '输入下管', 'lo', 'lowN_ls'],
    ['Q3', '系统下管', 'ret', 'lowN_ls'], ['Q4', '系统上管', 'pass', 'lowN_hs'],
    ['Q5', '输入通路 1', 'path', 'lowP'], ['Q6', '输入通路 2', 'path', 'lowP'], ['Q7', '电池通路', 'bat', 'lowP'],
  ],
  fly: [['Q1', '原边主开关', 'pri', 'midN']],
  forward: [
    ['Q1', '次级同步整流', 'rect', 'midN'], ['Q2', '次级续流 1', 'free', 'midN'], ['Q3', '次级续流 2', 'free', 'midN'],
    ['Q4', '原边主开关 1', 'pri', 'midN'], ['Q5', '原边主开关 2', 'pri', 'midN'], ['Q6', '有源钳位管', 'clamp', 'midP'],
  ],
  pfc: [['Q1', 'A 相主开关', 'sw', 'highN'], ['Q2', 'B 相主开关', 'sw', 'highN']],
  llc: [['Q1', '半桥上管', 'sw', 'highN'], ['Q2', '半桥下管', 'sw', 'highN']],
  load: [['Q1', '串联开关 1', 'path', 'lowP'], ['Q2', '串联开关 2', 'path', 'lowP']],
};

const DEV_FIELDS = [
  ['name', '器件名称', 'text'],
  ['ch', '沟道 (N/P)', 'ch'],
  ['bv', 'BV_DSS (V)', 'num'],
  ['vgsPos', 'VGS,max+ (V)', 'num'],
  ['vgsNeg', 'VGS,max- (V)', 'num'],
  ['vthMin', 'Vth,min (V)', 'num'],
  ['vthTyp', 'Vth,typ (V)', 'num'],
  ['vthMax', 'Vth,max (V)', 'num'],
  ['r25', 'RDS(on)@25°C (mΩ)', 'num'],
  ['rHot', '高温 RDS(on) (mΩ, 选填)', 'opt'],
  ['tHot', '高温基准 T_hot (°C)', 'num'],
  ['kManual', '手动 k(TJ) (留空自动)', 'opt'],
  ['rgInt', '栅极内阻 Rg,int (Ω)', 'num'],
  ['ciss', 'Ciss (pF)', 'num'],
  ['crss', 'Crss (pF)', 'num'],
  ['qg', 'Qg @Vdrv (nC)', 'num'],
  ['qgd', 'Qgd (nC)', 'num'],
  ['vpl', '平台电压 Vpl (V, 留空估算)', 'opt'],
  ['coss', 'Coss (pF)', 'num'],
  ['vTest', 'Qoss/Qrr 测试电压 Vtest (V)', 'num'],
  ['qoss', 'Qoss @Vtest (nC, 选填)', 'opt'],
  ['eoss', 'EOSS @工作压 (µJ, 优先直取)', 'opt'],
  ['qrr', 'Qrr @Vtest (nC, 选填)', 'opt'],
  ['vsd', '体二极管压降 VSD (V)', 'num'],
];

function show(x) { return Number(x.toPrecision(5)).toString(); }
function numOrNull(v) { if (v === '' || v == null) return null; const n = Number(v); return Number.isFinite(n) ? n : null; }

// ---- 手动参数口径：全部基于使用者输入参数计算，不再依赖规格书识别 JSON ----
function evalTempFactor(dev, tj) {
  const km = numOrNull(dev.kManual);
  if (km != null && km > 0) return { k: km, note: '手动指定 k(TJ)=' + show(km) };
  if (Math.abs(tj - 25) < 1e-6) return { k: 1, note: '25 °C 基准，k=1' };
  const r25 = numOrNull(dev.r25), rHot = numOrNull(dev.rHot), tHot = numOrNull(dev.tHot) ?? 125;
  if (r25 > 0 && rHot > 0 && tHot > 25) {
    const k = Math.max(0.4, 1 + (rHot / r25 - 1) * (tj - 25) / (tHot - 25));
    return { k, note: '由 25 °C(' + show(r25) + ' mΩ) 与 ' + show(tHot) + ' °C(' + show(rHot) + ' mΩ) 线性插值，k=' + show(k) };
  }
  const k = Math.max(0.5, 1 + 0.006 * (tj - 25));
  return { k, note: '未填高温阻值，按硅管 +0.6%/°C 估算 k=' + show(k) };
}

function evalOnResistance(dev, tj) {
  const r25 = numOrNull(dev.r25);
  if (!(r25 > 0)) return { r: null, r25: null, k: null, note: '请填写 RDS(on)@25°C' };
  const tf = evalTempFactor(dev, tj);
  return { r: r25 * tf.k, r25, k: tf.k, note: show(r25) + ' mΩ × ' + show(tf.k) + ' = ' + show(r25 * tf.k) + ' mΩ（' + tf.note + '）' };
}

function evalOutputCharge(dev, vWork) {
  if (!(vWork > 0)) return { energy: 0, charge: 0, shortSrc: '0 V', note: '阻断电压为 0 V' };
  const eManual = numOrNull(dev.eoss);
  const qManual = numOrNull(dev.qoss);
  const vTest = numOrNull(dev.vTest) || vWork;
  const cossPf = numOrNull(dev.coss);
  // 电荷优先由同压 Qoss 按 √(V/Vtest) 缩放（模拟结电容非线性），无 Qoss 时按单点 Coss·V 估算
  let charge = null, qSrc = '';
  if (qManual != null && qManual >= 0) {
    charge = qManual * Math.sqrt(vWork / Math.max(1e-6, vTest));
    qSrc = 'Qoss=' + show(qManual) + ' nC @' + show(vTest) + ' V';
  } else if (cossPf != null && cossPf >= 0) {
    charge = cossPf * vWork * 0.001;
    qSrc = 'Coss=' + show(cossPf) + ' pF 估算';
  }
  // 能量优先直取手动 EOSS，其次由 Qoss 近似 (1/2 ~ 0.45)·V·Qoss 或 0.5·Coss·V²
  let energy = null, eSrc = '';
  if (eManual != null && eManual >= 0) {
    energy = eManual;
    eSrc = '手填 EOSS=' + show(eManual) + ' µJ';
  } else if (charge != null && qManual != null) {
    energy = 0.5 * charge * vWork * 0.001;
    eSrc = '0.5×Qoss×V（由 ' + qSrc + ' 推算）';
  } else if (cossPf != null && cossPf >= 0) {
    energy = 0.5 * cossPf * vWork * vWork * 1e-6;
    eSrc = '0.5×Coss×V²（' + qSrc + '）';
  }
  return { energy, charge, shortSrc: eSrc || qSrc, note: eSrc + (qSrc && eManual != null ? '；电荷按 ' + qSrc : '') };
}

function evalQrrNet(dev) {
  const qrr = numOrNull(dev.qrr);
  if (!(qrr > 0)) return { qDiode: 0, shortExpr: '未填 Qrr（按 0 nC）' };
  const qoss = numOrNull(dev.qoss);
  const vTest = numOrNull(dev.vTest);
  const cossPf = numOrNull(dev.coss);
  let qStrip = null, stripSrc = '';
  if (qoss != null && qoss >= 0) { qStrip = qoss; stripSrc = '同压 Qoss=' + show(qoss) + ' nC'; }
  else if (cossPf != null && vTest > 0) { qStrip = cossPf * vTest * 0.001; stripSrc = 'Coss×Vtest=' + show(qStrip) + ' nC'; }
  if (qStrip != null) {
    const qd = Math.max(0, qrr - qStrip);
    return { qDiode: qd, shortExpr: '净少子 ' + show(qrr) + '−' + show(qStrip) + '=' + show(qd) + ' nC（已剥离 ' + stripSrc + '）' };
  }
  return { qDiode: qrr, shortExpr: 'Qrr=' + show(qrr) + ' nC（未填 Qoss 未剥离）' };
}

function evalGateCharge(dev, vWork) {
  const qg = numOrNull(dev.qg), qgd = numOrNull(dev.qgd) ?? 0;
  const crss = numOrNull(dev.crss) ?? 0, vTest = numOrNull(dev.vTest) || vWork;
  const dQgdHv = crss > 0 && vWork > vTest ? crss * (vWork - vTest) * 0.001 : 0;
  const qgdEff = qgd > 0 ? Math.max(0.1, qgd + dQgdHv) : (crss > 0 ? Math.max(0.1, crss * vWork * 0.001) : null);
  const qgCorrected = qg != null ? Math.max(0, qg + dQgdHv) : null;
  const qgSync = qg != null ? Math.max(0, qg - qgd) : null;
  return { qgCorrected, qgSync, qgdEff, dQgdHv };
}

function slotGateSpec(t, key, dev, p) {
  const isP = dev.ch === 'P';
  if (t === 'buck') { const vg = key === 'Q1' ? p.gate : p.gate + 0.2; return { vdrv: vg, vmin: 0, vmax: vg, desc: key === 'Q1' ? '自举驱动 +' + show(vg) + ' V' : 'LDO 驱动 +' + show(vg) + ' V' }; }
  if (t === 'bq') {
    if (key === 'Q1' || key === 'Q4') return { vdrv: p.gate, vmin: 0, vmax: p.gate, desc: '自举驱动 +' + show(p.gate) + ' V' };
    if (key === 'Q2' || key === 'Q3') { const vg = Math.min(6, p.gate + 0.8); return { vdrv: vg, vmin: 0, vmax: vg, desc: 'REGN 驱动 +' + show(vg) + ' V' }; }
    if (key === 'Q5' || key === 'Q6') { const vg = Math.min(20, p.vin * 100 / 120); return { vdrv: vg, vmin: -vg, vmax: 0, desc: '分压钳位 −' + show(vg) + ' V' }; }
    if (key === 'Q7') return { vdrv: 10, vmin: -11.5, vmax: 0, desc: 'BATDRV −10 V（上限 −11.5 V）' };
  }
  if (t === 'llc') return { vdrv: p.gate, vmin: -p.gate, vmax: p.gate, desc: '隔离双极驱动 ±' + show(p.gate) + ' V' };
  if (isP) return { vdrv: p.pgate, vmin: -p.pgate, vmax: 0, desc: 'P 管栅源驱动 −' + show(p.pgate) + ' V' };
  return { vdrv: p.gate, vmin: 0, vmax: p.gate, desc: 'N 管栅源驱动 +' + show(p.gate) + ' V' };
}

function hardSwitchTiming(dev, vStartOn, iOn, vEndOff, iOff, rgOnExt, rgOffExt, manualOn, manualOff, tj = 25, lCsi = 0, vNeg = 0) {
  const vdrv = dev.gateSpec.vdrv;
  const ron = dev.r ?? 0, rgInt = numOrNull(dev.rgInt) ?? 1.5, rgOn = rgOnExt + rgInt, rgOff = rgOffExt + rgInt;
  const dIon = Math.abs(iOn || 0), dIoff = Math.abs(iOff || 0);
  const vMax = Math.max(vStartOn || 0, vEndOff || 0);
  const gc = evalGateCharge(dev, vMax);
  // Vth 温漂按硅管典型 -3 mV/°C 修正
  const vth25 = Math.abs(numOrNull(dev.vthTyp) ?? (((numOrNull(dev.vthMin) ?? 1.5) + (numOrNull(dev.vthMax) ?? 2.5)) / 2));
  const vth = Math.max(0.3, vth25 - 0.003 * (tj - 25));
  const vplManual = numOrNull(dev.vpl);
  const vplOn = vplManual != null ? Math.max(vth + 0.1, vplManual) : vth + 1.2;
  const vplOff = vplOn;
  const cissNf = numOrNull(dev.ciss) != null ? numOrNull(dev.ciss) * 0.001 : null;

  const vOnEnd = Math.min(vStartOn || 0, dIon * ron * 0.001), dVon = Math.max(0, (vStartOn || 0) - vOnEnd);
  let ton = null, tIOn = null, tVOn = null, didtOn = 0, vEffOn = vStartOn || 0, eon = null, tonNote = '';
  if (dIon === 0) { ton = 0; tIOn = 0; tVOn = 0; didtOn = 0; vEffOn = vStartOn || 0; eon = 0; tonNote = 'ΔI=0 A → 0 ns'; }
  else if (manualOn != null) {
    ton = manualOn; tIOn = 0.5 * manualOn; tVOn = 0.5 * manualOn; didtOn = dIon / Math.max(1e-6, tIOn);
    vEffOn = Math.max(0, (vStartOn || 0) - lCsi * didtOn); eon = 0.5 * dVon * dIon * ton * 0.001; tonNote = '手填 ' + show(manualOn) + ' ns';
  } else if (!(vdrv > vplOn && vplOn > vth)) {
    tonNote = 'Vdrv=' + show(vdrv) + ' V ≤ Vpl=' + show(vplOn) + ' V';
  } else if (cissNf != null && gc.qgdEff != null) {
    const qgs2 = cissNf * (vplOn - vth), vMid = 0.5 * (vth + vplOn);
    const iI0 = (vdrv - vMid) / rgOn, iV = (vdrv - vplOn) / rgOn;
    tIOn = qgs2 / iI0 + (lCsi * dIon) / (vdrv - vMid);
    didtOn = dIon / Math.max(1e-9, tIOn);
    vEffOn = Math.max(0, (vStartOn || 0) - lCsi * didtOn);
    tVOn = gc.qgdEff / iV;
    ton = tIOn + tVOn;
    eon = 0.5 * (vEffOn * dIon * tIOn + dVon * dIon * tVOn) * 0.001;
    tonNote = 't_I(' + show(rgOn) + ' Ω, ' + show(cissNf) + ' nF, ' + show(lCsi) + ' nH) + t_V(' + show(gc.qgdEff) + ' nC) = ' + show(tIOn) + ' + ' + show(tVOn) + ' = ' + show(ton) + ' ns（di/dt=' + show(didtOn) + ' A/ns）';
  } else tonNote = '请填写 Ciss 与 Qgd';

  const vOffStart = Math.min(vEndOff || 0, dIoff * ron * 0.001), dVoff = Math.max(0, (vEndOff || 0) - vOffStart);
  let toff = null, tVOff = null, tIOff = null, eoff = null, toffNote = '';
  if (dIoff === 0) { toff = 0; tVOff = 0; tIOff = 0; eoff = 0; toffNote = 'ΔI=0 A → 0 ns'; }
  else if (manualOff != null) {
    toff = manualOff; tVOff = 0.5 * manualOff; tIOff = 0.5 * manualOff; eoff = 0.5 * dVoff * dIoff * toff * 0.001; toffNote = '手填 ' + show(manualOff) + ' ns';
  } else if (!((vplOff + vNeg) > 0 && vplOff > vth)) {
    toffNote = '关断驱动压差不足';
  } else if (cissNf != null && gc.qgdEff != null) {
    const qgs2 = cissNf * (vplOff - vth), vMid = 0.5 * (vth + vplOff);
    const iV = (vplOff + vNeg) / rgOff, iI0 = (vMid + vNeg) / rgOff;
    tVOff = gc.qgdEff / iV;
    tIOff = qgs2 / iI0 + (lCsi * dIoff) / (vMid + vNeg);
    toff = tVOff + tIOff;
    eoff = 0.5 * dVoff * dIoff * toff * 0.001;
    toffNote = 't_I(' + show(rgOff) + ' Ω, ' + show(cissNf) + ' nF, ' + show(lCsi) + ' nH) + t_V(' + show(gc.qgdEff) + ' nC) = ' + show(tIOff) + ' + ' + show(tVOff) + ' = ' + show(toff) + ' ns';
  } else toffNote = '请填写 Ciss 与 Qgd';

  return { ton, toff, tIOn, tVOn, tVOff, tIOff, didtOn, vEffOn, eon, eoff, qgCorrected: gc.qgCorrected, qgSync: gc.qgSync, qgdEff: gc.qgdEff, tonNote, toffNote, note: tonNote || toffNote };
}

function compute(t, p, k, models, effTJ, tempMode) {
  const { vin: v, vout: o, amps: i, limit, cap, khz, ind, ratio: n, extra: x, esr } = p;
  const f = khz * 1000, L = ind * 1e-6, C = cap * 1e-6, E = esr * 0.001, po = o * i, sq = Math.sqrt;
  const rows = [], tips = [];
  let status = '', summary = '', d, di, imax, imin, avg = i, rip, capRipple, iripple;
  const line = (label, val, unit, formula, tags, rank = '') => rows.push({ label, val, unit, formula, tags, rank });
  const need = (yes, msg) => { if (!yes) throw Error(msg); };
  const failed = models.map(() => false), vthWarn = models.map(() => false), screenMsgs = models.map(() => []);
  const partTags = Object.fromEntries(SLOTS[t].map(([key, , tag]) => [key, tag]));
  const stressMap = {};
  const setStress = (stress, ...keys) => { for (const key of keys) stressMap[key] = stress; };
  const cond = {}, dynLoss = {}, roles = {};
  let cycleHz = f;
  const copper = (ms, key) => { cond[key] = models.map(a => ms === 0 ? 0 : Number.isFinite(a[key].r) ? ms * a[key].r * 0.001 : null); };

  line('有效评估结温 TJ', effTJ, '°C', tempMode === 'TA' ? '<math display="block"><mrow><msub><mi>T</mi><mi>A</mi></msub><mo>+</mo><mn>10</mn></mrow></math>' : '<math display="block"><msub><mi>T</mi><mi>J</mi></msub></math>', 'hi lo sw pri rect free clamp path bat');
  rows.at(-1).notes = models.map(() => tempMode === 'TA' ? show(p.temp) + ' + 10 = ' + show(effTJ) + ' °C（按环温评估结温）' : '设定工作结温 ' + show(effTJ) + ' °C');

  function finish() {
    const bvRows = [], vgsRows = [], vthRows = [];
    for (const [key, , tag] of SLOTS[t]) {
      const stress = stressMap[key];
      if (stress != null) {
        const bvVals = models.map((a, j) => {
          const bv = numOrNull(a[key].bv), z = bv != null ? bv - stress : null;
          if (z == null || z <= 0) { failed[j] = true; screenMsgs[j].push(key + ' BV 不足（' + show(bv ?? 0) + ' V ≤ ' + show(stress) + ' V）'); }
          return z;
        });
        bvRows.push({ label: key + ' · 主筛 BV 耐压余量', val: bvVals, unit: 'V', formula: '<math display="block"><mrow><msub><mi>BV</mi><mi>DSS</mi></msub><mo>−</mo><msub><mi>V</mi><mi>stress</mi></msub></mrow></math>', tags: tag, rank: 'high', spec: true, notes: models.map((a, j) => bvVals[j] != null ? show(numOrNull(a[key].bv)) + ' − ' + show(stress) + ' = ' + show(bvVals[j]) + ' V' : '—') });
      }
      const vgsVals = models.map((a, j) => {
        const gs = a[key].gateSpec, vp = numOrNull(a[key].vgsPos), vn = numOrNull(a[key].vgsNeg);
        if (vp == null || vn == null) return null;
        const m = Math.min(vp - gs.vmax, gs.vmin - vn);
        if (m < 0) { failed[j] = true; screenMsgs[j].push(key + ' VGS 超限（' + show(gs.vmin) + '~' + show(gs.vmax) + ' V）'); }
        return m;
      });
      vgsRows.push({ label: key + ' · 主筛 VGS 耐压余量', val: vgsVals, unit: 'V', formula: '<math display="block"><mrow><mi>min</mi><mo>(</mo><mrow><msub><mi>V</mi><mi>GSmaxpos</mi></msub><mo>−</mo><msub><mi>V</mi><mi>GSpos</mi></msub></mrow><mo>,</mo><mrow><msub><mi>V</mi><mi>GSneg</mi></msub><mo>−</mo><msub><mi>V</mi><mi>GSmaxneg</mi></msub></mrow><mo>)</mo></mrow></math>', tags: tag, rank: 'high', spec: true, notes: models.map((a, j) => { const gs = a[key].gateSpec; return vgsVals[j] != null ? 'min(' + show(numOrNull(a[key].vgsPos)) + ' − ' + show(gs.vmax) + ', ' + show(gs.vmin) + ' − (' + show(numOrNull(a[key].vgsNeg)) + ')) = ' + show(vgsVals[j]) + ' V（' + gs.desc + '）' : '—'; }) });
      const vthVals = models.map((a, j) => {
        const gs = a[key].gateSpec, vthMax = numOrNull(a[key].vthMax) != null ? Math.abs(numOrNull(a[key].vthMax)) : null, vthMin = Math.abs(numOrNull(a[key].vthMin) ?? 0);
        if (vthMax == null) return null;
        const m = gs.vdrv - vthMax;
        if (gs.vdrv < vthMin) { failed[j] = true; screenMsgs[j].push(key + ' 驱动低于 Vth,min（' + show(gs.vdrv) + ' V < ' + show(vthMin) + ' V）'); }
        else if (m < 0) { vthWarn[j] = true; screenMsgs[j].push(key + ' 驱动低于 Vth,max（' + show(gs.vdrv) + ' V < ' + show(vthMax) + ' V）'); }
        return m;
      });
      vthRows.push({ label: key + ' · 次筛 VTH 驱动余量', val: vthVals, unit: 'V', formula: '<math display="block"><mrow><msub><mi>V</mi><mi>drv</mi></msub><mo>−</mo><msub><mi>V</mi><mi>thmax</mi></msub></mrow></math>', tags: tag, rank: 'high', spec: true, notes: models.map((a, j) => vthVals[j] != null ? show(a[key].gateSpec.vdrv) + ' − ' + show(Math.abs(numOrNull(a[key].vthMax))) + ' = ' + show(vthVals[j]) + ' V' : '—') });
    }
    const summaryRow = { label: '方案初筛结论（主筛 BV/VGS · 次筛 VTH）', val: models.map((_, j) => failed[j] ? '主筛未通过：' + screenMsgs[j].join('；') : vthWarn[j] ? '次筛告警：' + screenMsgs[j].join('；') : '主筛与次筛均通过'), unit: '', formula: '<math display="block"><mi>BV</mi><mo>,</mo><msub><mi>V</mi><mi>GS</mi></msub><mo>,</mo><msub><mi>V</mi><mi>th</mi></msub></math>', tags: Object.values(partTags).join(' '), rank: '', spec: true, screenSummary: true };
    rows.unshift(summaryRow, ...bvRows, ...vgsRows, ...vthRows);

    for (const [key, , tag] of SLOTS[t]) {
      line(key + ' · 评估结温下导通电阻', models.map(a => a[key].r ?? null), 'mΩ', '<math display="block"><mrow><msub><mi>R</mi><mi>DS25</mi></msub><mo>·</mo><mrow><mi>k</mi><mo>(</mo><msub><mi>T</mi><mi>J</mi></msub><mo>)</mo></mrow></mrow></math>', tag, 'low');
      const rRow = rows.at(-1); rRow.spec = true;
      rRow.notes = models.map(a => a[key].rNote);
    }

    const lCsiIn = p.lCsi ?? 0, fKhz = cycleHz / 1000, dynParts = {};
    for (const [key, , tag] of SLOTS[t]) {
      const role = roles[key] || { kind: 'static' };
      dynLoss[key] = models.map(() => 0);
      dynParts[key] = models.map(() => ({ sw: 0, rr: 0, coss: 0, dead: 0, gate: 0 }));
      const rgOnUse = role.rgOn ?? p.rgOn, rgOffUse = role.rgOff ?? p.rgOff;

      if (role.kind === 'hard') {
        if (role.pfcBins) {
          const pfcRes = models.map(a => {
            const qBus = evalOutputCharge(a[key], o), eOssBus = qBus.energy ?? 0;
            let pOnSum = 0, pOffChSum = 0, pOffRawSum = 0, pCossSum = 0, tOnSum = 0, tOffSum = 0, ccmCnt = 0, ok = true, lastErr = '';
            const N = role.pfcBins.length;
            for (const bin of role.pfcBins) {
              const swb = hardSwitchTiming(a[key], bin.vOn, bin.iOn, o, bin.iOff, rgOnUse, rgOffUse, p.ton, p.toff, effTJ, lCsiIn, 0);
              if (swb.eon == null || swb.eoff == null) { ok = false; lastErr = swb.note; break; }
              const qb = evalOutputCharge(a[key], bin.vOn);
              if (qb.energy == null) { ok = false; lastErr = '缺少 Coss/EOSS 参数'; break; }
              pOnSum += swb.eon * cycleHz * 1e-6 / N;
              pOffRawSum += swb.eoff * cycleHz * 1e-6 / N;
              pOffChSum += Math.max(0, swb.eoff - eOssBus) * cycleHz * 1e-6 / N;
              pCossSum += qb.energy * cycleHz * 1e-6 / N;
              tOnSum += (swb.ton || 0) / N; tOffSum += (swb.toff || 0) / N;
              if (bin.ccm) ccmCnt++;
            }
            const gc = evalGateCharge(a[key], o);
            const pGate = gc.qgCorrected != null ? cycleHz * a[key].gateSpec.vdrv * gc.qgCorrected * 1e-9 : null;
            return { ok, lastErr, pOn: pOnSum, pOffCh: pOffChSum, pOffRaw: pOffRawSum, pCoss: pCossSum, pGate, tOnAvg: tOnSum, tOffAvg: tOffSum, ccmPct: 100 * ccmCnt / N, qBus, gc, eOssBus };
          });
          line(key + ' · 240 段平均开关时间（含 Lcsi）', pfcRes.map(z => z.ok ? show(z.tOnAvg) + ' / ' + show(z.tOffAvg) + ' ns' : null), '', '<math display="block"><mfrac><msub><mi>t</mi><mi>onAvg</mi></msub><msub><mi>t</mi><mi>offAvg</mi></msub></mfrac></math>', tag);
          rows.at(-1).notes = pfcRes.map(z => z.ok ? show(z.tOnAvg) + ' / ' + show(z.tOffAvg) + ' ns（Lcsi=' + show(lCsiIn) + ' nH，CCM ' + show(z.ccmPct) + '%）' : z.lastErr);
          line(key + ' · 240 段开关沟道交叠（已扣关断 Eoss）', pfcRes.map(z => z.ok ? z.pOn + z.pOffCh : null), 'W', '<math display="block"><mrow><msub><mi>P</mi><mi>on</mi></msub><mo>+</mo><mrow><mrow><mi>max</mi><mo>(</mo><mn>0</mn><mo>,</mo><mrow><msub><mi>E</mi><mi>offVI</mi></msub><mo>−</mo><msub><mi>E</mi><mi>oss</mi></msub></mrow><mo>)</mo></mrow><mo>·</mo><msub><mi>f</mi><mi>s</mi></msub></mrow></mrow></math>', tag, 'low');
          rows.at(-1).notes = pfcRes.map(z => z.ok ? show(z.pOn) + ' + max(0, E_offVI − ' + show(z.eOssBus) + ' µJ) × ' + show(fKhz) + ' kHz = ' + show(z.pOn + z.pOffCh) + ' W（未扣参考 ' + show(z.pOffRaw) + ' W）' : z.lastErr);
          line(key + ' · 自身输出电容开通损耗（EOSS 优先）', pfcRes.map(z => z.ok ? z.pCoss : null), 'W', '<math display="block"><mrow><mi>mean</mi><mo>(</mo><mrow><msub><mi>f</mi><mi>s</mi></msub><mo>·</mo><mrow><mi>E_oss</mi><mo>(</mo><msub><mi>V</mi><mi>on</mi></msub><mo>)</mo></mrow></mrow><mo>)</mo></mrow></math>', tag, 'low');
          rows.at(-1).notes = pfcRes.map(z => z.ok ? 'mean(' + show(fKhz) + ' kHz × E_oss(V_on)) = ' + show(z.pCoss) + ' W（' + z.qBus.shortSrc + '）' : z.lastErr);
          line(key + ' · 栅极驱动环路损耗', pfcRes.map(z => z.pGate), 'W', '<math display="block"><mrow><mrow><msub><mi>f</mi><mi>s</mi></msub><mo>·</mo><msub><mi>V</mi><mi>drv</mi></msub></mrow><mo>·</mo><msub><mi>Q</mi><mi>g</mi></msub></mrow></math>', tag, 'low');
          rows.at(-1).notes = pfcRes.map((z, j) => z.pGate != null ? show(fKhz) + ' kHz × ' + show(models[j][key].gateSpec.vdrv) + ' V × ' + show(z.gc.qgCorrected) + ' nC = ' + show(z.pGate) + ' W' : '请填写 Qg');
          models.forEach((_, j) => { if (pfcRes[j].ok) { dynParts[key][j].sw = pfcRes[j].pOn + pfcRes[j].pOffCh; dynParts[key][j].coss = pfcRes[j].pCoss; dynParts[key][j].gate = pfcRes[j].pGate ?? 0; dynLoss[key][j] = dynParts[key][j].sw + dynParts[key][j].coss + dynParts[key][j].gate; } });
        } else {
          const swList = models.map(a => hardSwitchTiming(a[key], role.vOnStart, role.iOn, role.vOffEnd, role.iOff, rgOnUse, rgOffUse, p.ton, p.toff, effTJ, lCsiIn, 0));
          const pOnRaw = swList.map(z => z.eon != null ? z.eon * cycleHz * 1e-6 : null);
          const pOn = role.zvsOn ? models.map(() => 0) : pOnRaw;
          const pOff = swList.map(z => z.eoff != null ? z.eoff * cycleHz * 1e-6 : null);
          const pOver = pOn.map((a, j) => a != null && pOff[j] != null ? a + pOff[j] : null);
          const cossP = models.map(a => {
            const q = evalOutputCharge(a[key], role.vCoss);
            if (q.energy == null) return { p: null, pHard: null, q };
            const pHard = q.energy * cycleHz * 1e-6 * (role.cossMult ?? 1);
            return { p: role.zvsOn ? 0 : pHard, pHard, q };
          });
          const tWinNs = 1e9 / cycleHz;
          line(key + ' · 开通/关断动作时间（含 Lcsi 负反馈）', swList.map(z => z.ton != null && z.toff != null ? show(z.ton) + ' / ' + show(z.toff) + ' ns' : null), '', '<math display="block"><mrow><mrow><mi>t_I</mi><mo>(</mo><msub><mi>R</mi><mi>g</mi></msub><mo>,</mo><msub><mi>C</mi><mi>iss</mi></msub><mo>,</mo><msub><mi>L</mi><mi>csi</mi></msub><mo>)</mo></mrow><mo>+</mo><mrow><mi>t_V</mi><mo>(</mo><msub><mi>Q</mi><mi>gdeff</mi></msub><mo>)</mo></mrow></mrow></math>', tag);
          rows.at(-1).notes = swList.map(z => {
            if (z.ton == null || z.toff == null) return z.note;
            const bWarn = (z.tIOn + z.tIOff) > 0.25 * tWinNs ? '【Lcsi 过大，换流接近导通窗口】' : '';
            return '开：' + z.tonNote + '；关：' + z.toffNote + (bWarn ? ' ' + bWarn : '');
          });
          line(key + (role.zvsOn ? ' · 开关交叠损耗（ZVS 开通 + 关断交叠）' : ' · 开关交叠损耗（真实 ΔV·ΔI 与单一 di/dt）'), pOver, 'W', '<math display="block"><mrow><msub><mi>f</mi><mi>s</mi></msub><mo>·</mo><mrow><mo>(</mo><mrow><msub><mi>E</mi><mi>on</mi></msub><mo>+</mo><msub><mi>E</mi><mi>off</mi></msub></mrow><mo>)</mo></mrow></mrow></math>', tag, 'low');
          rows.at(-1).notes = swList.map((z, j) => pOver[j] != null ? (role.zvsOn ? show(fKhz) + ' kHz × (0 + ' + show(z.eoff) + ') µJ = ' + show(pOff[j]) + ' W' : show(fKhz) + ' kHz × (' + show(z.eon) + ' + ' + show(z.eoff) + ') µJ = ' + show(pOver[j]) + ' W') : z.note);
          line(key + ' · 自身输出电容开通损耗（EOSS 优先）', cossP.map(z => z.p), 'W', '<math display="block"><mrow><msub><mi>f</mi><mi>s</mi></msub><mo>·</mo><mrow><mi>E_oss</mi><mo>(</mo><msub><mi>V</mi><mi>on</mi></msub><mo>)</mo></mrow></mrow></math>', tag, 'low');
          rows.at(-1).notes = cossP.map(z => z.p == null ? '请填写 Coss/Qoss/EOSS' : (role.zvsOn ? 'ZVS 回收 → 0 W（硬开通参考 ' + show(z.pHard) + ' W）' : show(fKhz) + ' kHz × ' + show(z.q.energy * (role.cossMult ?? 1)) + ' µJ = ' + show(z.p) + ' W（' + z.q.shortSrc + '）'));
          const pGate = models.map((a, j) => { const qg = role.zvsOn ? swList[j].qgSync : swList[j].qgCorrected; return qg != null ? cycleHz * a[key].gateSpec.vdrv * qg * 1e-9 : null; });
          line(key + ' · 栅极驱动环路损耗', pGate, 'W', '<math display="block"><mrow><mrow><msub><mi>f</mi><mi>s</mi></msub><mo>·</mo><msub><mi>V</mi><mi>drv</mi></msub></mrow><mo>·</mo><msub><mi>Q</mi><mi>geff</mi></msub></mrow></math>', tag, 'low');
          rows.at(-1).notes = models.map((a, j) => { const qg = role.zvsOn ? swList[j].qgSync : swList[j].qgCorrected; return pGate[j] != null ? show(fKhz) + ' kHz × ' + show(a[key].gateSpec.vdrv) + ' V × ' + show(qg) + ' nC = ' + show(pGate[j]) + ' W' : '请填写 Qg'; });
          models.forEach((_, j) => { dynParts[key][j].sw = pOver[j] ?? 0; dynParts[key][j].coss = cossP[j].p ?? 0; dynParts[key][j].gate = pGate[j] ?? 0; dynLoss[key][j] += dynParts[key][j].sw + dynParts[key][j].coss + dynParts[key][j].gate; });

          if (role.syncKey) {
            const partner = models.map(a => evalOutputCharge(a[role.syncKey], role.vCoss));
            const chgP = partner.map(z => z.charge != null && z.energy != null && role.cossMult !== 0 ? Math.max(0, (role.vCoss * z.charge * 0.001 - z.energy)) * cycleHz * 1e-6 : role.cossMult === 0 ? 0 : null);
            line(key + ' · 对同步管 ' + role.syncKey + ' Coss 充电耗散', chgP, 'W', '<math display="block"><mrow><msub><mi>f</mi><mi>s</mi></msub><mo>·</mo><mrow><mo>(</mo><mrow><mrow><msub><mi>V</mi><mi>bus</mi></msub><mo>·</mo><msub><mi>Q</mi><mi>ossSync</mi></msub></mrow><mo>−</mo><msub><mi>E</mi><mi>ossSync</mi></msub></mrow><mo>)</mo></mrow></mrow></math>', tag, 'low');
            rows.at(-1).notes = partner.map((z, j) => chgP[j] != null ? (role.cossMult === 0 ? 'DCM 为 0 W' : show(fKhz) + ' kHz × (' + show(role.vCoss) + ' V × ' + show(z.charge) + ' nC − ' + show(z.energy) + ' µJ) = ' + show(chgP[j]) + ' W') : '请填写同步管 Coss/Qoss');
            models.forEach((_, j) => { dynParts[key][j].coss += (chgP[j] ?? 0); dynLoss[key][j] += (chgP[j] ?? 0); });

            const rrList = models.map((a, j) => {
              const qInfo = evalQrrNet(a[role.syncKey]), sw = swList[j];
              if (!(role.iOn > 0) || !(qInfo.qDiode > 0)) return { p: 0, note: !(role.iOn > 0) ? 'DCM 零电流开通 → 0 W' : qInfo.shortExpr };
              if (!(sw.didtOn > 0)) return { p: null, note: '缺少开通换流斜率 di/dt' };
              const calc = (qNc) => { const ta = Math.sqrt(2 * qNc / sw.didtOn), irr = sw.didtOn * ta; return { ta, irr, p: cycleHz * sw.vEffOn * (role.iOn + 0.5 * irr) * ta * 1e-9 }; };
              const nom = calc(qInfo.qDiode), lo = calc(0.5 * qInfo.qDiode), hi = calc(2.0 * qInfo.qDiode);
              return { p: nom.p, note: show(fKhz) + ' kHz × ' + show(sw.vEffOn) + ' V × (' + show(role.iOn) + ' + 0.5×' + show(nom.irr) + ') A × ' + show(nom.ta) + ' ns = ' + show(nom.p) + ' W（' + qInfo.shortExpr + '；0.5×–2× 敏感区间 ' + show(lo.p) + '–' + show(hi.p) + ' W）' };
            });
            line(key + ' · 同步管 ' + role.syncKey + ' 反向恢复损耗（Eberle + 自动剥离）', rrList.map(z => z.p), 'W', '<math display="block"><mrow><mrow><mrow><msub><mi>f</mi><mi>s</mi></msub><mo>·</mo><msub><mi>V</mi><mi>effon</mi></msub></mrow><mo>·</mo><mrow><mo>(</mo><mrow><msub><mi>I</mi><mi>on</mi></msub><mo>+</mo><mrow><mn>0.5</mn><mo>·</mo><msub><mi>I</mi><mi>rr</mi></msub></mrow></mrow><mo>)</mo></mrow></mrow><mo>·</mo><msub><mi>t</mi><mi>a</mi></msub></mrow></math>', tag, 'low');
            rows.at(-1).notes = rrList.map(z => z.note);
            models.forEach((_, j) => { dynParts[key][j].rr = (rrList[j].p ?? 0); dynLoss[key][j] += (rrList[j].p ?? 0); });
          }
        }
      } else if (role.kind === 'sync') {
        const vsds = models.map(a => Math.max(0.2, (numOrNull(a[key].vsd) ?? 0.8) - 0.002 * (effTJ - 25)));
        const deadNs = p.dead ?? 0;
        const pDead = vsds.map(vf => deadNs === 0 ? 0 : deadNs * 1e-9 * cycleHz * (role.iVal + role.iPk) * vf);
        const pGate = models.map(a => { const gc = evalGateCharge(a[key], stressMap[key] || 0); return { p: gc.qgSync != null ? cycleHz * a[key].gateSpec.vdrv * gc.qgSync * 1e-9 : null, qg: gc.qgSync }; });
        const pCossSync = role.vCossSync > 0 ? models.map(a => evalOutputCharge(a[key], role.vCossSync)) : null;
        const totSync = pDead.map((dW, j) => dW + (pGate[j].p ?? 0) + (pCossSync?.[j]?.energy != null ? pCossSync[j].energy * cycleHz * 1e-6 : 0));
        line(key + ' · 替代算法：死区体二极管导通 + ZVS 驱动损耗', totSync, 'W', '<math display="block"><mrow><mrow><mrow><mrow><msub><mi>f</mi><mi>s</mi></msub><mo>·</mo><msub><mi>t</mi><mi>dead</mi></msub></mrow><mo>·</mo><mrow><mo>(</mo><mrow><msub><mi>I</mi><mi>val</mi></msub><mo>+</mo><msub><mi>I</mi><mi>pk</mi></msub></mrow><mo>)</mo></mrow></mrow><mo>·</mo><msub><mi>V</mi><mi>SD</mi></msub></mrow><mo>+</mo><mrow><mrow><msub><mi>f</mi><mi>s</mi></msub><mo>·</mo><msub><mi>V</mi><mi>drv</mi></msub></mrow><mo>·</mo><msub><mi>Q</mi><mi>gSync</mi></msub></mrow></mrow></math>', tag, 'low');
        rows.at(-1).notes = vsds.map((vf, j) => {
          const cW = pCossSync?.[j]?.energy != null ? pCossSync[j].energy * cycleHz * 1e-6 : 0;
          return show(fKhz) + ' kHz × ' + show(deadNs) + ' ns × (' + show(role.iVal) + '+' + show(role.iPk) + ') A × ' + show(vf) + ' V + ' + show(fKhz) + ' kHz × ' + show(models[j][key].gateSpec.vdrv) + ' V × ' + show(pGate[j].qg ?? 0) + ' nC' + (cW > 0 ? ' + ' + show(cW) + ' W(Coss)' : '') + ' = ' + show(totSync[j]) + ' W';
        });
        if (deadNs > 0 && role.syncDuty > 0 && deadNs * 2e-9 * cycleHz < role.syncDuty) {
          cond[key] = cond[key].map((z, j) => z == null ? null : Math.max(0, z - (role.iVal ** 2 + role.iPk ** 2) * deadNs * 1e-9 * cycleHz * (models[j][key].r ?? 0) * 0.001));
        }
        models.forEach((_, j) => { const cW = pCossSync?.[j]?.energy != null ? pCossSync[j].energy * cycleHz * 1e-6 : 0; dynParts[key][j].dead = pDead[j]; dynParts[key][j].gate = pGate[j].p ?? 0; dynParts[key][j].coss = cW; dynLoss[key][j] += pDead[j] + (pGate[j].p ?? 0) + cW; });
      } else if (role.kind === 'forward_sr') {
        const swList = models.map(a => hardSwitchTiming(a[key], role.vOnStart, role.iOn, 0, 0, rgOnUse, rgOffUse, p.ton, 0, effTJ, lCsiIn, 0));
        const pOn = swList.map(z => z.eon != null ? z.eon * cycleHz * 1e-6 : null);
        const cossQ1 = models.map(a => evalOutputCharge(a[key], role.vOnStart));
        const pCoss = cossQ1.map(z => z.energy != null ? z.energy * cycleHz * 1e-6 : null);
        const pGate = models.map((a, j) => swList[j].qgCorrected != null ? cycleHz * a[key].gateSpec.vdrv * swList[j].qgCorrected * 1e-9 : null);
        const vsds = models.map(a => Math.max(0.2, (numOrNull(a[key].vsd) ?? 0.85) - 0.002 * (effTJ - 25)));
        const deadNs = p.dead ?? 50;
        const pDead = vsds.map(vf => deadNs * 1e-9 * cycleHz * role.iOff * vf);
        const totSr = pOn.map((a, j) => (a ?? 0) + (pCoss[j] ?? 0) + (pGate[j] ?? 0) + pDead[j]);
        line(key + ' · 替代算法：开通交叠 + Coss + 驱动 + 关断死区', totSr, 'W', '<math display="block"><mrow><mrow><mrow><msub><mi>P</mi><mi>on</mi></msub><mo>+</mo><msub><mi>P</mi><mi>coss</mi></msub></mrow><mo>+</mo><msub><mi>P</mi><mi>gate</mi></msub></mrow><mo>+</mo><mrow><mrow><mrow><msub><mi>f</mi><mi>s</mi></msub><mo>·</mo><msub><mi>t</mi><mi>dead</mi></msub></mrow><mo>·</mo><msub><mi>I</mi><mi>pk</mi></msub></mrow><mo>·</mo><msub><mi>V</mi><mi>SD</mi></msub></mrow></mrow></math>', tag, 'low');
        rows.at(-1).notes = swList.map((z, j) => show(pOn[j] ?? 0) + ' + ' + show(pCoss[j] ?? 0) + ' + ' + show(pGate[j] ?? 0) + ' + ' + show(pDead[j]) + ' = ' + show(totSr[j]) + ' W');
        models.forEach((_, j) => { dynParts[key][j].sw = pOn[j] ?? 0; dynParts[key][j].coss = pCoss[j] ?? 0; dynParts[key][j].gate = pGate[j] ?? 0; dynParts[key][j].dead = pDead[j]; dynLoss[key][j] += totSr[j]; });
      } else if (role.kind === 'zvs') {
        const vNegUse = t === 'llc' ? p.gate : 0;
        const swList = models.map(a => hardSwitchTiming(a[key], 0, 0, role.vOffEnd, role.iOff, rgOnUse, rgOffUse, 0, p.toff, effTJ, lCsiIn, vNegUse));
        const zvsOff = models.map((a, j) => {
          const sw = swList[j]; if (sw.eoff == null) return { pZvs: null, pLin: null, pGate: 0, note: sw.note };
          const pLin = sw.eoff * cycleHz * 1e-6;
          const qInfo = evalOutputCharge(a[key], role.vOffEnd);
          const coTrPf = (qInfo.charge != null && role.vOffEnd > 0) ? qInfo.charge * 1000 / role.vOffEnd : (numOrNull(a[key].coss) || 300);
          const cEq = 2 * coTrPf * 1e-12, tfNs = sw.tIOff ?? sw.toff, tfSec = tfNs * 1e-9;
          const eZvs = Math.min(sw.eoff, (role.iOff ** 2) * (tfSec ** 2) / (24 * cEq) * 1e6);
          const pZvs = eZvs * cycleHz * 1e-6;
          const pGate = sw.qgSync != null ? cycleHz * a[key].gateSpec.vdrv * sw.qgSync * 1e-9 : 0;
          return { pZvs, pLin, pGate, note: show(fKhz) + ' kHz × ' + show(role.iOff) + '² × (' + show(tfNs) + ' ns)² / (24×' + show(2 * coTrPf) + ' pF) + 驱动 ' + show(pGate) + ' W = ' + show(pZvs + pGate) + ' W（线性上界 ' + show(pLin) + ' W）' };
        });
        line(key + ' · 替代算法：ZVS 电容缓冲关断 + ZVS 驱动损耗', zvsOff.map(z => z.pZvs != null ? z.pZvs + z.pGate : null), 'W', '<math display="block"><mrow><mfrac><mrow><mrow><msub><mi>f</mi><mi>s</mi></msub><mo>·</mo><msup><msub><mi>I</mi><mi>off</mi></msub><mn>2</mn></msup></mrow><mo>·</mo><msup><msub><mi>t</mi><mi>f</mi></msub><mn>2</mn></msup></mrow><mrow><mrow><mn>24</mn><mo>·</mo><mn>2</mn></mrow><mo>·</mo><msub><mi>C</mi><mi>otr</mi></msub></mrow></mfrac><mo>+</mo><mrow><mrow><msub><mi>f</mi><mi>s</mi></msub><mo>·</mo><msub><mi>V</mi><mi>drv</mi></msub></mrow><mo>·</mo><msub><mi>Q</mi><mi>gSync</mi></msub></mrow></mrow></math>', tag, 'low');
        rows.at(-1).notes = zvsOff.map(z => z.note);
        models.forEach((_, j) => { dynParts[key][j].sw = zvsOff[j].pZvs ?? 0; dynParts[key][j].gate = zvsOff[j].pGate ?? 0; dynLoss[key][j] += (zvsOff[j].pZvs ?? 0) + (zvsOff[j].pGate ?? 0); });
      } else if (role.kind === 'clamp') {
        line(key + ' · 替代算法：有源钳位 ZVS 复位管', '仅计励磁复位通态损耗', '', '<math display="block"><mrow><msup><msub><mi>I</mi><mi>mrms</mi></msub><mn>2</mn></msup><mo>·</mo><mrow><mi>R_DS</mi><mo>(</mo><msub><mi>T</mi><mi>J</mi></msub><mo>)</mo></mrow></mrow></math>', tag);
      } else {
        line(key + ' · 替代算法：静态／慢启通路管', t === 'load' && k === 1 ? '按启动斜坡线性区耗散评估' : '仅计稳态通态损耗', '', '<math display="block"><mrow><msup><msub><mi>I</mi><mi>rms</mi></msub><mn>2</mn></msup><mo>·</mo><mrow><mi>R_DS</mi><mo>(</mo><msub><mi>T</mi><mi>J</mi></msub><mo>)</mo></mrow></mrow></math>', tag);
      }
    }

    if (t === 'llc') {
      const lmH = (p.lm ?? 280) * 1e-6, iLmPk = v / (8 * lmH * cycleHz), deadNs = p.dead ?? 310.4, qAvail = iLmPk * deadNs;
      const zvsChk = models.map(a => {
        const o1 = evalOutputCharge(a.Q1, v), o2 = evalOutputCharge(a.Q2, v);
        if (o1.charge == null || o2.charge == null) return { txt: null, warn: false, note: '请填写 Qoss 或 Coss' };
        const qNeed = o1.charge + o2.charge, ratio = qAvail / Math.max(1e-6, qNeed);
        const statusTxt = ratio < 1 ? '电荷不足（失 ZVS 风险）' : ratio < 1.15 ? '紧贴临界（裕量 ' + ratio.toFixed(2) + '× 告警）' : '满足 ZVS（' + ratio.toFixed(2) + '×）';
        return { txt: show(qAvail) + ' / ' + show(qNeed) + ' nC（' + statusTxt + '）', warn: ratio < 1.15, note: show(iLmPk) + ' A × ' + show(deadNs) + ' ns / (' + show(o1.charge) + ' + ' + show(o2.charge) + ') nC = ' + ratio.toFixed(2) + '×' };
      });
      line('半桥 ZVS 换流裕量（死区可用电荷 / 两管需求）', zvsChk.map(z => z.txt), '', '<math display="block"><mfrac><mrow><msub><mi>I</mi><mi>LmPk</mi></msub><mo>·</mo><msub><mi>t</mi><mi>dead</mi></msub></mrow><mrow><msub><mi>Q</mi><mi>ossQ1</mi></msub><mo>+</mo><msub><mi>Q</mi><mi>ossQ2</mi></msub></mrow></mfrac></math>', 'sw');
      rows.at(-1).notes = zvsChk.map(z => z.note);
      rows.at(-1).warnFlags = zvsChk.map(z => z.warn);
    }

    const keys = Object.keys(partTags), tags = Object.values(partTags).join(' ');
    const condSum = models.map(() => 0), totalSum = models.map(() => 0), condCount = models.map(() => 0), missing = models.map(() => []);
    for (const key of keys) {
      const vals = [], notes = [];
      for (const [j] of models.entries()) {
        const c = cond[key]?.[j], dyn = dynLoss[key]?.[j] ?? 0;
        if (c != null) { condSum[j] += c; condCount[j]++; } else missing[j].push(key);
        const s = c != null ? c + dyn : null;
        if (s != null) totalSum[j] += s;
        vals.push(s);
        const pt = dynParts[key]?.[j] || {};
        if (c == null) notes.push('通态待补 + 动态 ' + show(dyn) + ' W');
        else if (t === 'load') notes.push(show(c) + ' + ' + show(dyn) + ' = ' + show(s) + ' W');
        else notes.push('通态 ' + show(c) + ' + 交叠 ' + show(pt.sw || 0) + ' + 恢复 ' + show(pt.rr || 0) + ' + 容性 ' + show(pt.coss || 0) + ' + 死区 ' + show(pt.dead || 0) + ' + 驱动 ' + show(pt.gate || 0) + ' = ' + show(s) + ' W');
      }
      line(key + ' · 单管已建模总损耗', vals, 'W', t === 'load' ? '<math display="block"><mrow><msub><mi>P</mi><mi>cond</mi></msub><mo>+</mo><msub><mi>P</mi><mi>add</mi></msub></mrow></math>' : '<math display="block"><mrow><mrow><mrow><mrow><mrow><msub><mi>P</mi><mi>cond</mi></msub><mo>+</mo><msub><mi>P</mi><mi>sw</mi></msub></mrow><mo>+</mo><msub><mi>P</mi><mi>rr</mi></msub></mrow><mo>+</mo><msub><mi>P</mi><mi>coss</mi></msub></mrow><mo>+</mo><msub><mi>P</mi><mi>dead</mi></msub></mrow><mo>+</mo><msub><mi>P</mi><mi>gate</mi></msub></mrow></math>', partTags[key], 'low');
      Object.assign(rows.at(-1), { loss: true, first: key === keys[0], notes });
    }
    line('方案 MOSFET 通态损耗小计', condSum.map((z, j) => condCount[j] ? z : null), 'W', '<math display="block"><munder><mo>∑</mo><mi>i</mi></munder><msub><mi>P</mi><mtext>cond,i</mtext></msub></math>', tags, 'low');
    Object.assign(rows.at(-1), { loss: true, notes: condCount.map(cn => '已计 ' + cn + ' / ' + keys.length + ' 只（TJ=' + show(effTJ) + ' °C）') });
    line('方案 MOSFET 已建模总损耗', totalSum.map((z, j) => missing[j].length ? null : z), 'W', '<math display="block"><mrow><msub><mi>P</mi><mi>condTotal</mi></msub><mo>+</mo><msub><mi>P</mi><mi>dynTotal</mi></msub></mrow></math>', tags, 'low');
    Object.assign(rows.at(-1), { loss: true, total: true, notes: totalSum.map((z, j) => missing[j].length ? '待补位号：' + missing[j].join('、') : show(condSum[j]) + ' + ' + show(z - condSum[j]) + ' = ' + show(z) + ' W') });
    return { rows, status, summary, tips, failed, vthWarn };
  }

  function ripple(value, formula, tags, kind = '预测输出纹波（模型值）') {
    rip = value * 1000;
    line(kind, rip, 'mVpp', formula, tags);
    line('纹波限额余量', limit - rip, 'mV', '<math display="block"><mrow><msub><mi>ΔV</mi><mi>max</mi></msub><mo>−</mo><msub><mi>ΔV</mi><mi>est</mi></msub></mrow></math>', tags);
    status = (rip <= limit ? '模型值在限额内' : '模型值超出限额') + '：' + show(rip) + ' / ' + show(limit) + ' mVpp';
  }

  const baseTags = 'load diode input';
  if (t !== 'load') { line('目标输出功率', po, 'W', '<math display="block"><mrow><msub><mi>V</mi><mi>o</mi></msub><mo>·</mo><msub><mi>I</mi><mi>o</mi></msub></mrow></math>', baseTags); line('理想输入电流' + (t === 'pfc' ? '（RMS，PF=1）' : ''), po / v, 'A', '<math display="block"><mfrac><msub><mi>P</mi><mi>o</mi></msub><msub><mi>V</mi><mi>in</mi></msub></mfrac></math>', 'input path'); }

  if (t === 'load') {
    const rs = models.map(a => [a.Q1.r, a.Q2.r].every(Number.isFinite) ? (a.Q1.r + a.Q2.r) * 0.001 : null), drop = rs.map(r => r == null ? null : i * r), out = drop.map(z => z == null ? null : Math.max(0, v - z));
    need(o <= v, '最低可接受 VOUT 需小于或等于 VIN。');
    setStress(v, 'Q1', 'Q2'); roles.Q1 = { kind: 'static' }; roles.Q2 = { kind: 'static' };
    if (k !== 2) {
      line('两管稳态压降', drop, 'V', '<math display="block"><mrow><msub><mi>I</mi><mi>o</mi></msub><mo>·</mo><mrow><mo>(</mo><mrow><msub><mi>R</mi><mi>1</mi></msub><mo>+</mo><msub><mi>R</mi><mi>2</mi></msub></mrow><mo>)</mo></mrow></mrow></math>', 'path', 'low');
      line('稳态输出电压', out, 'V', '<math display="block"><mrow><mi>max</mi><mo>(</mo><mn>0</mn><mo>,</mo><mrow><msub><mi>V</mi><mi>in</mi></msub><mo>−</mo><mrow><msub><mi>I</mi><mi>o</mi></msub><mo>·</mo><mrow><mo>(</mo><mrow><msub><mi>R</mi><mi>1</mi></msub><mo>+</mo><msub><mi>R</mi><mi>2</mi></msub></mrow><mo>)</mo></mrow></mrow></mrow><mo>)</mo></mrow></math>', 'path load', 'high');
      line('相对最低 VOUT 余量', out.map(z => z == null ? null : z - o), 'V', '<math display="block"><mrow><msub><mi>V</mi><mi>actual</mi></msub><mo>−</mo><msub><mi>V</mi><mi>min</mi></msub></mrow></math>', 'path load', 'high');
      if (k === 0) { copper(i * i, 'Q1'); copper(i * i, 'Q2'); }
      else tips.push('线性斜坡启动请结合启动耗散能量与单管 SOA 核对热安全。');
      if (k === 1) {
        line('电容充电浪涌电流（线性斜坡）', out.map(z => z == null ? null : C * z / (x * 1e-3)), 'A', '<math display="block"><mfrac><mrow><msub><mi>C</mi><mi>o</mi></msub><mo>·</mo><msub><mi>V</mi><mi>actual</mi></msub></mrow><msub><mi>t</mi><mi>r</mi></msub></mfrac></math>', 'path C');
        line('含负载启动电流估算', out.map(z => z == null ? null : i + C * z / (x * 1e-3)), 'A', '<math display="block"><mrow><msub><mi>I</mi><mi>o</mi></msub><mo>+</mo><mfrac><mrow><msub><mi>C</mi><mi>o</mi></msub><mo>·</mo><msub><mi>V</mi><mi>actual</mi></msub></mrow><msub><mi>t</mi><mi>r</mi></msub></mfrac></mrow></math>', 'path C load');
        line('启动期间两管合计耗散能量', out.map(z => z == null ? null : (v - z / 2) * (i + C * z / (x * 0.001)) * x), 'mJ', '<math display="block"><mrow><mrow><mrow><mo>(</mo><mrow><msub><mi>V</mi><mi>in</mi></msub><mo>−</mo><mfrac><msub><mi>V</mi><mi>end</mi></msub><mn>2</mn></mfrac></mrow><mo>)</mo></mrow><mo>·</mo><mrow><mo>(</mo><mrow><msub><mi>I</mi><mi>o</mi></msub><mo>+</mo><mfrac><mrow><msub><mi>C</mi><mi>o</mi></msub><mo>·</mo><msub><mi>V</mi><mi>end</mi></msub></mrow><msub><mi>t</mi><mi>r</mi></msub></mfrac></mrow><mo>)</mo></mrow></mrow><mo>·</mo><msub><mi>t</mi><mi>r</mi></msub></mrow></math>', 'path C load');
      }
      const step = rs.map(r => r == null ? null : r * p.step * 1000);
      line('负载阶跃稳态压差', step, 'mV', '<math display="block"><mrow><mrow><mo>(</mo><mrow><msub><mi>R</mi><mi>1</mi></msub><mo>+</mo><msub><mi>R</mi><mi>2</mi></msub></mrow><mo>)</mo></mrow><mo>·</mo><msub><mi>ΔI</mi><mi>load</mi></msub></mrow></math>', 'path load', 'low');
      status = '按初筛与阶跃结果评估各方案。'; summary = '高侧背靠背通路 · ' + show(i) + ' A';
    } else {
      copper(0, 'Q1'); copper(0, 'Q2');
      line('最长保持时间', C * (v - o) / i * 1000, 'ms', '<math display="block"><mfrac><mrow><msub><mi>C</mi><mi>o</mi></msub><mo>·</mo><mrow><mo>(</mo><mrow><msub><mi>V</mi><mi>in</mi></msub><mo>−</mo><msub><mi>V</mi><mi>min</mi></msub></mrow><mo>)</mo></mrow></mrow><msub><mi>I</mi><mi>o</mi></msub></mfrac></math>', 'C path load');
      ripple(Math.min(v, i * x * 0.001 / C), '<math display="block"><mrow><mi>min</mi><mo>(</mo><msub><mi>V</mi><mi>in</mi></msub><mo>,</mo><mfrac><mrow><msub><mi>I</mi><mi>o</mi></msub><mo>·</mo><msub><mi>t</mi><mi>h</mi></msub></mrow><msub><mi>C</mi><mi>o</mi></msub></mfrac><mo>)</mo></mrow></math>', 'C path load', '关断保持压降');
      summary = '关断保持 ' + show(x) + ' ms';
    }
    return finish();
  }

  if (['buck', 'bq', 'forward'].includes(t)) {
    const up = t === 'bq' && v < o, vi = t === 'forward' ? n * v : v;
    if (t === 'bq') {
      need(v !== o, 'VIN 等于 VOUT 时处于四开关过渡区，请微调输入或输出电压。');
      need(!(k === 1 && up || k === 2 && !up), '所选 Buck/Boost 模式与输入输出电压关系不一致。');
    }
    need(up || vi > o, '降压模式下折算至输出侧的输入电压须高于 VOUT。');
    d = up ? 1 - v / o : o / vi; di = (up ? v : vi - o) * d / (f * L); avg = up ? po / v : i;
    let formD = up ? '<math display="block"><mrow><mn>1</mn><mo>−</mo><mfrac><msub><mi>V</mi><mi>in</mi></msub><msub><mi>V</mi><mi>o</mi></msub></mfrac></mrow></math>' : t === 'forward' ? '<math display="block"><mfrac><msub><mi>V</mi><mi>o</mi></msub><mrow><mi>n</mi><mo>·</mo><msub><mi>V</mi><mi>in</mi></msub></mrow></mfrac></math>' : '<math display="block"><mfrac><msub><mi>V</mi><mi>o</mi></msub><msub><mi>V</mi><mi>in</mi></msub></mfrac></math>';
    const discontinuous = avg < di / 2 && (t === 'bq' || k === 1);
    let off = 1 - d, active = 1;
    if (discontinuous) {
      d = up ? sq(2 * L * f * i * (o - v)) / v : sq(2 * L * f * i * o / (vi * (vi - o)));
      di = (up ? v : vi - o) * d / (L * f); off = up ? v * d / (o - v) : (vi - o) * d / o;
      active = d + off; imax = di; imin = 0;
    } else { imax = avg + di / 2; imin = avg - di / 2; }
    line('占空比 · ' + (up ? 'Boost' : 'Buck 等效') + (discontinuous ? ' / DCM' : ' / CCM'), 100 * d, '%', formD, 'hi lo pass ret L pri rect clamp free');
    line('电感峰峰纹波', di, 'App', up ? '<math display="block"><mfrac><mrow><msub><mi>V</mi><mi>in</mi></msub><mo>·</mo><mi>D</mi></mrow><mrow><mi>L</mi><mo>·</mo><msub><mi>f</mi><mi>s</mi></msub></mrow></mfrac></math>' : '<math display="block"><mfrac><mrow><mrow><mo>(</mo><mrow><msub><mi>V</mi><mi>eq</mi></msub><mo>−</mo><msub><mi>V</mi><mi>o</mi></msub></mrow><mo>)</mo></mrow><mo>·</mo><mi>D</mi></mrow><mrow><mi>L</mi><mo>·</mo><msub><mi>f</mi><mi>s</mi></msub></mrow></mfrac></math>', 'L hi lo');
    line('电感峰值电流', imax, 'A', discontinuous ? '<math display="block"><msub><mi>ΔI</mi><mi>L</mi></msub></math>' : '<math display="block"><mrow><msub><mi>I</mi><mi>avg</mi></msub><mo>+</mo><mfrac><msub><mi>ΔI</mi><mi>L</mi></msub><mn>2</mn></mfrac></mrow></math>', 'L hi lo pass ret pri rect');
    line('电感谷值电流', imin, 'A', discontinuous ? '<math display="block"><mn>0</mn></math>' : '<math display="block"><mrow><msub><mi>I</mi><mi>avg</mi></msub><mo>−</mo><mfrac><msub><mi>ΔI</mi><mi>L</mi></msub><mn>2</mn></mfrac></mrow></math>', 'L');
    if (up) { const end = discontinuous ? 0 : imin; capRipple = end >= i ? i * d / (f * C) : (imax - i) ** 2 * off / (2 * di * f * C); iripple = imax; }
    else { capRipple = discontinuous ? (imax - i) ** 2 * active / (2 * imax * f * C) : di / (8 * f * C); iripple = di; }
    ripple(capRipple + E * iripple, '<math display="block"><mrow><msub><mi>ΔV</mi><mi>C</mi></msub><mo>+</mo><mrow><msub><mi>ΔI</mi><mi>C</mi></msub><mo>·</mo><msub><mi>R</mi><mi>ESR</mi></msub></mrow></mrow></math>', 'L C pass ret load');
    const ms = discontinuous ? imax * imax / 3 : avg * avg + di * di / 12;
    if (t === 'forward') {
      const vClamp = v / (1 - d), vResetSec = n * v * d / (1 - d), vFreeSec = n * v;
      setStress(vResetSec, 'Q1'); setStress(vFreeSec, 'Q2', 'Q3'); setStress(vClamp, 'Q4', 'Q5', 'Q6');
      const imPp = v * d / (153e-6 * f), imRmsOff = sq((1 - d) * imPp * imPp / 12);
      const iPriSq = d * (n * n * (discontinuous ? imax ** 2 / 3 : i * i + di * di / 12) + imPp * imPp / 12);
      copper(d * ms, 'Q1'); copper(off * ms / 4, 'Q2'); copper(off * ms / 4, 'Q3');
      copper(iPriSq / 4, 'Q4'); copper(iPriSq / 4, 'Q5'); copper(imRmsOff * imRmsOff, 'Q6');
      roles.Q1 = { kind: 'forward_sr', vOnStart: vResetSec, iOn: Math.max(0, imin), iOff: imax };
      roles.Q2 = { kind: 'sync', iVal: Math.max(0, imin) / 2, iPk: imax / 2, syncDuty: off, vCossSync: vFreeSec };
      roles.Q3 = { kind: 'sync', iVal: Math.max(0, imin) / 2, iPk: imax / 2, syncDuty: off, vCossSync: vFreeSec };
      roles.Q4 = { kind: 'hard', zvsOn: true, vOnStart: vClamp, vOffEnd: vClamp, vCoss: vClamp, iOn: Math.max(0, n * imin - imPp / 2) / 2, iOff: (n * imax + imPp / 2) / 2 };
      roles.Q5 = { kind: 'hard', zvsOn: true, vOnStart: vClamp, vOffEnd: vClamp, vCoss: vClamp, iOn: Math.max(0, n * imin - imPp / 2) / 2, iOff: (n * imax + imPp / 2) / 2 };
      roles.Q6 = { kind: 'clamp' };
    } else if (t === 'bq') {
      const vInSide = k === 3 ? o : v, vSysSide = k === 3 ? v : o;
      setStress(vInSide, 'Q1', 'Q2', 'Q5', 'Q6'); setStress(vSysSide, 'Q3', 'Q4', 'Q7');
      let weights = up ? [active, 0, d, off] : [d, off, 0, active];
      if (k === 3) weights = [weights[3], weights[2], weights[1], weights[0]];
      weights.forEach((w, j) => copper(ms * w, 'Q' + (j + 1)));
      const actKey = up ? (k === 3 ? 'Q2' : 'Q3') : (k === 3 ? 'Q4' : 'Q1'), syncKey = ({ Q1: 'Q2', Q2: 'Q1', Q3: 'Q4', Q4: 'Q3' })[actKey];
      const vSw = up ? o : v;
      for (const q of ['Q1', 'Q2', 'Q3', 'Q4', 'Q5', 'Q6', 'Q7']) roles[q] = { kind: 'static' };
      roles[actKey] = { kind: 'hard', vOnStart: vSw, vOffEnd: vSw, vCoss: vSw, iOn: Math.max(0, imin), iOff: imax, syncKey, cossMult: discontinuous ? 0 : 1 };
      roles[syncKey] = { kind: 'sync', iVal: Math.max(0, imin), iPk: imax, syncDuty: off };
      const adapter = k === 3 ? i : po / v;
      copper(adapter ** 2, 'Q5'); copper(adapter ** 2, 'Q6'); copper(k === 3 ? (po / v) ** 2 : 0, 'Q7');
    } else {
      setStress(v, 'Q1', 'Q2'); copper(ms * d, 'Q1'); copper(ms * off, 'Q2');
      roles.Q1 = { kind: 'hard', vOnStart: v, vOffEnd: v, vCoss: v, iOn: Math.max(0, imin), iOff: imax, syncKey: 'Q2', cossMult: discontinuous ? 0 : 1 };
      roles.Q2 = { kind: 'sync', iVal: Math.max(0, imin), iPk: imax, syncDuty: off };
    }
    summary = (up ? 'Boost' : '降压') + ' · D=' + show(100 * d) + '% · Ipk=' + show(imax) + ' A';
  } else if (t === 'fly') {
    d = n * o / (v + n * o); di = v * d / (L * f); avg = i / (n * (1 - d)); const dc = avg < di / 2;
    need(!(k === 1 && dc || k === 2 && !dc), '当前工作点与所选 CCM/DCM 模式不符。');
    let off = 1 - d;
    if (dc) { d = sq(2 * L * f * po) / v; di = v * d / (L * f); off = v * d / (n * o); imax = di; imin = 0; } else { imax = avg + di / 2; imin = avg - di / 2; }
    const vFlat = v + n * o;
    line('占空比 · ' + (dc ? 'DCM' : 'CCM'), 100 * d, '%', dc ? '<math display="block"><mfrac><msqrt><mrow><mrow><mrow><mn>2</mn><mo>·</mo><msub><mi>L</mi><mi>p</mi></msub></mrow><mo>·</mo><msub><mi>f</mi><mi>s</mi></msub></mrow><mo>·</mo><msub><mi>P</mi><mi>o</mi></msub></mrow></msqrt><msub><mi>V</mi><mi>in</mi></msub></mfrac></math>' : '<math display="block"><mfrac><mrow><mi>n</mi><mo>·</mo><msub><mi>V</mi><mi>o</mi></msub></mrow><mrow><msub><mi>V</mi><mi>in</mi></msub><mo>+</mo><mrow><mi>n</mi><mo>·</mo><msub><mi>V</mi><mi>o</mi></msub></mrow></mrow></mfrac></math>', 'pri T');
    line('原边峰值电流', imax, 'A', dc ? '<math display="block"><msub><mi>ΔI</mi><mi>p</mi></msub></math>' : '<math display="block"><mrow><msub><mi>I</mi><mi>on</mi></msub><mo>+</mo><mfrac><msub><mi>ΔI</mi><mi>p</mi></msub><mn>2</mn></mfrac></mrow></math>', 'pri T');
    line('关断反射平台电压', vFlat, 'V', '<math display="block"><mrow><msub><mi>V</mi><mi>in</mi></msub><mo>+</mo><mrow><mi>n</mi><mo>·</mo><msub><mi>V</mi><mi>o</mi></msub></mrow></mrow></math>', 'pri T diode');
    setStress(vFlat, 'Q1'); copper(d * (dc ? imax * imax / 3 : avg * avg + di * di / 12), 'Q1');
    const vOnFly = dc ? v : vFlat;
    roles.Q1 = { kind: 'hard', vOnStart: vOnFly, vOffEnd: vFlat, vCoss: vOnFly, iOn: imin, iOff: imax, cossMult: 1 };
    capRipple = n * imin >= i ? i * d / (f * C) : (n * imax - i) ** 2 * off / (2 * n * di * f * C);
    ripple(capRipple + E * n * imax, '<math display="block"><mrow><msub><mi>ΔV</mi><mi>C</mi></msub><mo>+</mo><mrow><mrow><msub><mi>R</mi><mi>ESR</mi></msub><mo>·</mo><mi>n</mi></mrow><mo>·</mo><msub><mi>I</mi><mi>ppk</mi></msub></mrow></mrow></math>', 'C diode'); summary = (dc ? 'DCM' : 'CCM') + ' · D=' + show(d * 100) + '%';
  } else if (t === 'pfc') {
    const pk = v * sq(2); need(o > pk, 'Boost PFC 母线电压须高于交流输入峰值。');
    const hz = k ? 50 : 60; d = 1 - pk / o; di = pk * d / (L * f);
    line('线电压峰顶每相占空比', 100 * d, '%', '<math display="block"><mrow><mn>1</mn><mo>−</mo><mfrac><mrow><msqrt><mn>2</mn></msqrt><mo>·</mo><msub><mi>V</mi><mi>ac</mi></msub></mrow><msub><mi>V</mi><mi>bus</mi></msub></mfrac></mrow></math>', 'sw L diode');
    line('每相高频电流纹波', di, 'App', '<math display="block"><mfrac><mrow><msub><mi>V</mi><mi>pk</mi></msub><mo>·</mo><mi>D</mi></mrow><mrow><mi>L</mi><mo>·</mo><msub><mi>f</mi><mi>s</mi></msub></mrow></mfrac></math>', 'sw L');
    setStress(o, 'Q1', 'Q2'); ripple(po / (2 * Math.PI * hz * C * o), '<math display="block"><mfrac><msub><mi>P</mi><mi>o</mi></msub><mrow><mrow><mrow><mrow><mn>2</mn><mo>·</mo><mi>π</mi></mrow><mo>·</mo><msub><mi>f</mi><mi>line</mi></msub></mrow><mo>·</mo><msub><mi>C</mi><mi>bus</mi></msub></mrow><mo>·</mo><msub><mi>V</mi><mi>bus</mi></msub></mrow></mfrac></math>', 'C input');
    let phaseMs = 0, onAvg = 0, offAvg = 0, ccmCnt = 0; const N = 240, bins = [];
    for (let h = 0; h < N; h++) {
      const u = pk * Math.sin(Math.PI * (h + 0.5) / N), il = po * u / (2 * v * v), d0 = 1 - u / o;
      let duty = d0, delta = u * duty / (L * f), val = il - delta / 2, peak = il + delta / 2, isCcm = true;
      if (val < 0) { duty = Math.sqrt(2 * il * L * f * d0 / u); val = 0; peak = u * duty / (L * f); isCcm = false; } else ccmCnt++;
      phaseMs += duty * (val * val + val * peak + peak * peak) / (3 * N); onAvg += val / N; offAvg += peak / N;
      bins.push({ ccm: isCcm, vOn: isCcm ? o : Math.max(0, 2 * u - o), iOn: val, iOff: peak });
    }
    line('半工频 CCM 占比', 100 * ccmCnt / N, '%', '<math display="block"><mfrac><msub><mi>N</mi><mi>CCM</mi></msub><msub><mi>N</mi><mi>total</mi></msub></mfrac></math>', 'sw L');
    for (const key of ['Q1', 'Q2']) { copper(phaseMs, key); roles[key] = { kind: 'hard', vOnStart: o, vOffEnd: o, vCoss: o, iOn: onAvg, iOff: offAvg, pfcBins: bins }; }
    summary = '母线 ' + show(o) + ' V · CCM ' + show(100 * ccmCnt / N) + '%';
  } else if (t === 'llc') {
    const fr = 1 / (2 * Math.PI * sq(L * x * 1e-9)), op = k ? fr : f; cycleHz = op;
    const lmH = (p.lm ?? 280) * 1e-6, nEff = p.nLlc ?? 16.5;
    const iLmPk = v / (8 * lmH * op);
    const iSecPriRms = (Math.PI / (2 * sq(2))) * i / nEff, iLmRms = iLmPk / sq(3), iHalfBridgeRms = sq((iSecPriRms ** 2 + iLmRms ** 2) / 2);
    const usedIrms = p.irms != null ? p.irms : iHalfBridgeRms;
    setStress(v, 'Q1', 'Q2');
    for (const key of ['Q1', 'Q2']) { copper(usedIrms ** 2, key); roles[key] = { kind: 'zvs', vOffEnd: v, iOff: iLmPk }; }
    line('串联谐振频率', fr / 1000, 'kHz', '<math display="block"><mfrac><mn>1</mn><mrow><mrow><mn>2</mn><mo>·</mo><mi>π</mi></mrow><mo>·</mo><msqrt><mrow><msub><mi>L</mi><mi>r</mi></msub><mo>·</mo><msub><mi>C</mi><mi>r</mi></msub></mrow></msqrt></mrow></mfrac></math>', 'L C T');
    line('工作频率 / 串联谐振频率', op / fr, '倍', '<math display="block"><mfrac><msub><mi>f</mi><mi>s</mi></msub><msub><mi>f</mi><mi>r</mi></msub></mfrac></math>', 'sw L C');
    line('单管原边全周期有效值', usedIrms, 'Arms', p.irms != null ? '<math display="block"><msub><mi>I</mi><mi>rms,in</mi></msub></math>' : '<math display="block"><msqrt><mfrac><mrow><msup><msub><mi>I</mi><mi>Lm,rms</mi></msub><mn>2</mn></msup><mo>+</mo><msup><msub><mi>I</mi><mi>sec,pri</mi></msub><mn>2</mn></msup></mrow><mn>2</mn></mfrac></msqrt></math>', 'sw L C');
    ripple(i / (2 * op * C), '<math display="block"><mfrac><msub><mi>I</mi><mi>o</mi></msub><mrow><mrow><mn>2</mn><mo>·</mo><msub><mi>f</mi><mi>s</mi></msub></mrow><mo>·</mo><msub><mi>C</mi><mi>o</mi></msub></mrow></mfrac></math>', 'diode load', '半周期输出电容充放电纹波上界');
    summary = show(op / 1000) + ' kHz · 目标 ' + show(po) + ' W';
  }
  return finish();
}

function defaultPlanFor(t) {
  const obj = {};
  for (const [key, , , sampleKey] of SLOTS[t]) obj[key] = { ...SAMPLE_DEVS[sampleKey] };
  return obj;
}


const TOPO_LABELS = { buck: '同步 Buck', bq: 'NVDC Buck-Boost', fly: '反激', forward: '有源钳位正激', pfc: '交错 PFC', llc: '半桥 LLC', load: 'Load Switch' };
function presetTotalLabel(item) {
  const ps = item?.lossSnapshot?.planSummaries;
  if (!Array.isArray(ps) || !ps.length) return '';
  return ps.map((x, idx) => x.screenFailed ? '方案' + (idx + 1) + ':拦截' : x.totalLossW != null ? '方案' + (idx + 1) + ':' + show(x.totalLossW) + 'W' : '').filter(Boolean).join(' / ');
}
function buildLossSnapshot(t, calc, plans, enabled) {
  const { res, effTJ, tempMode } = calc;
  const condRow = res.rows.find(r => r.label === '方案 MOSFET 通态损耗小计');
  const totRow = res.rows.find(r => r.total);
  const perFetRows = res.rows.filter(r => r.label.includes('· 单管已建模总损耗'));
  const planSummaries = plans.map((pl, j) => {
    const perFet = {};
    for (const r of perFetRows) {
      const slotKey = r.label.split(' ')[0];
      const v = Array.isArray(r.val) ? r.val[j] : r.val;
      perFet[slotKey] = typeof v === 'number' && Number.isFinite(v) ? Number(v.toPrecision(6)) : null;
    }
    const cVal = condRow ? (Array.isArray(condRow.val) ? condRow.val[j] : condRow.val) : null;
    const tVal = totRow ? (Array.isArray(totRow.val) ? totRow.val[j] : totRow.val) : null;
    return {
      plan: '方案 ' + (j + 1),
      enabled: enabled[j] !== false,
      deviceNames: Object.fromEntries(SLOTS[t].map(([sk]) => [sk, pl[sk]?.name || '未命名'])),
      screenFailed: !!res.failed[j],
      vthWarn: !!res.vthWarn[j],
      conductionLossW: typeof cVal === 'number' && Number.isFinite(cVal) ? Number(cVal.toPrecision(6)) : null,
      totalLossW: typeof tVal === 'number' && Number.isFinite(tVal) ? Number(tVal.toPrecision(6)) : null,
      perFetLossW: perFet,
    };
  });
  const rows = res.rows.map(r => ({
    label: r.label,
    unit: r.unit || '',
    isLoss: !!r.loss,
    isTotal: !!r.total,
    values: Array.isArray(r.val) ? r.val.map(v => typeof v === 'number' && Number.isFinite(v) ? Number(v.toPrecision(6)) : v) : [typeof r.val === 'number' && Number.isFinite(r.val) ? Number(r.val.toPrecision(6)) : r.val],
    notes: Array.isArray(r.notes) ? [...r.notes] : null,
  }));
  return { effectiveTJ: effTJ, tempMode, summary: res.summary, status: res.status, planSummaries, rows };
}


window.LOSS_ENGINE = { PKG_PRESETS, CONFIGS, SAMPLE_DEVS, SLOTS, DEV_FIELDS, TOPO_LABELS, show, numOrNull, evalTempFactor, evalOnResistance, evalOutputCharge, evalQrrNet, evalGateCharge, slotGateSpec, hardSwitchTiming, compute, defaultPlanFor, presetTotalLabel, buildLossSnapshot };
