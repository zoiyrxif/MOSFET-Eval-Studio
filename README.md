# MOSFET Eval Studio (V1.11)

[![Version](https://img.shields.io/badge/Version-V1.11-0f6c68.svg)](CHANGELOG.md)
[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg)](LICENSE-MITNC)
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20Python%203.9--3.14%20%7C%20JDK%2017%2B-teal.svg)](#环境要求与快速启动)

> **功率 MOSFET 三阶段选型、损耗解析与电路仿真模块化 Web 工作台**  
> **A Modular Three-Stage Web Workbench for Power MOSFET Datasheet Digitization, Multi-Topology Loss Modeling, and GeckoCIRCUITS Time-Domain Verification**
>
> **[界面预览 / Screenshots](#界面预览) · [中文说明](#中文说明) · [English Overview](#english-overview) · [更新日志 / Changelog](CHANGELOG.md) · [详细架构文档](工作流完整功能与架构说明.md)**

---

<a id="界面预览"></a>
## 界面预览 / UI Showcase

### 1. 工作台首页 · 批量 PDF 识别与环境检测 / Workbench Home & Batch PDF Parsing
> 深青渐变工程工作台，支持三阶段模块勾选、多条 PDF 直链批量输入与多文件拖拽上传（自动识别厂商、型号与全曲线族，含供应商 `i` 清单直达官网产品页）、本地 Python/依赖/JDK 一键检测与历史管理。

![工作台首页](docs/screenshots/01_home_workbench.png)

### 2. 第一阶段 · 规格书曲线数字化与交互对比 / Stage 1: Curve Digitization & Comparator
> 自动数字化 `Id–Vgs`、`C–V`、`Qg`、`Id–Vds`、`RDS(on)`、`Zth`、`VFSD` 曲线族，内置温漂差 `IdT–Id`、`Crss/Ciss`、`Coss(er)`、`Coss(tr)` 派生计算、可拖动截线读数与 1% 加密 CSV 导出。

![第一阶段交互式曲线对比](docs/screenshots/02_stage1_curves.png)

### 3. 第一阶段 · 固定高度 SOA 逐线读数与 4 列逐图核对 / Stage 1: Fixed-Height SOA Reader & Visual Verification
> 左固定高度原图 + 右对数插值读数双栏布局（自动叠加竖直截线与编号标点），下方附 4 列逐图核对画廊，支持一键隐藏/显示识别点与分曲线 CSV 导出。

![第一阶段 SOA 与逐图核对](docs/screenshots/03_stage1_soa_gallery.png)

### 4. 第二阶段 · 七拓扑电路损耗计算模型 / Stage 2: 7-Topology Analytical Loss Model
> 交互式 SVG 原理图（点击元件高亮对应损耗行）、工作点表单、BV/VGS 主筛与 Vth 次筛、结温缩放与 `Lcsi` 负反馈时序计算，计算数值下方直接展示对应公式并支持全拓扑统一 JSON 预设库。

![第二阶段七拓扑损耗计算](docs/screenshots/04_stage2_loss_model.png)

### 5. 第三阶段 · GeckoCIRCUITS 1.0 实时仿真与 7 拓扑校核基准 / Stage 3: Live GeckoCIRCUITS MNA & Benchmarks
> 顶部嵌入实时参数化 GeckoCIRCUITS MNA 执行台（支持承接阶段二工况与统一预设导入），下方保留 7 拓扑校核汇总表与 22 张离线参考波形卡片。

![第三阶段 Gecko 仿真控制台与校核汇总](docs/screenshots/05_stage3_gecko_sim.png)

![第三阶段同步 Buck 与 NVDC Gecko 时域波形](docs/screenshots/06_stage3_waveforms.png)

---

<a id="中文说明"></a>
## 中文说明

### 1. 项目简介

`MOSFET Eval Studio` 是一套面向功率半导体选型与电源应用评估的本地模块化 Web 工作台（非单文件 all-in-one 网页，支持全站中英文一键切换），完整串联三个独立又可无缝联动的工程阶段：

1. **阶段一 · 规格书自动爬取与曲线数字化（`stage1_result.html`）**
   - 输入厂商名称与器件型号，自动抓取官方规格书 PDF（内置 12 家厂商官网直链/型号页/开放接口解析，同时支持 PDF 直链与本地上传兜底）。
   - 自动提取 18 列关键电参（严谨下角标命名 `RDS(on)_typ/max`、`VGS(th)_typ`、`Qg_typ`、`Qgd_typ`、`Qrr_typ` 等）、最大额定值与 `PD` 连续电流反推、表图偏差核对（超 ±10% 标红）。
   - 自动数字化矢量与光栅曲线族（`Id–Vgs`、`C–V`、`Qg`、`Id–Vds`、`RDS(on)`、`Zth`、`VFSD`、`SOA`），提供交互式曲线对比（含 `IdT–Id` 温漂差、`Crss/Ciss`、`Coss(er)`、`Coss(tr)`、可拖动截线与 1% 加密 CSV 导出）、固定高度 SOA 逐线对数读数器与 4 列逐图核对画廊。
2. **阶段二 · 七拓扑电路损耗计算模型（`stage2_loss.html`）**
   - 覆盖 **同步 Buck、NVDC 四开关 Buck-Boost、非同步反激 Flyback、有源钳位正激 Forward、两相交错 Boost PFC（240 段半工频积分）、半桥串联谐振 LLC（含 ZVS 电荷裕量预警）与背靠背 Load Switch（含热插拔启动）** 共 7 种主流拓扑。
   - 内置 `BV` / 真实 `VGS` 主筛与 `Vth` 次筛、工作结温 `TJ`（或 `TA + 10 °C` 评估结温）统一温漂缩放、封装共源电感 `Lcsi` 负反馈单一换流斜率 `di/dt` 交叠损耗、同压 `Qoss` 剥离少子电荷 + Eberle 反向恢复损耗以及 `EOSS`/`Qoss` 输出电容损耗估算。
   - 支持从阶段一一键带入电参，也支持纯手动输入；所有 7 拓扑工况、器件与计算损耗快照可统一保存为单个跨拓扑 JSON 预设方案库，随时导入切换与导出。
3. **阶段三 · GeckoCIRCUITS 1.0 时域电路级仿真（`stage3_gecko.html`）**
   - 顶部嵌入实时参数化 **GeckoCIRCUITS 1.0** MNA 求解台（可承接阶段二工况、导入预设 JSON 或手动配置），实时输出收敛指标、多通道 SVG 时域波形（含 85 Vac 交错 PFC 120 Hz 母线纹波与 LLC 频点搜索 / ZVS 判别）及原始 CSV。
   - 下方保留 7 拓扑已验证校核汇总表与 22 张参考基准波形 SVG，支持离线对照查看。

---

### 2. 系统架构

```mermaid
flowchart LR
    A["首页 index.html\n环境检测 / 自动爬取 / 历史管理"] -->|"POST /api/stage1/run"| B["阶段一后台\ncrawler + spec_parser + auto_extract"]
    B -->|"生成独立结果页"| C["stage1_result.html\n电参筛选 / 曲线对比 / SOA / 逐图核对"]
    C -->|"带入电参 ?run=..."| D["阶段二 stage2_loss.html\n7 拓扑物理损耗引擎 + 单 JSON 预设库"]
    C -->|"带入 RDS(on)"| E["阶段三 stage3_gecko.html\nGeckoCIRCUITS 1.0 Java MNA 实时仿真"]
    D -->|"移交工况 sessionStorage"| E
```

---

### 3. 环境要求与快速启动

#### 方式 A：Windows 一键自动配置（推荐，国内开源镜像加速，无需管理员权限）
1. 克隆或下载解压本仓库后，直接双击根目录 **`一键配置运行环境.bat`**。
   - 自动检测本机 Python 3.9–3.14（若无则从华为云 / 淘宝 NPMMirror 镜像静默安装 Python 3.11.9）；
   - 自动测速并切换国内 PyPI 镜像（华为云 / 腾讯云 / 阿里云 / 清华大学 TUNA），创建独立 `.venv` 并安装全部必需依赖；
   - 检测阶段三所需 Java JDK（若缺失则从清华大学 TUNA / 华为云镜像解压便携版 OpenJDK 21 至 `tools\jdk\`）；
   - 检测阶段三所需 `GeckoCIRCUITS.jar`（仓库不内置第三方二进制 JAR，自动从 [GeckoCIRCUITS 官方 Release v2.02](https://github.com/geckocircuits/GeckoCIRCUITS/releases/tag/v2.02) 下载并提取核心 JAR 至 `engine/java/GeckoCIRCUITS.jar`）；
   - 自动注册用户态 `mosfet-studio://` 协议并完成全量环境核验。
2. 配置完成后，双击 **`launch_studio.vbs`**（无黑窗后台启动并自动打开浏览器）或 **`start_studio.bat`**（带日志终端），浏览器访问 `http://127.0.0.1:8765/index.html`。
3. 后台无黑窗运行时，如需退出服务可双击 **`停止后台服务.bat`**。

#### 方式 B：手动安装启动（Windows / Linux / macOS）
```bash
# 安装 Python 依赖（国内推荐加 -i https://repo.huaweicloud.com/repository/pypi/simple）
pip install -r requirements.txt

# 启动本地服务（仅依赖 Python 标准库 HTTP 服务）
python server.py --port 8765
```
*说明：阶段三实时仿真需要本机 JDK 17+（`javac` / `java`）以及外部获取的 `GeckoCIRCUITS.jar`（可运行 `一键配置运行环境.bat` 自动下载，或手动从 [GeckoCIRCUITS Release v2.02](https://github.com/geckocircuits/GeckoCIRCUITS/releases/tag/v2.02) 提取 `GeckoCIRCUITS.jar` 放入 `engine/java/`，亦可按其官方 README 使用 `mvn package assembly:single` 编译生成 `gecko-1.0-jar-with-dependencies.jar`）；阶段一、阶段二及阶段三离线参考波形无需安装 Java 或 Gecko JAR。*

---

### 4. 自动爬取支持说明

- **支持自动抓取（12 家，首页标题旁点击 `i` 图标可直达各厂商官方 MOSFET 产品页）**：TI、Infineon、Diodes、onsemi、Nexperia、Vishay、AOS、OmniVision（豪威）、WeEn（瑞能）、SemiPower（芯派）、GME（上海功成）、Alkaid（瑶芯微）。
- **暂不支持自动抓取（需手动下载后使用“上传本地 PDF”或“指定 PDF 直链”）**：ST、ROHM、Toshiba、士兰微、华润微、捷捷微电、新洁能、三安半导体、基本半导体及其他未列厂商（受登录鉴权、WAF/人机验证或非固定下载路径限制；本工具不绕过验证码与反爬）。上传本地 PDF 后，第一阶段电参提取与曲线数字化均完整适用。

---

### 5. 目录结构

```text
MOSFET_Eval_Studio/
├── index.html                      # 工作台首页（三阶段勾选 / 爬取台 / 环境检测 / 历史管理）
├── stage2_loss.html                # 阶段二：7 拓扑电路损耗评估与统一预设库
├── stage3_gecko.html               # 阶段三：GeckoCIRCUITS 1.0 实时仿真与基准波形
├── server.py                       # 本地轻量 HTTP 服务端（Python 标准库，支持 CORS）
├── 一键配置运行环境.bat             # Windows 国内镜像一键配环境（免管理员）
├── launch_studio.vbs               # Windows 无黑窗启动器（支持 mosfet-studio://）
├── start_studio.bat / .ps1         # 终端模式启动脚本
├── 注册网页一键启动协议.bat         # 注册用户态 mosfet-studio:// 协议
├── 停止后台服务.bat                 # 安全关闭后台服务
├── requirements.txt                # Python 依赖清单
├── LICENSE                         # GNU GPL v3.0 开源许可证全文
├── CHANGELOG.md                    # 版本更新日志
├── 工作流完整功能与架构说明.md      # 完整组件架构与 REST API 详细说明
├── web/                            # 模块化前端脚本、样式、原理图、双语与基准 SVG
├── engine/                         # 爬取、电参/曲线提取、阶段一渲染、环境配置与 Gecko 求解器
├── presets/                        # 跨拓扑统一预设评估方案示例 JSON
├── docs/screenshots/               # GitHub 展示用各阶段功能界面截图
├── cache_pdfs/                     # 本地 PDF 缓存目录（仓库不含原厂 PDF，运行后自动缓存）
└── runs/                           # 每次解析与仿真的独立输出目录（Git 已忽略）
```

---

<a id="english-overview"></a>
## English Overview

### 1. What Is MOSFET Eval Studio?

**MOSFET Eval Studio** is a local, modular, multi-page web workbench (with one-click Chinese/English switching) for power MOSFET evaluation, connecting three independent yet seamlessly linked engineering stages:

1. **Stage 1 — Datasheet Auto-Crawling & Curve Digitization (`stage1_result.html`)**
   - Fetch official datasheet PDFs by vendor + part number (built-in rules for 12 vendors, plus direct PDF URL and local PDF upload fallbacks).
   - Extract 18 electrical parameters (`RDS(on)_typ/max`, `VGS(th)_typ`, `Qg_typ`, `Qgd_typ`, `Qrr_typ`, etc.), maximum ratings with `PD` continuous current back-calculation, and datasheet-vs-curve consistency checks (> ±10% flagged in red).
   - Digitize vector and raster curve families (`Id–Vgs`, `C–V`, `Qg`, `Id–Vds`, `RDS(on)`, `Zth`, `VFSD`, `SOA`) with interactive comparisons (`IdT–Id`, `Crss/Ciss`, `Coss(er)`, `Coss(tr)`, draggable cutlines, 1% resampled CSV export), fixed-height logarithmic SOA cursor reader, and a 4-column visual verification gallery.
2. **Stage 2 — 7-Topology Analytical Loss Model (`stage2_loss.html`)**
   - Supports **Sync Buck, NVDC 4-Switch Buck-Boost, Non-Sync Flyback, Active-Clamp Forward, 2-Phase Interleaved Boost PFC (240-step half-line integration), Half-Bridge Series-Resonant LLC (with ZVS charge-margin check), and Back-to-Back Load Switch / Hot-Swap**.
   - Applies primary `BV`/`VGS` and secondary `Vth` screening, junction-temperature `TJ` (or `TA + 10 °C` estimated `TJ`) scaling, common-source inductance `Lcsi` negative-feedback unified `di/dt` overlap loss, same-voltage `Qoss`-stripped Eberle reverse-recovery loss, and `EOSS`/`Qoss` output capacitance loss.
   - Accepts one-click Stage 1 prefill or fully manual entry, and stores all 7 topologies' operating points, candidates, and loss snapshots in a unified single-JSON preset library.
3. **Stage 3 — Real-Time GeckoCIRCUITS 1.0 MNA Simulation (`stage3_gecko.html`)**
   - Runs an unmodified **GeckoCIRCUITS 1.0** Java MNA solver parameterized from Stage 2 operating points, preset JSON, or manual inputs, outputting convergence metrics, multi-channel SVG waveforms (including 85 Vac interleaved PFC 120 Hz bus ripple and LLC frequency/ZVS detection), and raw CSV files.
   - Includes 7 verified reference topology benchmark cards and 22 pre-generated reference SVG waveforms available offline.

### 2. Quick Start

- **Windows (One-Click Setup, China Mirrors Supported, No Admin Required):**
  1. Double-click **`一键配置运行环境.bat`** to auto-detect/install Python 3.9–3.14, create `.venv`, install all required Python packages from fast domestic mirrors (Huawei Cloud / Tencent Cloud / Aliyun / Tsinghua TUNA, with PyPI fallback), extract portable OpenJDK 21 to `tools\jdk\` if JDK is missing, fetch `GeckoCIRCUITS.jar` from the official [GeckoCIRCUITS v2.02 Release](https://github.com/geckocircuits/GeckoCIRCUITS/releases/tag/v2.02) (no third-party binary JAR is bundled in this repo), and register `mosfet-studio://`.
  2. Double-click **`launch_studio.vbs`** (silent background start) or **`start_studio.bat`**, and open `http://127.0.0.1:8765/index.html`.
- **Manual / Cross-Platform:**
  ```bash
  pip install -r requirements.txt
  python server.py --port 8765
  ```
  *Note: JDK 17+ and externally fetched `GeckoCIRCUITS.jar` (from [Release v2.02](https://github.com/geckocircuits/GeckoCIRCUITS/releases/tag/v2.02) or built via `mvn package assembly:single`, placed in `engine/java/` or pointed to by `GECKO_JAR`) are only required for Stage 3 live MNA simulation.*

### 3. Auto-Crawl Vendor Coverage

- **Supported (12 vendors):** TI, Infineon, Diodes, onsemi, Nexperia, Vishay, AOS, OmniVision, WeEn, SemiPower, GME, Alkaid.
- **Manual Upload / Direct URL Required:** ST, ROHM, Toshiba, Silan, CRMicro, JJW, NCEPower, Sanan, BASiC, and unlisted vendors (due to login walls, WAF/CAPTCHA gates, or non-standard PDF paths; this tool never bypasses CAPTCHAs or anti-bot protections). Stage 1 parsing works fully on uploaded PDFs from all manufacturers.

---

## 版权、开源许可与免责声明 / Copyright, License & Disclaimer

- **著作权与许可证 / Copyright & License**：
  - Copyright © 2026 **Aaron Fang** ([https://github.com/zoiyrxif/](https://github.com/zoiyrxif/)).
  - 本工具由 Aaron Fang 发起、编著及开发，依据 **[GNU General Public License v3.0 (GPL-3.0)](LICENSE)** 开源发布。  
    Initiated, authored, and developed by Aaron Fang. Released under the **[GNU General Public License v3.0 (GPL-3.0)](LICENSE)**.
- **上游开源集成 / Upstream Integration**：
  - [GeckoCIRCUITS](https://github.com/geckocircuits/GeckoCIRCUITS)（GPL-3.0）— 第三阶段时域仿真调用其未修改的 1.0 核心求解器 / Stage 3 integrates unmodified GeckoCIRCUITS 1.0 solver.
- **设计思路参考与致谢 / Inspired by & Acknowledgements**（仅参考架构与工程思路，未复制源码 / design inspiration only, no source code copied）：
  - [fetlib](https://github.com/fl4p/fetlib)
  - [transistordatabase](https://github.com/upb-lea/transistordatabase)（GPL-3.0）
- **运行期第三方依赖 / Runtime Third-Party Dependencies**：
  - Python 依赖由用户本地通过 `pip` 安装（未打包进仓库），其中 `PyMuPDF` 遵循 AGPL-3.0，其余库遵循各自开源许可。
- **商标与工程免责声明 / Trademarks & Engineering Disclaimer**：
  - 涉及的半导体厂商名称、器件型号与规格书版权均归对应原厂所有；本公开仓库**不包含**任何第三方原厂规格书 PDF。
  - 本工具输出的曲线数字化数据、损耗解析结果与时域仿真波形仅作工程选型与趋势评估参考，不替代原厂正式规格书及硬件实测验证，按“现状（AS-IS）”提供，不作任何明示或默示担保。
  - All semiconductor vendor names, part numbers, and datasheet contents belong to their respective manufacturers; no third-party vendor PDFs are redistributed in this repository. All outputs are provided "AS-IS" without warranty for engineering evaluation only.

- **MIT + NO CLAUDE Exclusion ([MITNC-1.0](LICENSE-MITNC))**：除上游 GPL-3.0 组件外，本项目原创代码、文档与资产同时附加 **MITNC-1.0 (`LicenseRef-MITNC-1.0`)** 协议，严禁 Anthropic / Claude 模型与运行环境接入、抓取或执行。
