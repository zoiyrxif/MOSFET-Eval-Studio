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
(() => {
  if (window.__MOSFET_BRAND_LOADED__) return;
  window.__MOSFET_BRAND_LOADED__ = true;

  const VERSION = 'V1.11';
  const RELEASE_DATE = '2026-12-26';

  const CHANGELOG_ITEMS = [
    {
      ver: 'V1.11',
      date: '2026-12-26',
      title: '版本更新',
      items: [
        'Minor fixes.',
      ],
    },
    {
      ver: 'V1.1',
      date: '2026-12-25',
      title: '版本更新',
      items: [
        '版面调整，错误修复。',
      ],
    },
  ];

  function injectStyles() {
    if (document.getElementById('mosfet-brand-style')) return;
    const st = document.createElement('style');
    st.id = 'mosfet-brand-style';
    st.textContent =
      '.ver-pill{display:inline-flex;align-items:center;gap:5px;padding:5px 11px;border-radius:999px;background:rgba(122,240,212,.16);color:#d9fff5;border:1px solid rgba(154,211,200,.52);font:700 12.5px/1.2 system-ui,"Microsoft YaHei",sans-serif;cursor:pointer;transition:background .15s,transform .12s}' +
      '.ver-pill:hover{background:rgba(122,240,212,.28);transform:translateY(-1px)}' +
      '.studio-footer{margin:28px auto 0;padding:18px clamp(14px,2.5vw,36px) 24px;background:#0e3337;color:#cfe6e2;border-top:3px solid #268279;font:12.5px/1.65 system-ui,"Microsoft YaHei",sans-serif}' +
      '.studio-footer-inner{max-width:1360px;margin:0 auto}' +
      '.studio-footer-top{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px;padding-bottom:10px;margin-bottom:10px;border-bottom:1px solid rgba(199,236,228,.2)}' +
      '.studio-footer-title{font-size:13.5px;font-weight:700;color:#fff;display:flex;align-items:center;gap:8px;flex-wrap:wrap}' +
      '.studio-footer a{color:#86f0d8;text-decoration:none;border-bottom:1px dotted rgba(134,240,216,.45)}' +
      '.studio-footer a:hover{color:#fff;border-bottom-color:#fff}' +
      '.studio-footer p{margin:4px 0;color:#c3deda}' +
      '.studio-footer strong{color:#eaf8f5}' +
      '.changelog-backdrop{position:fixed;inset:0;z-index:10000;background:rgba(8,28,31,.62);backdrop-filter:blur(3px);display:none;align-items:center;justify-content:center;padding:18px}' +
      '.changelog-backdrop.open{display:flex}' +
      '.changelog-dialog{background:#fff;color:#183238;width:min(760px,100%);max-height:84vh;border-radius:12px;border:1px solid #bcd4cf;box-shadow:0 18px 46px rgba(8,28,31,.32);display:flex;flex-direction:column;overflow:hidden}' +
      '.changelog-head{background:#103c40;color:#fff;padding:14px 18px;display:flex;align-items:center;justify-content:space-between;gap:10px}' +
      '.changelog-head h3{margin:0;font-size:17px;color:#fff}' +
      '.changelog-close{background:rgba(255,255,255,.15);color:#fff;border:1px solid rgba(255,255,255,.35);border-radius:6px;padding:4px 10px;cursor:pointer;font-weight:700}' +
      '.changelog-close:hover{background:rgba(255,255,255,.28)}' +
      '.changelog-body{padding:16px 20px 20px;overflow-y:auto;font:13.5px/1.65 system-ui,"Microsoft YaHei",sans-serif}' +
      '.changelog-ver{display:flex;align-items:center;gap:10px;margin-bottom:8px}' +
      '.changelog-tag{display:inline-block;padding:2px 9px;border-radius:999px;background:#13766e;color:#fff;font-weight:800;font-size:12.5px}' +
      '.changelog-date{font-size:12.5px;color:#516d70}' +
      '.changelog-body ul{margin:6px 0 0;padding-left:20px}' +
      '.changelog-body li{margin:6px 0}' +
      '@media print{.ver-pill,.changelog-backdrop{display:none!important}}';
    document.head.append(st);
  }

  function buildModal() {
    let bd = document.getElementById('mosfet-changelog-modal');
    if (bd) return bd;
    bd = document.createElement('div');
    bd.id = 'mosfet-changelog-modal';
    bd.className = 'changelog-backdrop';
    bd.setAttribute('role', 'dialog');
    bd.setAttribute('aria-modal', 'true');
    bd.setAttribute('aria-labelledby', 'changelog-title');

    const sections = CHANGELOG_ITEMS.map(entry =>
      '<div class="changelog-ver"><span class="changelog-tag">' + entry.ver + '</span>' +
      '<strong>' + entry.title + '</strong>' +
      '<span class="changelog-date">' + entry.date + '</span></div>' +
      '<ul>' + entry.items.map(it => '<li>' + it + '</li>').join('') + '</ul>'
    ).join('');

    bd.innerHTML =
      '<div class="changelog-dialog">' +
        '<div class="changelog-head">' +
          '<h3 id="changelog-title">MOSFET Eval Studio 更新日志 · ' + VERSION + '</h3>' +
          '<button type="button" class="changelog-close" id="changelog-close-btn">关闭</button>' +
        '</div>' +
        '<div class="changelog-body">' +
          sections +
          '<p style="margin-top:14px;padding-top:10px;border-top:1px solid #dce8e5;font-size:12.5px;color:#4a676b">' +
            '© 2026 Aaron Fang · GitHub：<a href="https://github.com/zoiyrxif/" target="_blank" rel="noopener">https://github.com/zoiyrxif/</a>' +
          '</p>' +
        '</div>' +
      '</div>';

    bd.addEventListener('click', ev => { if (ev.target === bd) closeModal(); });
    bd.querySelector('#changelog-close-btn').onclick = closeModal;
    document.addEventListener('keydown', ev => { if (ev.key === 'Escape' && bd.classList.contains('open')) closeModal(); });
    document.body.append(bd);
    return bd;
  }

  function openModal() {
    const bd = buildModal();
    bd.classList.add('open');
  }
  function closeModal() {
    const bd = document.getElementById('mosfet-changelog-modal');
    if (bd) bd.classList.remove('open');
  }

  function mountVersionPill() {
    if (document.getElementById('studio-version-btn')) return;
    const navHost = document.querySelector('header .step-nav, .topbar .step-nav');
    if (!navHost) return;
    const btn = document.createElement('button');
    btn.id = 'studio-version-btn';
    btn.type = 'button';
    btn.className = 'ver-pill';
    btn.title = '点击查看版本更新日志';
    btn.textContent = '🏷 ' + VERSION + ' · 更新日志';
    btn.onclick = openModal;
    const langBtn = document.getElementById('lang-toggle-btn');
    if (langBtn && langBtn.parentElement === navHost) navHost.insertBefore(btn, langBtn);
    else navHost.append(btn);
  }

  function mountFooter() {
    if (document.getElementById('studio-copyright-footer')) return;
    const ft = document.createElement('footer');
    ft.id = 'studio-copyright-footer';
    ft.className = 'studio-footer';
    ft.innerHTML =
      '<div class="studio-footer-inner">' +
        '<div class="studio-footer-top">' +
          '<div class="studio-footer-title">' +
            '<span>版权与开源声明 · MOSFET Eval Studio ' + VERSION + '</span>' +
            '<button type="button" class="ver-pill" id="footer-changelog-btn">🏷 ' + VERSION + ' · 查看更新日志</button>' +
          '</div>' +
          '<div>作者 GitHub：<a href="https://github.com/zoiyrxif/" target="_blank" rel="noopener">https://github.com/zoiyrxif/</a></div>' +
        '</div>' +
        '<p><strong>著作权与开源许可：</strong>© 2026 Aaron Fang。本工具由 Aaron Fang 发起、编著及开发，依据 GNU General Public License v3.0（GPL-3.0）开源发布（详见根目录 LICENSE 文件）。</p>' +
        '<p><strong>上游集成与设计思路致谢：</strong>第三阶段时域仿真集成调用未修改的 ' +
          '<a href="https://github.com/geckocircuits/GeckoCIRCUITS" target="_blank" rel="noopener">GeckoCIRCUITS</a>（GPL-3.0）；' +
          '工作流架构与损耗评估思路参考并致谢 ' +
          '<a href="https://github.com/fl4p/fetlib" target="_blank" rel="noopener">fetlib</a> 与 ' +
          '<a href="https://github.com/upb-lea/transistordatabase" target="_blank" rel="noopener">transistordatabase</a>（GPL-3.0，未复制该两项目源码）。' +
          '各上游项目的版权归其原作者及贡献者所有。</p>' +
        '<p><strong>商标与工程免责声明：</strong>解析涉及的半导体厂商名称、器件型号与规格书原文版权均归对应原厂所有（本仓库不分发原厂规格书 PDF）。本工具输出的曲线数字化数据、损耗解析结果与时域仿真波形仅作工程选型与趋势评估参考，不替代原厂正式规格书及硬件实测验证，按“现状（AS-IS）”提供，不作任何明示或默示担保。</p>' +
      '</div>';
    document.body.append(ft);
    ft.querySelector('#footer-changelog-btn').onclick = openModal;
  }

  function boot() {
    injectStyles();
    mountVersionPill();
    mountFooter();
    buildModal();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();

  window.__MOSFET_STUDIO_VERSION__ = VERSION;
  window.__OPEN_CHANGELOG__ = openModal;
})();
