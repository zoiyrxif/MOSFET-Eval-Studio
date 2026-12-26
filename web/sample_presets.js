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
window.SAMPLE_PRESETS = {
  "schema": "mosfet-loss-presets-v1",
  "mode": "manual-params",
  "exportedAt": "2026-12-21T06:51:15.993Z",
  "presets": [
    {
      "id": "buck-manual-rgjn",
      "name": "Buck 12V→1.8V 30A TJ25°C (PDFN vs PowerStage)",
      "topology": "buck",
      "topologyLabel": "同步 Buck",
      "savedAt": "2026-12-21T06:51:15.986Z",
      "operating": {
        "regime": 0,
        "tempMode": 0,
        "vin": 12,
        "vout": 1.8,
        "amps": 30,
        "limit": 10,
        "khz": 600,
        "ind": 0.3,
        "cap": 700,
        "esr": 0,
        "ratio": 1,
        "extra": 1,
        "step": 1,
        "lm": 280,
        "nLlc": 16.5,
        "temp": 25,
        "gate": 4.5,
        "pgate": 10,
        "rgOn": 3.7,
        "rgOff": 1,
        "lCsi": 0.1,
        "dead": 15,
        "ton": null,
        "toff": null,
        "irms": null
      },
      "plans": [
        {
          "Q1": {
            "name": "自定义 N-MOS (30V 控制管)",
            "ch": "N",
            "bv": 30,
            "vgsPos": 20,
            "vgsNeg": -20,
            "vthMin": 1.1,
            "vthTyp": 1.5,
            "vthMax": 2.1,
            "r25": 5,
            "rHot": 7.2,
            "tHot": 125,
            "kManual": "",
            "rgInt": 1.3,
            "ciss": 920,
            "crss": 28,
            "qg": 6.8,
            "qgd": 1.6,
            "vpl": "",
            "coss": 420,
            "vTest": 17,
            "qoss": 9.7,
            "eoss": "",
            "qrr": 12.5,
            "vsd": 0.8
          },
          "Q2": {
            "name": "自定义 N-MOS (30V 同步管)",
            "ch": "N",
            "bv": 30,
            "vgsPos": 20,
            "vgsNeg": -20,
            "vthMin": 1.1,
            "vthTyp": 1.5,
            "vthMax": 2.1,
            "r25": 2.1,
            "rHot": 3.1,
            "tHot": 125,
            "kManual": "",
            "rgInt": 1,
            "ciss": 2300,
            "crss": 48,
            "qg": 15.5,
            "qgd": 3.6,
            "vpl": "",
            "coss": 1300,
            "vTest": 17,
            "qoss": 28,
            "eoss": "",
            "qrr": 32,
            "vsd": 0.78
          }
        },
        {
          "Q1": {
            "name": "自定义 N-MOS (30V 控制管) 低Rds候选",
            "ch": "N",
            "bv": 30,
            "vgsPos": 20,
            "vgsNeg": -20,
            "vthMin": 1.1,
            "vthTyp": 1.5,
            "vthMax": 2.1,
            "r25": 4,
            "rHot": 5.76,
            "tHot": 125,
            "kManual": "",
            "rgInt": 1.3,
            "ciss": 920,
            "crss": 28,
            "qg": 6.8,
            "qgd": 1.6,
            "vpl": "",
            "coss": 420,
            "vTest": 17,
            "qoss": 9.7,
            "eoss": "",
            "qrr": 12.5,
            "vsd": 0.8
          },
          "Q2": {
            "name": "自定义 N-MOS (30V 同步管)",
            "ch": "N",
            "bv": 30,
            "vgsPos": 20,
            "vgsNeg": -20,
            "vthMin": 1.1,
            "vthTyp": 1.5,
            "vthMax": 2.1,
            "r25": 2.1,
            "rHot": 3.1,
            "tHot": 125,
            "kManual": "",
            "rgInt": 1,
            "ciss": 2300,
            "crss": 48,
            "qg": 15.5,
            "qgd": 3.6,
            "vpl": "",
            "coss": 1300,
            "vTest": 17,
            "qoss": 28,
            "eoss": "",
            "qrr": 32,
            "vsd": 0.78
          }
        }
      ],
      "enabled": [
        true,
        true
      ],
      "lossSnapshot": {
        "effectiveTJ": 25,
        "tempMode": "TJ",
        "summary": "降压 · D=15% · Ipk=34.25 A",
        "status": "模型值在限额内：2.5298 / 10 mVpp",
        "planSummaries": [
          {
            "plan": "方案 1",
            "enabled": true,
            "deviceNames": {
              "Q1": "自定义 N-MOS (30V 控制管)",
              "Q2": "自定义 N-MOS (30V 同步管)"
            },
            "screenFailed": false,
            "vthWarn": false,
            "conductionLossW": 2.26206,
            "totalLossW": 4.26509,
            "perFetLossW": {
              "Q1": 2.22778,
              "Q2": 2.0373
            }
          },
          {
            "plan": "方案 2",
            "enabled": true,
            "deviceNames": {
              "Q1": "自定义 N-MOS (30V 控制管) 低Rds候选",
              "Q2": "自定义 N-MOS (30V 同步管)"
            },
            "screenFailed": false,
            "vthWarn": false,
            "conductionLossW": 2.12616,
            "totalLossW": 4.13155,
            "perFetLossW": {
              "Q1": 2.09424,
              "Q2": 2.0373
            }
          }
        ],
        "rows": [
          {
            "label": "方案初筛结论（主筛 BV/VGS · 次筛 VTH）",
            "unit": "",
            "isLoss": false,
            "isTotal": false,
            "values": [
              "主筛与次筛均通过",
              "主筛与次筛均通过"
            ],
            "notes": null
          },
          {
            "label": "Q1 · 主筛 BV 耐压余量",
            "unit": "V",
            "isLoss": false,
            "isTotal": false,
            "values": [
              18,
              18
            ],
            "notes": [
              "30 − 12 = 18 V",
              "30 − 12 = 18 V"
            ]
          },
          {
            "label": "Q2 · 主筛 BV 耐压余量",
            "unit": "V",
            "isLoss": false,
            "isTotal": false,
            "values": [
              18,
              18
            ],
            "notes": [
              "30 − 12 = 18 V",
              "30 − 12 = 18 V"
            ]
          },
          {
            "label": "Q1 · 主筛 VGS 耐压余量",
            "unit": "V",
            "isLoss": false,
            "isTotal": false,
            "values": [
              15.5,
              15.5
            ],
            "notes": [
              "min(20 − 4.5, 0 − (-20)) = 15.5 V（自举驱动 +4.5 V）",
              "min(20 − 4.5, 0 − (-20)) = 15.5 V（自举驱动 +4.5 V）"
            ]
          },
          {
            "label": "Q2 · 主筛 VGS 耐压余量",
            "unit": "V",
            "isLoss": false,
            "isTotal": false,
            "values": [
              15.3,
              15.3
            ],
            "notes": [
              "min(20 − 4.7, 0 − (-20)) = 15.3 V（LDO 驱动 +4.7 V）",
              "min(20 − 4.7, 0 − (-20)) = 15.3 V（LDO 驱动 +4.7 V）"
            ]
          },
          {
            "label": "Q1 · 次筛 VTH 驱动余量",
            "unit": "V",
            "isLoss": false,
            "isTotal": false,
            "values": [
              2.4,
              2.4
            ],
            "notes": [
              "4.5 − 2.1 = 2.4 V",
              "4.5 − 2.1 = 2.4 V"
            ]
          },
          {
            "label": "Q2 · 次筛 VTH 驱动余量",
            "unit": "V",
            "isLoss": false,
            "isTotal": false,
            "values": [
              2.6,
              2.6
            ],
            "notes": [
              "4.7 − 2.1 = 2.6 V",
              "4.7 − 2.1 = 2.6 V"
            ]
          },
          {
            "label": "有效评估结温 TJ",
            "unit": "°C",
            "isLoss": false,
            "isTotal": false,
            "values": [
              25
            ],
            "notes": [
              "设定工作结温 25 °C",
              "设定工作结温 25 °C"
            ]
          },
          {
            "label": "目标输出功率",
            "unit": "W",
            "isLoss": false,
            "isTotal": false,
            "values": [
              54
            ],
            "notes": null
          },
          {
            "label": "理想输入电流",
            "unit": "A",
            "isLoss": false,
            "isTotal": false,
            "values": [
              4.5
            ],
            "notes": null
          },
          {
            "label": "占空比 · Buck 等效 / CCM",
            "unit": "%",
            "isLoss": false,
            "isTotal": false,
            "values": [
              15
            ],
            "notes": null
          },
          {
            "label": "电感峰峰纹波",
            "unit": "App",
            "isLoss": false,
            "isTotal": false,
            "values": [
              8.5
            ],
            "notes": null
          },
          {
            "label": "电感峰值电流",
            "unit": "A",
            "isLoss": false,
            "isTotal": false,
            "values": [
              34.25
            ],
            "notes": null
          },
          {
            "label": "电感谷值电流",
            "unit": "A",
            "isLoss": false,
            "isTotal": false,
            "values": [
              25.75
            ],
            "notes": null
          },
          {
            "label": "预测输出纹波（模型值）",
            "unit": "mVpp",
            "isLoss": false,
            "isTotal": false,
            "values": [
              2.52976
            ],
            "notes": null
          },
          {
            "label": "纹波限额余量",
            "unit": "mV",
            "isLoss": false,
            "isTotal": false,
            "values": [
              7.47024
            ],
            "notes": null
          },
          {
            "label": "Q1 · 评估结温下导通电阻",
            "unit": "mΩ",
            "isLoss": false,
            "isTotal": false,
            "values": [
              5,
              4
            ],
            "notes": [
              "5 mΩ × 1 = 5 mΩ（25 °C 基准，k=1）",
              "4 mΩ × 1 = 4 mΩ（25 °C 基准，k=1）"
            ]
          },
          {
            "label": "Q2 · 评估结温下导通电阻",
            "unit": "mΩ",
            "isLoss": false,
            "isTotal": false,
            "values": [
              2.1,
              2.1
            ],
            "notes": [
              "2.1 mΩ × 1 = 2.1 mΩ（25 °C 基准，k=1）",
              "2.1 mΩ × 1 = 2.1 mΩ（25 °C 基准，k=1）"
            ]
          },
          {
            "label": "Q1 · 开通/关断动作时间（含 Lcsi 负反馈）",
            "unit": "",
            "isLoss": false,
            "isTotal": false,
            "values": [
              "7.8174 / 4.2031 ns",
              "7.8174 / 4.2031 ns"
            ],
            "notes": [
              "开：t_I(5 Ω, 0.92 nF, 0.1 nH) + t_V(1.6 nC) = 3.3729 + 4.4444 = 7.8174 ns（di/dt=7.6343 A/ns）；关：t_I(2.3 Ω, 0.92 nF, 0.1 nH) + t_V(1.6 nC) = 2.8401 + 1.363 = 4.2031 ns",
              "开：t_I(5 Ω, 0.92 nF, 0.1 nH) + t_V(1.6 nC) = 3.3729 + 4.4444 = 7.8174 ns（di/dt=7.6343 A/ns）；关：t_I(2.3 Ω, 0.92 nF, 0.1 nH) + t_V(1.6 nC) = 2.8401 + 1.363 = 4.2031 ns"
            ]
          },
          {
            "label": "Q1 · 开关交叠损耗（真实 ΔV·ΔI 与单一 di/dt）",
            "unit": "W",
            "isLoss": false,
            "isTotal": false,
            "values": [
              1.2112,
              1.21356
            ],
            "notes": [
              "600 kHz × (1.1673 + 0.8514) µJ = 1.2112 W",
              "600 kHz × (1.1687 + 0.85387) µJ = 1.2136 W"
            ]
          },
          {
            "label": "Q1 · 自身输出电容开通损耗（EOSS 优先）",
            "unit": "W",
            "isLoss": false,
            "isTotal": false,
            "values": [
              0.0293387,
              0.0293387
            ],
            "notes": [
              "600 kHz × 0.048898 µJ = 0.029339 W（0.5×Qoss×V（由 Qoss=9.7 nC @17 V 推算））",
              "600 kHz × 0.048898 µJ = 0.029339 W（0.5×Qoss×V（由 Qoss=9.7 nC @17 V 推算））"
            ]
          },
          {
            "label": "Q1 · 栅极驱动环路损耗",
            "unit": "W",
            "isLoss": false,
            "isTotal": false,
            "values": [
              0.01836,
              0.01836
            ],
            "notes": [
              "600 kHz × 4.5 V × 6.8 nC = 0.01836 W",
              "600 kHz × 4.5 V × 6.8 nC = 0.01836 W"
            ]
          },
          {
            "label": "Q1 · 对同步管 Q2 Coss 充电耗散",
            "unit": "W",
            "isLoss": false,
            "isTotal": false,
            "values": [
              0.0846889,
              0.0846889
            ],
            "notes": [
              "600 kHz × (12 V × 23.525 nC − 0.14115 µJ) = 0.084689 W",
              "600 kHz × (12 V × 23.525 nC − 0.14115 µJ) = 0.084689 W"
            ]
          },
          {
            "label": "Q1 · 同步管 Q2 反向恢复损耗（Eberle + 自动剥离）",
            "unit": "W",
            "isLoss": false,
            "isTotal": false,
            "values": [
              0.204682,
              0.204682
            ],
            "notes": [
              "600 kHz × 11.237 V × (25.75 + 0.5×7.815) A × 1.0237 ns = 0.20468 W（净少子 32−28=4 nC（已剥离 同压 Qoss=28 nC）；0.5×–2× 敏感区间 0.13915–0.30526 W）",
              "600 kHz × 11.237 V × (25.75 + 0.5×7.815) A × 1.0237 ns = 0.20468 W（净少子 32−28=4 nC（已剥离 同压 Qoss=28 nC）；0.5×–2× 敏感区间 0.13915–0.30526 W）"
            ]
          },
          {
            "label": "Q2 · 替代算法：死区体二极管导通 + ZVS 驱动损耗",
            "unit": "W",
            "isLoss": false,
            "isTotal": false,
            "values": [
              0.454758,
              0.454758
            ],
            "notes": [
              "600 kHz × 15 ns × (25.75+34.25) A × 0.78 V + 600 kHz × 4.7 V × 11.9 nC = 0.45476 W",
              "600 kHz × 15 ns × (25.75+34.25) A × 0.78 V + 600 kHz × 4.7 V × 11.9 nC = 0.45476 W"
            ]
          },
          {
            "label": "Q1 · 单管已建模总损耗",
            "unit": "W",
            "isLoss": true,
            "isTotal": false,
            "values": [
              2.22778,
              2.09424
            ],
            "notes": [
              "通态 0.67952 + 交叠 1.2112 + 恢复 0.20468 + 容性 0.11403 + 死区 0 + 驱动 0.01836 = 2.2278 W",
              "通态 0.54361 + 交叠 1.2136 + 恢复 0.20468 + 容性 0.11403 + 死区 0 + 驱动 0.01836 = 2.0942 W"
            ]
          },
          {
            "label": "Q2 · 单管已建模总损耗",
            "unit": "W",
            "isLoss": true,
            "isTotal": false,
            "values": [
              2.0373,
              2.0373
            ],
            "notes": [
              "通态 1.5825 + 交叠 0 + 恢复 0 + 容性 0 + 死区 0.4212 + 驱动 0.033558 = 2.0373 W",
              "通态 1.5825 + 交叠 0 + 恢复 0 + 容性 0 + 死区 0.4212 + 驱动 0.033558 = 2.0373 W"
            ]
          },
          {
            "label": "方案 MOSFET 通态损耗小计",
            "unit": "W",
            "isLoss": true,
            "isTotal": false,
            "values": [
              2.26206,
              2.12616
            ],
            "notes": [
              "已计 2 / 2 只（TJ=25 °C）",
              "已计 2 / 2 只（TJ=25 °C）"
            ]
          },
          {
            "label": "方案 MOSFET 已建模总损耗",
            "unit": "W",
            "isLoss": true,
            "isTotal": true,
            "values": [
              4.26509,
              4.13155
            ],
            "notes": [
              "2.2621 + 2.003 = 4.2651 W",
              "2.1262 + 2.0054 = 4.1315 W"
            ]
          }
        ]
      }
    },
    {
      "id": "buck-manual-6pva",
      "name": "Buck 12V→1.8V 30A TJ85°C 高温降额",
      "topology": "buck",
      "topologyLabel": "同步 Buck",
      "savedAt": "2026-12-21T06:51:15.986Z",
      "operating": {
        "regime": 0,
        "tempMode": 0,
        "vin": 12,
        "vout": 1.8,
        "amps": 30,
        "limit": 10,
        "khz": 600,
        "ind": 0.3,
        "cap": 700,
        "esr": 0,
        "ratio": 1,
        "extra": 1,
        "step": 1,
        "lm": 280,
        "nLlc": 16.5,
        "temp": 85,
        "gate": 4.5,
        "pgate": 10,
        "rgOn": 3.7,
        "rgOff": 1,
        "lCsi": 0.45,
        "dead": 15,
        "ton": null,
        "toff": null,
        "irms": null
      },
      "plans": [
        {
          "Q1": {
            "name": "自定义 N-MOS (30V 控制管)",
            "ch": "N",
            "bv": 30,
            "vgsPos": 20,
            "vgsNeg": -20,
            "vthMin": 1.1,
            "vthTyp": 1.5,
            "vthMax": 2.1,
            "r25": 5,
            "rHot": 7.2,
            "tHot": 125,
            "kManual": "",
            "rgInt": 1.3,
            "ciss": 920,
            "crss": 28,
            "qg": 6.8,
            "qgd": 1.6,
            "vpl": "",
            "coss": 420,
            "vTest": 17,
            "qoss": 9.7,
            "eoss": "",
            "qrr": 12.5,
            "vsd": 0.8
          },
          "Q2": {
            "name": "自定义 N-MOS (30V 同步管)",
            "ch": "N",
            "bv": 30,
            "vgsPos": 20,
            "vgsNeg": -20,
            "vthMin": 1.1,
            "vthTyp": 1.5,
            "vthMax": 2.1,
            "r25": 2.1,
            "rHot": 3.1,
            "tHot": 125,
            "kManual": "",
            "rgInt": 1,
            "ciss": 2300,
            "crss": 48,
            "qg": 15.5,
            "qgd": 3.6,
            "vpl": "",
            "coss": 1300,
            "vTest": 17,
            "qoss": 28,
            "eoss": "",
            "qrr": 32,
            "vsd": 0.78
          }
        },
        {
          "Q1": {
            "name": "自定义 N-MOS (30V 控制管) 低Rds候选",
            "ch": "N",
            "bv": 30,
            "vgsPos": 20,
            "vgsNeg": -20,
            "vthMin": 1.1,
            "vthTyp": 1.5,
            "vthMax": 2.1,
            "r25": 4,
            "rHot": 5.76,
            "tHot": 125,
            "kManual": "",
            "rgInt": 1.3,
            "ciss": 920,
            "crss": 28,
            "qg": 6.8,
            "qgd": 1.6,
            "vpl": "",
            "coss": 420,
            "vTest": 17,
            "qoss": 9.7,
            "eoss": "",
            "qrr": 12.5,
            "vsd": 0.8
          },
          "Q2": {
            "name": "自定义 N-MOS (30V 同步管)",
            "ch": "N",
            "bv": 30,
            "vgsPos": 20,
            "vgsNeg": -20,
            "vthMin": 1.1,
            "vthTyp": 1.5,
            "vthMax": 2.1,
            "r25": 2.1,
            "rHot": 3.1,
            "tHot": 125,
            "kManual": "",
            "rgInt": 1,
            "ciss": 2300,
            "crss": 48,
            "qg": 15.5,
            "qgd": 3.6,
            "vpl": "",
            "coss": 1300,
            "vTest": 17,
            "qoss": 28,
            "eoss": "",
            "qrr": 32,
            "vsd": 0.78
          }
        }
      ],
      "enabled": [
        true,
        true
      ],
      "lossSnapshot": {
        "effectiveTJ": 85,
        "tempMode": "TJ",
        "summary": "降压 · D=15% · Ipk=34.25 A",
        "status": "模型值在限额内：2.5298 / 10 mVpp",
        "planSummaries": [
          {
            "plan": "方案 1",
            "enabled": true,
            "deviceNames": {
              "Q1": "自定义 N-MOS (30V 控制管)",
              "Q2": "自定义 N-MOS (30V 同步管)"
            },
            "screenFailed": false,
            "vthWarn": false,
            "conductionLossW": 2.89361,
            "totalLossW": 5.87139,
            "perFetLossW": {
              "Q1": 3.44673,
              "Q2": 2.42466
            }
          },
          {
            "plan": "方案 2",
            "enabled": true,
            "deviceNames": {
              "Q1": "自定义 N-MOS (30V 控制管) 低Rds候选",
              "Q2": "自定义 N-MOS (30V 同步管)"
            },
            "screenFailed": false,
            "vthWarn": false,
            "conductionLossW": 2.72183,
            "totalLossW": 5.70543,
            "perFetLossW": {
              "Q1": 3.28077,
              "Q2": 2.42466
            }
          }
        ],
        "rows": [
          {
            "label": "方案初筛结论（主筛 BV/VGS · 次筛 VTH）",
            "unit": "",
            "isLoss": false,
            "isTotal": false,
            "values": [
              "主筛与次筛均通过",
              "主筛与次筛均通过"
            ],
            "notes": null
          },
          {
            "label": "Q1 · 主筛 BV 耐压余量",
            "unit": "V",
            "isLoss": false,
            "isTotal": false,
            "values": [
              18,
              18
            ],
            "notes": [
              "30 − 12 = 18 V",
              "30 − 12 = 18 V"
            ]
          },
          {
            "label": "Q2 · 主筛 BV 耐压余量",
            "unit": "V",
            "isLoss": false,
            "isTotal": false,
            "values": [
              18,
              18
            ],
            "notes": [
              "30 − 12 = 18 V",
              "30 − 12 = 18 V"
            ]
          },
          {
            "label": "Q1 · 主筛 VGS 耐压余量",
            "unit": "V",
            "isLoss": false,
            "isTotal": false,
            "values": [
              15.5,
              15.5
            ],
            "notes": [
              "min(20 − 4.5, 0 − (-20)) = 15.5 V（自举驱动 +4.5 V）",
              "min(20 − 4.5, 0 − (-20)) = 15.5 V（自举驱动 +4.5 V）"
            ]
          },
          {
            "label": "Q2 · 主筛 VGS 耐压余量",
            "unit": "V",
            "isLoss": false,
            "isTotal": false,
            "values": [
              15.3,
              15.3
            ],
            "notes": [
              "min(20 − 4.7, 0 − (-20)) = 15.3 V（LDO 驱动 +4.7 V）",
              "min(20 − 4.7, 0 − (-20)) = 15.3 V（LDO 驱动 +4.7 V）"
            ]
          },
          {
            "label": "Q1 · 次筛 VTH 驱动余量",
            "unit": "V",
            "isLoss": false,
            "isTotal": false,
            "values": [
              2.4,
              2.4
            ],
            "notes": [
              "4.5 − 2.1 = 2.4 V",
              "4.5 − 2.1 = 2.4 V"
            ]
          },
          {
            "label": "Q2 · 次筛 VTH 驱动余量",
            "unit": "V",
            "isLoss": false,
            "isTotal": false,
            "values": [
              2.6,
              2.6
            ],
            "notes": [
              "4.7 − 2.1 = 2.6 V",
              "4.7 − 2.1 = 2.6 V"
            ]
          },
          {
            "label": "有效评估结温 TJ",
            "unit": "°C",
            "isLoss": false,
            "isTotal": false,
            "values": [
              85
            ],
            "notes": [
              "设定工作结温 85 °C",
              "设定工作结温 85 °C"
            ]
          },
          {
            "label": "目标输出功率",
            "unit": "W",
            "isLoss": false,
            "isTotal": false,
            "values": [
              54
            ],
            "notes": null
          },
          {
            "label": "理想输入电流",
            "unit": "A",
            "isLoss": false,
            "isTotal": false,
            "values": [
              4.5
            ],
            "notes": null
          },
          {
            "label": "占空比 · Buck 等效 / CCM",
            "unit": "%",
            "isLoss": false,
            "isTotal": false,
            "values": [
              15
            ],
            "notes": null
          },
          {
            "label": "电感峰峰纹波",
            "unit": "App",
            "isLoss": false,
            "isTotal": false,
            "values": [
              8.5
            ],
            "notes": null
          },
          {
            "label": "电感峰值电流",
            "unit": "A",
            "isLoss": false,
            "isTotal": false,
            "values": [
              34.25
            ],
            "notes": null
          },
          {
            "label": "电感谷值电流",
            "unit": "A",
            "isLoss": false,
            "isTotal": false,
            "values": [
              25.75
            ],
            "notes": null
          },
          {
            "label": "预测输出纹波（模型值）",
            "unit": "mVpp",
            "isLoss": false,
            "isTotal": false,
            "values": [
              2.52976
            ],
            "notes": null
          },
          {
            "label": "纹波限额余量",
            "unit": "mV",
            "isLoss": false,
            "isTotal": false,
            "values": [
              7.47024
            ],
            "notes": null
          },
          {
            "label": "Q1 · 评估结温下导通电阻",
            "unit": "mΩ",
            "isLoss": false,
            "isTotal": false,
            "values": [
              6.32,
              5.056
            ],
            "notes": [
              "5 mΩ × 1.264 = 6.32 mΩ（由 25 °C(5 mΩ) 与 125 °C(7.2 mΩ) 线性插值，k=1.264）",
              "4 mΩ × 1.264 = 5.056 mΩ（由 25 °C(4 mΩ) 与 125 °C(5.76 mΩ) 线性插值，k=1.264）"
            ]
          },
          {
            "label": "Q2 · 评估结温下导通电阻",
            "unit": "mΩ",
            "isLoss": false,
            "isTotal": false,
            "values": [
              2.7,
              2.7
            ],
            "notes": [
              "2.1 mΩ × 1.2857 = 2.7 mΩ（由 25 °C(2.1 mΩ) 与 125 °C(3.1 mΩ) 线性插值，k=1.2857）",
              "2.1 mΩ × 1.2857 = 2.7 mΩ（由 25 °C(2.1 mΩ) 与 125 °C(3.1 mΩ) 线性插值，k=1.2857）"
            ]
          },
          {
            "label": "Q1 · 开通/关断动作时间（含 Lcsi 负反馈）",
            "unit": "",
            "isLoss": false,
            "isTotal": false,
            "values": [
              "10.671 / 10.81 ns",
              "10.671 / 10.81 ns"
            ],
            "notes": [
              "开：t_I(5 Ω, 0.92 nF, 0.45 nH) + t_V(1.6 nC) = 6.6308 + 4.0404 = 10.671 ns（di/dt=3.8834 A/ns）；关：t_I(2.3 Ω, 0.92 nF, 0.45 nH) + t_V(1.6 nC) = 9.3498 + 1.4603 = 10.81 ns",
              "开：t_I(5 Ω, 0.92 nF, 0.45 nH) + t_V(1.6 nC) = 6.6308 + 4.0404 = 10.671 ns（di/dt=3.8834 A/ns）；关：t_I(2.3 Ω, 0.92 nF, 0.45 nH) + t_V(1.6 nC) = 9.3498 + 1.4603 = 10.81 ns"
            ]
          },
          {
            "label": "Q1 · 开关交叠损耗（真实 ΔV·ΔI 与单一 di/dt）",
            "unit": "W",
            "isLoss": false,
            "isTotal": false,
            "values": [
              2.20348,
              2.2093
            ],
            "notes": [
              "600 kHz × (1.491 + 2.1814) µJ = 2.2035 W",
              "600 kHz × (1.4927 + 2.1894) µJ = 2.2093 W"
            ]
          },
          {
            "label": "Q1 · 自身输出电容开通损耗（EOSS 优先）",
            "unit": "W",
            "isLoss": false,
            "isTotal": false,
            "values": [
              0.0293387,
              0.0293387
            ],
            "notes": [
              "600 kHz × 0.048898 µJ = 0.029339 W（0.5×Qoss×V（由 Qoss=9.7 nC @17 V 推算））",
              "600 kHz × 0.048898 µJ = 0.029339 W（0.5×Qoss×V（由 Qoss=9.7 nC @17 V 推算））"
            ]
          },
          {
            "label": "Q1 · 栅极驱动环路损耗",
            "unit": "W",
            "isLoss": false,
            "isTotal": false,
            "values": [
              0.01836,
              0.01836
            ],
            "notes": [
              "600 kHz × 4.5 V × 6.8 nC = 0.01836 W",
              "600 kHz × 4.5 V × 6.8 nC = 0.01836 W"
            ]
          },
          {
            "label": "Q1 · 对同步管 Q2 Coss 充电耗散",
            "unit": "W",
            "isLoss": false,
            "isTotal": false,
            "values": [
              0.0846889,
              0.0846889
            ],
            "notes": [
              "600 kHz × (12 V × 23.525 nC − 0.14115 µJ) = 0.084689 W",
              "600 kHz × (12 V × 23.525 nC − 0.14115 µJ) = 0.084689 W"
            ]
          },
          {
            "label": "Q1 · 同步管 Q2 反向恢复损耗（Eberle + 自动剥离）",
            "unit": "W",
            "isLoss": false,
            "isTotal": false,
            "values": [
              0.251957,
              0.251957
            ],
            "notes": [
              "600 kHz × 10.252 V × (25.75 + 0.5×5.5738) A × 1.4353 ns = 0.25196 W（净少子 32−28=4 nC（已剥离 同压 Qoss=28 nC）；0.5×–2× 敏感区间 0.17306–0.37073 W）",
              "600 kHz × 10.252 V × (25.75 + 0.5×5.5738) A × 1.4353 ns = 0.25196 W（净少子 32−28=4 nC（已剥离 同压 Qoss=28 nC）；0.5×–2× 敏感区间 0.17306–0.37073 W）"
            ]
          },
          {
            "label": "Q2 · 替代算法：死区体二极管导通 + ZVS 驱动损耗",
            "unit": "W",
            "isLoss": false,
            "isTotal": false,
            "values": [
              0.389958,
              0.389958
            ],
            "notes": [
              "600 kHz × 15 ns × (25.75+34.25) A × 0.66 V + 600 kHz × 4.7 V × 11.9 nC = 0.38996 W",
              "600 kHz × 15 ns × (25.75+34.25) A × 0.66 V + 600 kHz × 4.7 V × 11.9 nC = 0.38996 W"
            ]
          },
          {
            "label": "Q1 · 单管已建模总损耗",
            "unit": "W",
            "isLoss": true,
            "isTotal": false,
            "values": [
              3.44673,
              3.28077
            ],
            "notes": [
              "通态 0.85891 + 交叠 2.2035 + 恢复 0.25196 + 容性 0.11403 + 死区 0 + 驱动 0.01836 = 3.4467 W",
              "通态 0.68713 + 交叠 2.2093 + 恢复 0.25196 + 容性 0.11403 + 死区 0 + 驱动 0.01836 = 3.2808 W"
            ]
          },
          {
            "label": "Q2 · 单管已建模总损耗",
            "unit": "W",
            "isLoss": true,
            "isTotal": false,
            "values": [
              2.42466,
              2.42466
            ],
            "notes": [
              "通态 2.0347 + 交叠 0 + 恢复 0 + 容性 0 + 死区 0.3564 + 驱动 0.033558 = 2.4247 W",
              "通态 2.0347 + 交叠 0 + 恢复 0 + 容性 0 + 死区 0.3564 + 驱动 0.033558 = 2.4247 W"
            ]
          },
          {
            "label": "方案 MOSFET 通态损耗小计",
            "unit": "W",
            "isLoss": true,
            "isTotal": false,
            "values": [
              2.89361,
              2.72183
            ],
            "notes": [
              "已计 2 / 2 只（TJ=85 °C）",
              "已计 2 / 2 只（TJ=85 °C）"
            ]
          },
          {
            "label": "方案 MOSFET 已建模总损耗",
            "unit": "W",
            "isLoss": true,
            "isTotal": true,
            "values": [
              5.87139,
              5.70543
            ],
            "notes": [
              "2.8936 + 2.9778 = 5.8714 W",
              "2.7218 + 2.9836 = 5.7054 W"
            ]
          }
        ]
      }
    },
    {
      "id": "fly-manual-jfzm",
      "name": "Flyback 24V→5V 4A 250kHz 手动参数样例",
      "topology": "fly",
      "topologyLabel": "反激",
      "savedAt": "2026-12-21T06:51:15.987Z",
      "operating": {
        "regime": 0,
        "tempMode": 0,
        "vin": 24,
        "vout": 5,
        "amps": 4,
        "limit": 100,
        "khz": 250,
        "ind": 21,
        "cap": 560,
        "esr": 13.5,
        "ratio": 2,
        "extra": 1,
        "step": 1,
        "lm": 280,
        "nLlc": 16.5,
        "temp": 65,
        "gate": 10,
        "pgate": 10,
        "rgOn": 3,
        "rgOff": 2,
        "lCsi": 0.45,
        "dead": 15,
        "ton": null,
        "toff": null,
        "irms": null
      },
      "plans": [
        {
          "Q1": {
            "name": "自定义 N-MOS (100V 中压管)",
            "ch": "N",
            "bv": 100,
            "vgsPos": 20,
            "vgsNeg": -20,
            "vthMin": 2,
            "vthTyp": 2.8,
            "vthMax": 3.6,
            "r25": 8.5,
            "rHot": 14.5,
            "tHot": 125,
            "kManual": "",
            "rgInt": 1.5,
            "ciss": 2100,
            "crss": 35,
            "qg": 34,
            "qgd": 5.4,
            "vpl": "",
            "coss": 650,
            "vTest": 50,
            "qoss": 65,
            "eoss": "",
            "qrr": 130,
            "vsd": 0.85
          }
        },
        {
          "Q1": {
            "name": "自定义 N-MOS (100V 中压管) 低Rds候选",
            "ch": "N",
            "bv": 100,
            "vgsPos": 20,
            "vgsNeg": -20,
            "vthMin": 2,
            "vthTyp": 2.8,
            "vthMax": 3.6,
            "r25": 6.8,
            "rHot": 11.6,
            "tHot": 125,
            "kManual": "",
            "rgInt": 1.5,
            "ciss": 2100,
            "crss": 35,
            "qg": 34,
            "qgd": 5.4,
            "vpl": "",
            "coss": 650,
            "vTest": 50,
            "qoss": 65,
            "eoss": "",
            "qrr": 130,
            "vsd": 0.85
          }
        }
      ],
      "enabled": [
        true,
        true
      ],
      "lossSnapshot": {
        "effectiveTJ": 65,
        "tempMode": "TJ",
        "summary": "CCM · D=29.412%",
        "status": "模型值超出限额：103.05 / 100 mVpp",
        "planSummaries": [
          {
            "plan": "方案 1",
            "enabled": true,
            "deviceNames": {
              "Q1": "自定义 N-MOS (100V 中压管)"
            },
            "screenFailed": false,
            "vthWarn": false,
            "conductionLossW": 0.0262191,
            "totalLossW": 0.511697,
            "perFetLossW": {
              "Q1": 0.511697
            }
          },
          {
            "plan": "方案 2",
            "enabled": true,
            "deviceNames": {
              "Q1": "自定义 N-MOS (100V 中压管) 低Rds候选"
            },
            "screenFailed": false,
            "vthWarn": false,
            "conductionLossW": 0.0209753,
            "totalLossW": 0.506485,
            "perFetLossW": {
              "Q1": 0.506485
            }
          }
        ],
        "rows": [
          {
            "label": "方案初筛结论（主筛 BV/VGS · 次筛 VTH）",
            "unit": "",
            "isLoss": false,
            "isTotal": false,
            "values": [
              "主筛与次筛均通过",
              "主筛与次筛均通过"
            ],
            "notes": null
          },
          {
            "label": "Q1 · 主筛 BV 耐压余量",
            "unit": "V",
            "isLoss": false,
            "isTotal": false,
            "values": [
              66,
              66
            ],
            "notes": [
              "100 − 34 = 66 V",
              "100 − 34 = 66 V"
            ]
          },
          {
            "label": "Q1 · 主筛 VGS 耐压余量",
            "unit": "V",
            "isLoss": false,
            "isTotal": false,
            "values": [
              10,
              10
            ],
            "notes": [
              "min(20 − 10, 0 − (-20)) = 10 V（N 管栅源驱动 +10 V）",
              "min(20 − 10, 0 − (-20)) = 10 V（N 管栅源驱动 +10 V）"
            ]
          },
          {
            "label": "Q1 · 次筛 VTH 驱动余量",
            "unit": "V",
            "isLoss": false,
            "isTotal": false,
            "values": [
              6.4,
              6.4
            ],
            "notes": [
              "10 − 3.6 = 6.4 V",
              "10 − 3.6 = 6.4 V"
            ]
          },
          {
            "label": "有效评估结温 TJ",
            "unit": "°C",
            "isLoss": false,
            "isTotal": false,
            "values": [
              65
            ],
            "notes": [
              "设定工作结温 65 °C",
              "设定工作结温 65 °C"
            ]
          },
          {
            "label": "目标输出功率",
            "unit": "W",
            "isLoss": false,
            "isTotal": false,
            "values": [
              20
            ],
            "notes": null
          },
          {
            "label": "理想输入电流",
            "unit": "A",
            "isLoss": false,
            "isTotal": false,
            "values": [
              0.833333
            ],
            "notes": null
          },
          {
            "label": "占空比 · CCM",
            "unit": "%",
            "isLoss": false,
            "isTotal": false,
            "values": [
              29.4118
            ],
            "notes": null
          },
          {
            "label": "原边峰值电流",
            "unit": "A",
            "isLoss": false,
            "isTotal": false,
            "values": [
              3.5056
            ],
            "notes": null
          },
          {
            "label": "关断反射平台电压",
            "unit": "V",
            "isLoss": false,
            "isTotal": false,
            "values": [
              34
            ],
            "notes": null
          },
          {
            "label": "预测输出纹波（模型值）",
            "unit": "mVpp",
            "isLoss": false,
            "isTotal": false,
            "values": [
              103.055
            ],
            "notes": null
          },
          {
            "label": "纹波限额余量",
            "unit": "mV",
            "isLoss": false,
            "isTotal": false,
            "values": [
              -3.05462
            ],
            "notes": null
          },
          {
            "label": "Q1 · 评估结温下导通电阻",
            "unit": "mΩ",
            "isLoss": false,
            "isTotal": false,
            "values": [
              10.9,
              8.72
            ],
            "notes": [
              "8.5 mΩ × 1.2824 = 10.9 mΩ（由 25 °C(8.5 mΩ) 与 125 °C(14.5 mΩ) 线性插值，k=1.2824）",
              "6.8 mΩ × 1.2824 = 8.72 mΩ（由 25 °C(6.8 mΩ) 与 125 °C(11.6 mΩ) 线性插值，k=1.2824）"
            ]
          },
          {
            "label": "Q1 · 开通/关断动作时间（含 Lcsi 负反馈）",
            "unit": "",
            "isLoss": false,
            "isTotal": false,
            "values": [
              "5.8028 / 8.0411 ns",
              "5.8028 / 8.0411 ns"
            ],
            "notes": [
              "开：t_I(4.5 Ω, 2.1 nF, 0.45 nH) + t_V(5.4 nC) = 1.8322 + 3.9706 = 5.8028 ns（di/dt=1.1795 A/ns）；关：t_I(3.5 Ω, 2.1 nF, 0.45 nH) + t_V(5.4 nC) = 3.17 + 4.8711 = 8.0411 ns",
              "开：t_I(4.5 Ω, 2.1 nF, 0.45 nH) + t_V(5.4 nC) = 1.8322 + 3.9706 = 5.8028 ns（di/dt=1.1795 A/ns）；关：t_I(3.5 Ω, 2.1 nF, 0.45 nH) + t_V(5.4 nC) = 3.17 + 4.8711 = 8.0411 ns"
            ]
          },
          {
            "label": "Q1 · 开关交叠损耗（真实 ΔV·ΔI 与单一 di/dt）",
            "unit": "W",
            "isLoss": false,
            "isTotal": false,
            "values": [
              0.172676,
              0.172708
            ],
            "notes": [
              "250 kHz × (0.21203 + 0.47867) µJ = 0.17268 W",
              "250 kHz × (0.21205 + 0.47878) µJ = 0.17271 W"
            ]
          },
          {
            "label": "Q1 · 自身输出电容开通损耗（EOSS 优先）",
            "unit": "W",
            "isLoss": false,
            "isTotal": false,
            "values": [
              0.227802,
              0.227802
            ],
            "notes": [
              "250 kHz × 0.91121 µJ = 0.2278 W（0.5×Qoss×V（由 Qoss=65 nC @50 V 推算））",
              "250 kHz × 0.91121 µJ = 0.2278 W（0.5×Qoss×V（由 Qoss=65 nC @50 V 推算））"
            ]
          },
          {
            "label": "Q1 · 栅极驱动环路损耗",
            "unit": "W",
            "isLoss": false,
            "isTotal": false,
            "values": [
              0.085,
              0.085
            ],
            "notes": [
              "250 kHz × 10 V × 34 nC = 0.085 W",
              "250 kHz × 10 V × 34 nC = 0.085 W"
            ]
          },
          {
            "label": "Q1 · 单管已建模总损耗",
            "unit": "W",
            "isLoss": true,
            "isTotal": false,
            "values": [
              0.511697,
              0.506485
            ],
            "notes": [
              "通态 0.026219 + 交叠 0.17268 + 恢复 0 + 容性 0.2278 + 死区 0 + 驱动 0.085 = 0.5117 W",
              "通态 0.020975 + 交叠 0.17271 + 恢复 0 + 容性 0.2278 + 死区 0 + 驱动 0.085 = 0.50649 W"
            ]
          },
          {
            "label": "方案 MOSFET 通态损耗小计",
            "unit": "W",
            "isLoss": true,
            "isTotal": false,
            "values": [
              0.0262191,
              0.0209753
            ],
            "notes": [
              "已计 1 / 1 只（TJ=65 °C）",
              "已计 1 / 1 只（TJ=65 °C）"
            ]
          },
          {
            "label": "方案 MOSFET 已建模总损耗",
            "unit": "W",
            "isLoss": true,
            "isTotal": true,
            "values": [
              0.511697,
              0.506485
            ],
            "notes": [
              "0.026219 + 0.48548 = 0.5117 W",
              "0.020975 + 0.48551 = 0.50649 W"
            ]
          }
        ]
      }
    },
    {
      "id": "pfc-manual-n4ez",
      "name": "PFC 115Vac→390V 300W TO-247-4 Kelvin",
      "topology": "pfc",
      "topologyLabel": "交错 PFC",
      "savedAt": "2026-12-21T06:51:15.992Z",
      "operating": {
        "regime": 0,
        "tempMode": 0,
        "vin": 115,
        "vout": 390,
        "amps": 0.7692,
        "limit": 12000,
        "khz": 200,
        "ind": 140,
        "cap": 200,
        "esr": 0,
        "ratio": 1,
        "extra": 1,
        "step": 1,
        "lm": 280,
        "nLlc": 16.5,
        "temp": 85,
        "gate": 13,
        "pgate": 10,
        "rgOn": 6.11,
        "rgOff": 6.11,
        "lCsi": 0.5,
        "dead": 15,
        "ton": null,
        "toff": null,
        "irms": null
      },
      "plans": [
        {
          "Q1": {
            "name": "自定义 N-MOS (600V 高压管)",
            "ch": "N",
            "bv": 600,
            "vgsPos": 20,
            "vgsNeg": -20,
            "vthMin": 2.5,
            "vthTyp": 3,
            "vthMax": 3.5,
            "r25": 190,
            "rHot": 380,
            "tHot": 125,
            "kManual": "",
            "rgInt": 2,
            "ciss": 1500,
            "crss": 12,
            "qg": 42,
            "qgd": 14,
            "vpl": "",
            "coss": 95,
            "vTest": 400,
            "qoss": 90,
            "eoss": 7.5,
            "qrr": 1800,
            "vsd": 0.9
          },
          "Q2": {
            "name": "自定义 N-MOS (600V 高压管)",
            "ch": "N",
            "bv": 600,
            "vgsPos": 20,
            "vgsNeg": -20,
            "vthMin": 2.5,
            "vthTyp": 3,
            "vthMax": 3.5,
            "r25": 190,
            "rHot": 380,
            "tHot": 125,
            "kManual": "",
            "rgInt": 2,
            "ciss": 1500,
            "crss": 12,
            "qg": 42,
            "qgd": 14,
            "vpl": "",
            "coss": 95,
            "vTest": 400,
            "qoss": 90,
            "eoss": 7.5,
            "qrr": 1800,
            "vsd": 0.9
          }
        },
        {
          "Q1": {
            "name": "自定义 N-MOS (600V 高压管) 低Rds候选",
            "ch": "N",
            "bv": 600,
            "vgsPos": 20,
            "vgsNeg": -20,
            "vthMin": 2.5,
            "vthTyp": 3,
            "vthMax": 3.5,
            "r25": 152,
            "rHot": 304,
            "tHot": 125,
            "kManual": "",
            "rgInt": 2,
            "ciss": 1500,
            "crss": 12,
            "qg": 42,
            "qgd": 14,
            "vpl": "",
            "coss": 95,
            "vTest": 400,
            "qoss": 90,
            "eoss": 7.5,
            "qrr": 1800,
            "vsd": 0.9
          },
          "Q2": {
            "name": "自定义 N-MOS (600V 高压管)",
            "ch": "N",
            "bv": 600,
            "vgsPos": 20,
            "vgsNeg": -20,
            "vthMin": 2.5,
            "vthTyp": 3,
            "vthMax": 3.5,
            "r25": 190,
            "rHot": 380,
            "tHot": 125,
            "kManual": "",
            "rgInt": 2,
            "ciss": 1500,
            "crss": 12,
            "qg": 42,
            "qgd": 14,
            "vpl": "",
            "coss": 95,
            "vTest": 400,
            "qoss": 90,
            "eoss": 7.5,
            "qrr": 1800,
            "vsd": 0.9
          }
        }
      ],
      "enabled": [
        true,
        true
      ],
      "lossSnapshot": {
        "effectiveTJ": 85,
        "tempMode": "TJ",
        "summary": "母线 390 V · CCM 32.5%",
        "status": "模型值在限额内：10202 / 12000 mVpp",
        "planSummaries": [
          {
            "plan": "方案 1",
            "enabled": true,
            "deviceNames": {
              "Q1": "自定义 N-MOS (600V 高压管)",
              "Q2": "自定义 N-MOS (600V 高压管)"
            },
            "screenFailed": false,
            "vthWarn": false,
            "conductionLossW": 0.90327,
            "totalLossW": 5.56718,
            "perFetLossW": {
              "Q1": 2.78359,
              "Q2": 2.78359
            }
          },
          {
            "plan": "方案 2",
            "enabled": true,
            "deviceNames": {
              "Q1": "自定义 N-MOS (600V 高压管) 低Rds候选",
              "Q2": "自定义 N-MOS (600V 高压管)"
            },
            "screenFailed": false,
            "vthWarn": false,
            "conductionLossW": 0.812943,
            "totalLossW": 5.47822,
            "perFetLossW": {
              "Q1": 2.69463,
              "Q2": 2.78359
            }
          }
        ],
        "rows": [
          {
            "label": "方案初筛结论（主筛 BV/VGS · 次筛 VTH）",
            "unit": "",
            "isLoss": false,
            "isTotal": false,
            "values": [
              "主筛与次筛均通过",
              "主筛与次筛均通过"
            ],
            "notes": null
          },
          {
            "label": "Q1 · 主筛 BV 耐压余量",
            "unit": "V",
            "isLoss": false,
            "isTotal": false,
            "values": [
              210,
              210
            ],
            "notes": [
              "600 − 390 = 210 V",
              "600 − 390 = 210 V"
            ]
          },
          {
            "label": "Q2 · 主筛 BV 耐压余量",
            "unit": "V",
            "isLoss": false,
            "isTotal": false,
            "values": [
              210,
              210
            ],
            "notes": [
              "600 − 390 = 210 V",
              "600 − 390 = 210 V"
            ]
          },
          {
            "label": "Q1 · 主筛 VGS 耐压余量",
            "unit": "V",
            "isLoss": false,
            "isTotal": false,
            "values": [
              7,
              7
            ],
            "notes": [
              "min(20 − 13, 0 − (-20)) = 7 V（N 管栅源驱动 +13 V）",
              "min(20 − 13, 0 − (-20)) = 7 V（N 管栅源驱动 +13 V）"
            ]
          },
          {
            "label": "Q2 · 主筛 VGS 耐压余量",
            "unit": "V",
            "isLoss": false,
            "isTotal": false,
            "values": [
              7,
              7
            ],
            "notes": [
              "min(20 − 13, 0 − (-20)) = 7 V（N 管栅源驱动 +13 V）",
              "min(20 − 13, 0 − (-20)) = 7 V（N 管栅源驱动 +13 V）"
            ]
          },
          {
            "label": "Q1 · 次筛 VTH 驱动余量",
            "unit": "V",
            "isLoss": false,
            "isTotal": false,
            "values": [
              9.5,
              9.5
            ],
            "notes": [
              "13 − 3.5 = 9.5 V",
              "13 − 3.5 = 9.5 V"
            ]
          },
          {
            "label": "Q2 · 次筛 VTH 驱动余量",
            "unit": "V",
            "isLoss": false,
            "isTotal": false,
            "values": [
              9.5,
              9.5
            ],
            "notes": [
              "13 − 3.5 = 9.5 V",
              "13 − 3.5 = 9.5 V"
            ]
          },
          {
            "label": "有效评估结温 TJ",
            "unit": "°C",
            "isLoss": false,
            "isTotal": false,
            "values": [
              85
            ],
            "notes": [
              "设定工作结温 85 °C",
              "设定工作结温 85 °C"
            ]
          },
          {
            "label": "目标输出功率",
            "unit": "W",
            "isLoss": false,
            "isTotal": false,
            "values": [
              299.988
            ],
            "notes": null
          },
          {
            "label": "理想输入电流（RMS，PF=1）",
            "unit": "A",
            "isLoss": false,
            "isTotal": false,
            "values": [
              2.60859
            ],
            "notes": null
          },
          {
            "label": "线电压峰顶每相占空比",
            "unit": "%",
            "isLoss": false,
            "isTotal": false,
            "values": [
              58.2988
            ],
            "notes": null
          },
          {
            "label": "每相高频电流纹波",
            "unit": "App",
            "isLoss": false,
            "isTotal": false,
            "values": [
              3.38622
            ],
            "notes": null
          },
          {
            "label": "预测输出纹波（模型值）",
            "unit": "mVpp",
            "isLoss": false,
            "isTotal": false,
            "values": [
              10201.8
            ],
            "notes": null
          },
          {
            "label": "纹波限额余量",
            "unit": "mV",
            "isLoss": false,
            "isTotal": false,
            "values": [
              1798.17
            ],
            "notes": null
          },
          {
            "label": "半工频 CCM 占比",
            "unit": "%",
            "isLoss": false,
            "isTotal": false,
            "values": [
              32.5
            ],
            "notes": null
          },
          {
            "label": "Q1 · 评估结温下导通电阻",
            "unit": "mΩ",
            "isLoss": false,
            "isTotal": false,
            "values": [
              304,
              243.2
            ],
            "notes": [
              "190 mΩ × 1.6 = 304 mΩ（由 25 °C(190 mΩ) 与 125 °C(380 mΩ) 线性插值，k=1.6）",
              "152 mΩ × 1.6 = 243.2 mΩ（由 25 °C(152 mΩ) 与 125 °C(304 mΩ) 线性插值，k=1.6）"
            ]
          },
          {
            "label": "Q2 · 评估结温下导通电阻",
            "unit": "mΩ",
            "isLoss": false,
            "isTotal": false,
            "values": [
              304,
              304
            ],
            "notes": [
              "190 mΩ × 1.6 = 304 mΩ（由 25 °C(190 mΩ) 与 125 °C(380 mΩ) 线性插值，k=1.6）",
              "190 mΩ × 1.6 = 304 mΩ（由 25 °C(190 mΩ) 与 125 °C(380 mΩ) 线性插值，k=1.6）"
            ]
          },
          {
            "label": "Q1 · 240 段平均开关时间（含 Lcsi）",
            "unit": "",
            "isLoss": false,
            "isTotal": false,
            "values": [
              "4.6061 / 32.865 ns",
              "4.6061 / 32.865 ns"
            ],
            "notes": [
              "4.6061 / 32.865 ns（Lcsi=0.5 nH，CCM 32.5%）",
              "4.6061 / 32.865 ns（Lcsi=0.5 nH，CCM 32.5%）"
            ]
          },
          {
            "label": "Q1 · 240 段开关沟道交叠（已扣关断 Eoss）",
            "unit": "W",
            "isLoss": false,
            "isTotal": false,
            "values": [
              1.73525,
              1.73663
            ],
            "notes": [
              "0.017429 + max(0, E_offVI − 7.5 µJ) × 200 kHz = 1.7353 W（未扣参考 3.0906 W）",
              "0.017429 + max(0, E_offVI − 7.5 µJ) × 200 kHz = 1.7366 W（未扣参考 3.092 W）"
            ]
          },
          {
            "label": "Q1 · 自身输出电容开通损耗（EOSS 优先）",
            "unit": "W",
            "isLoss": false,
            "isTotal": false,
            "values": [
              0.4875,
              0.4875
            ],
            "notes": [
              "mean(200 kHz × E_oss(V_on)) = 0.4875 W（手填 EOSS=7.5 µJ）",
              "mean(200 kHz × E_oss(V_on)) = 0.4875 W（手填 EOSS=7.5 µJ）"
            ]
          },
          {
            "label": "Q1 · 栅极驱动环路损耗",
            "unit": "W",
            "isLoss": false,
            "isTotal": false,
            "values": [
              0.1092,
              0.1092
            ],
            "notes": [
              "200 kHz × 13 V × 42 nC = 0.1092 W",
              "200 kHz × 13 V × 42 nC = 0.1092 W"
            ]
          },
          {
            "label": "Q2 · 240 段平均开关时间（含 Lcsi）",
            "unit": "",
            "isLoss": false,
            "isTotal": false,
            "values": [
              "4.6061 / 32.865 ns",
              "4.6061 / 32.865 ns"
            ],
            "notes": [
              "4.6061 / 32.865 ns（Lcsi=0.5 nH，CCM 32.5%）",
              "4.6061 / 32.865 ns（Lcsi=0.5 nH，CCM 32.5%）"
            ]
          },
          {
            "label": "Q2 · 240 段开关沟道交叠（已扣关断 Eoss）",
            "unit": "W",
            "isLoss": false,
            "isTotal": false,
            "values": [
              1.73525,
              1.73525
            ],
            "notes": [
              "0.017429 + max(0, E_offVI − 7.5 µJ) × 200 kHz = 1.7353 W（未扣参考 3.0906 W）",
              "0.017429 + max(0, E_offVI − 7.5 µJ) × 200 kHz = 1.7353 W（未扣参考 3.0906 W）"
            ]
          },
          {
            "label": "Q2 · 自身输出电容开通损耗（EOSS 优先）",
            "unit": "W",
            "isLoss": false,
            "isTotal": false,
            "values": [
              0.4875,
              0.4875
            ],
            "notes": [
              "mean(200 kHz × E_oss(V_on)) = 0.4875 W（手填 EOSS=7.5 µJ）",
              "mean(200 kHz × E_oss(V_on)) = 0.4875 W（手填 EOSS=7.5 µJ）"
            ]
          },
          {
            "label": "Q2 · 栅极驱动环路损耗",
            "unit": "W",
            "isLoss": false,
            "isTotal": false,
            "values": [
              0.1092,
              0.1092
            ],
            "notes": [
              "200 kHz × 13 V × 42 nC = 0.1092 W",
              "200 kHz × 13 V × 42 nC = 0.1092 W"
            ]
          },
          {
            "label": "Q1 · 单管已建模总损耗",
            "unit": "W",
            "isLoss": true,
            "isTotal": false,
            "values": [
              2.78359,
              2.69463
            ],
            "notes": [
              "通态 0.45163 + 交叠 1.7353 + 恢复 0 + 容性 0.4875 + 死区 0 + 驱动 0.1092 = 2.7836 W",
              "通态 0.36131 + 交叠 1.7366 + 恢复 0 + 容性 0.4875 + 死区 0 + 驱动 0.1092 = 2.6946 W"
            ]
          },
          {
            "label": "Q2 · 单管已建模总损耗",
            "unit": "W",
            "isLoss": true,
            "isTotal": false,
            "values": [
              2.78359,
              2.78359
            ],
            "notes": [
              "通态 0.45163 + 交叠 1.7353 + 恢复 0 + 容性 0.4875 + 死区 0 + 驱动 0.1092 = 2.7836 W",
              "通态 0.45163 + 交叠 1.7353 + 恢复 0 + 容性 0.4875 + 死区 0 + 驱动 0.1092 = 2.7836 W"
            ]
          },
          {
            "label": "方案 MOSFET 通态损耗小计",
            "unit": "W",
            "isLoss": true,
            "isTotal": false,
            "values": [
              0.90327,
              0.812943
            ],
            "notes": [
              "已计 2 / 2 只（TJ=85 °C）",
              "已计 2 / 2 只（TJ=85 °C）"
            ]
          },
          {
            "label": "方案 MOSFET 已建模总损耗",
            "unit": "W",
            "isLoss": true,
            "isTotal": true,
            "values": [
              5.56718,
              5.47822
            ],
            "notes": [
              "0.90327 + 4.6639 = 5.5672 W",
              "0.81294 + 4.6653 = 5.4782 W"
            ]
          }
        ]
      }
    },
    {
      "id": "llc-manual-zimy",
      "name": "LLC 390V→12V 25A 110kHz 半桥 ZVS 核验",
      "topology": "llc",
      "topologyLabel": "半桥 LLC",
      "savedAt": "2026-12-21T06:51:15.992Z",
      "operating": {
        "regime": 0,
        "tempMode": 0,
        "vin": 390,
        "vout": 12,
        "amps": 25,
        "limit": 120,
        "khz": 110,
        "ind": 55,
        "cap": 1330,
        "esr": 0,
        "ratio": 1,
        "extra": 24,
        "step": 1,
        "lm": 280,
        "nLlc": 16.5,
        "temp": 75,
        "gate": 10.5,
        "pgate": 10,
        "rgOn": 4.3,
        "rgOff": 1,
        "lCsi": 4,
        "dead": 310.4,
        "ton": null,
        "toff": null,
        "irms": null
      },
      "plans": [
        {
          "Q1": {
            "name": "自定义 N-MOS (600V 高压管)",
            "ch": "N",
            "bv": 600,
            "vgsPos": 20,
            "vgsNeg": -20,
            "vthMin": 2.5,
            "vthTyp": 3,
            "vthMax": 3.5,
            "r25": 190,
            "rHot": 380,
            "tHot": 125,
            "kManual": "",
            "rgInt": 2,
            "ciss": 1500,
            "crss": 12,
            "qg": 42,
            "qgd": 14,
            "vpl": "",
            "coss": 95,
            "vTest": 400,
            "qoss": 90,
            "eoss": 7.5,
            "qrr": 1800,
            "vsd": 0.9
          },
          "Q2": {
            "name": "自定义 N-MOS (600V 高压管)",
            "ch": "N",
            "bv": 600,
            "vgsPos": 20,
            "vgsNeg": -20,
            "vthMin": 2.5,
            "vthTyp": 3,
            "vthMax": 3.5,
            "r25": 190,
            "rHot": 380,
            "tHot": 125,
            "kManual": "",
            "rgInt": 2,
            "ciss": 1500,
            "crss": 12,
            "qg": 42,
            "qgd": 14,
            "vpl": "",
            "coss": 95,
            "vTest": 400,
            "qoss": 90,
            "eoss": 7.5,
            "qrr": 1800,
            "vsd": 0.9
          }
        },
        {
          "Q1": {
            "name": "自定义 N-MOS (600V 高压管) 低Rds候选",
            "ch": "N",
            "bv": 600,
            "vgsPos": 20,
            "vgsNeg": -20,
            "vthMin": 2.5,
            "vthTyp": 3,
            "vthMax": 3.5,
            "r25": 152,
            "rHot": 304,
            "tHot": 125,
            "kManual": "",
            "rgInt": 2,
            "ciss": 1500,
            "crss": 12,
            "qg": 42,
            "qgd": 14,
            "vpl": "",
            "coss": 95,
            "vTest": 400,
            "qoss": 90,
            "eoss": 7.5,
            "qrr": 1800,
            "vsd": 0.9
          },
          "Q2": {
            "name": "自定义 N-MOS (600V 高压管)",
            "ch": "N",
            "bv": 600,
            "vgsPos": 20,
            "vgsNeg": -20,
            "vthMin": 2.5,
            "vthTyp": 3,
            "vthMax": 3.5,
            "r25": 190,
            "rHot": 380,
            "tHot": 125,
            "kManual": "",
            "rgInt": 2,
            "ciss": 1500,
            "crss": 12,
            "qg": 42,
            "qgd": 14,
            "vpl": "",
            "coss": 95,
            "vTest": 400,
            "qoss": 90,
            "eoss": 7.5,
            "qrr": 1800,
            "vsd": 0.9
          }
        }
      ],
      "enabled": [
        true,
        true
      ],
      "lossSnapshot": {
        "effectiveTJ": 75,
        "tempMode": "TJ",
        "summary": "110 kHz · 目标 300 W",
        "status": "模型值在限额内：85.441 / 120 mVpp",
        "planSummaries": [
          {
            "plan": "方案 1",
            "enabled": true,
            "deviceNames": {
              "Q1": "自定义 N-MOS (600V 高压管)",
              "Q2": "自定义 N-MOS (600V 高压管)"
            },
            "screenFailed": false,
            "vthWarn": false,
            "conductionLossW": 1.04517,
            "totalLossW": 1.10989,
            "perFetLossW": {
              "Q1": 0.554943,
              "Q2": 0.554943
            }
          },
          {
            "plan": "方案 2",
            "enabled": true,
            "deviceNames": {
              "Q1": "自定义 N-MOS (600V 高压管) 低Rds候选",
              "Q2": "自定义 N-MOS (600V 高压管)"
            },
            "screenFailed": false,
            "vthWarn": false,
            "conductionLossW": 0.940653,
            "totalLossW": 1.00537,
            "perFetLossW": {
              "Q1": 0.450426,
              "Q2": 0.554943
            }
          }
        ],
        "rows": [
          {
            "label": "方案初筛结论（主筛 BV/VGS · 次筛 VTH）",
            "unit": "",
            "isLoss": false,
            "isTotal": false,
            "values": [
              "主筛与次筛均通过",
              "主筛与次筛均通过"
            ],
            "notes": null
          },
          {
            "label": "Q1 · 主筛 BV 耐压余量",
            "unit": "V",
            "isLoss": false,
            "isTotal": false,
            "values": [
              210,
              210
            ],
            "notes": [
              "600 − 390 = 210 V",
              "600 − 390 = 210 V"
            ]
          },
          {
            "label": "Q2 · 主筛 BV 耐压余量",
            "unit": "V",
            "isLoss": false,
            "isTotal": false,
            "values": [
              210,
              210
            ],
            "notes": [
              "600 − 390 = 210 V",
              "600 − 390 = 210 V"
            ]
          },
          {
            "label": "Q1 · 主筛 VGS 耐压余量",
            "unit": "V",
            "isLoss": false,
            "isTotal": false,
            "values": [
              9.5,
              9.5
            ],
            "notes": [
              "min(20 − 10.5, -10.5 − (-20)) = 9.5 V（隔离双极驱动 ±10.5 V）",
              "min(20 − 10.5, -10.5 − (-20)) = 9.5 V（隔离双极驱动 ±10.5 V）"
            ]
          },
          {
            "label": "Q2 · 主筛 VGS 耐压余量",
            "unit": "V",
            "isLoss": false,
            "isTotal": false,
            "values": [
              9.5,
              9.5
            ],
            "notes": [
              "min(20 − 10.5, -10.5 − (-20)) = 9.5 V（隔离双极驱动 ±10.5 V）",
              "min(20 − 10.5, -10.5 − (-20)) = 9.5 V（隔离双极驱动 ±10.5 V）"
            ]
          },
          {
            "label": "Q1 · 次筛 VTH 驱动余量",
            "unit": "V",
            "isLoss": false,
            "isTotal": false,
            "values": [
              7,
              7
            ],
            "notes": [
              "10.5 − 3.5 = 7 V",
              "10.5 − 3.5 = 7 V"
            ]
          },
          {
            "label": "Q2 · 次筛 VTH 驱动余量",
            "unit": "V",
            "isLoss": false,
            "isTotal": false,
            "values": [
              7,
              7
            ],
            "notes": [
              "10.5 − 3.5 = 7 V",
              "10.5 − 3.5 = 7 V"
            ]
          },
          {
            "label": "有效评估结温 TJ",
            "unit": "°C",
            "isLoss": false,
            "isTotal": false,
            "values": [
              75
            ],
            "notes": [
              "设定工作结温 75 °C",
              "设定工作结温 75 °C"
            ]
          },
          {
            "label": "目标输出功率",
            "unit": "W",
            "isLoss": false,
            "isTotal": false,
            "values": [
              300
            ],
            "notes": null
          },
          {
            "label": "理想输入电流",
            "unit": "A",
            "isLoss": false,
            "isTotal": false,
            "values": [
              0.769231
            ],
            "notes": null
          },
          {
            "label": "串联谐振频率",
            "unit": "kHz",
            "isLoss": false,
            "isTotal": false,
            "values": [
              138.527
            ],
            "notes": null
          },
          {
            "label": "工作频率 / 串联谐振频率",
            "unit": "倍",
            "isLoss": false,
            "isTotal": false,
            "values": [
              0.794071
            ],
            "notes": null
          },
          {
            "label": "单管原边全周期有效值",
            "unit": "Arms",
            "isLoss": false,
            "isTotal": false,
            "values": [
              1.35412
            ],
            "notes": null
          },
          {
            "label": "半周期输出电容充放电纹波上界",
            "unit": "mVpp",
            "isLoss": false,
            "isTotal": false,
            "values": [
              85.4409
            ],
            "notes": null
          },
          {
            "label": "纹波限额余量",
            "unit": "mV",
            "isLoss": false,
            "isTotal": false,
            "values": [
              34.5591
            ],
            "notes": null
          },
          {
            "label": "Q1 · 评估结温下导通电阻",
            "unit": "mΩ",
            "isLoss": false,
            "isTotal": false,
            "values": [
              285,
              228
            ],
            "notes": [
              "190 mΩ × 1.5 = 285 mΩ（由 25 °C(190 mΩ) 与 125 °C(380 mΩ) 线性插值，k=1.5）",
              "152 mΩ × 1.5 = 228 mΩ（由 25 °C(152 mΩ) 与 125 °C(304 mΩ) 线性插值，k=1.5）"
            ]
          },
          {
            "label": "Q2 · 评估结温下导通电阻",
            "unit": "mΩ",
            "isLoss": false,
            "isTotal": false,
            "values": [
              285,
              285
            ],
            "notes": [
              "190 mΩ × 1.5 = 285 mΩ（由 25 °C(190 mΩ) 与 125 °C(380 mΩ) 线性插值，k=1.5）",
              "190 mΩ × 1.5 = 285 mΩ（由 25 °C(190 mΩ) 与 125 °C(380 mΩ) 线性插值，k=1.5）"
            ]
          },
          {
            "label": "Q1 · 替代算法：ZVS 电容缓冲关断 + ZVS 驱动损耗",
            "unit": "W",
            "isLoss": false,
            "isTotal": false,
            "values": [
              0.0323578,
              0.0323578
            ],
            "notes": [
              "110 kHz × 1.5828² × (0.84094 ns)² / (24×455.73 pF) + 驱动 0.03234 W = 0.032358 W（线性上界 0.12641 W）",
              "110 kHz × 1.5828² × (0.84094 ns)² / (24×455.73 pF) + 驱动 0.03234 W = 0.032358 W（线性上界 0.12644 W）"
            ]
          },
          {
            "label": "Q2 · 替代算法：ZVS 电容缓冲关断 + ZVS 驱动损耗",
            "unit": "W",
            "isLoss": false,
            "isTotal": false,
            "values": [
              0.0323578,
              0.0323578
            ],
            "notes": [
              "110 kHz × 1.5828² × (0.84094 ns)² / (24×455.73 pF) + 驱动 0.03234 W = 0.032358 W（线性上界 0.12641 W）",
              "110 kHz × 1.5828² × (0.84094 ns)² / (24×455.73 pF) + 驱动 0.03234 W = 0.032358 W（线性上界 0.12641 W）"
            ]
          },
          {
            "label": "半桥 ZVS 换流裕量（死区可用电荷 / 两管需求）",
            "unit": "",
            "isLoss": false,
            "isTotal": false,
            "values": [
              "491.3 / 177.74 nC（满足 ZVS（2.76×））",
              "491.3 / 177.74 nC（满足 ZVS（2.76×））"
            ],
            "notes": [
              "1.5828 A × 310.4 ns / (88.868 + 88.868) nC = 2.76×",
              "1.5828 A × 310.4 ns / (88.868 + 88.868) nC = 2.76×"
            ]
          },
          {
            "label": "Q1 · 单管已建模总损耗",
            "unit": "W",
            "isLoss": true,
            "isTotal": false,
            "values": [
              0.554943,
              0.450426
            ],
            "notes": [
              "通态 0.52259 + 交叠 0.000017818 + 恢复 0 + 容性 0 + 死区 0 + 驱动 0.03234 = 0.55494 W",
              "通态 0.41807 + 交叠 0.000017818 + 恢复 0 + 容性 0 + 死区 0 + 驱动 0.03234 = 0.45043 W"
            ]
          },
          {
            "label": "Q2 · 单管已建模总损耗",
            "unit": "W",
            "isLoss": true,
            "isTotal": false,
            "values": [
              0.554943,
              0.554943
            ],
            "notes": [
              "通态 0.52259 + 交叠 0.000017818 + 恢复 0 + 容性 0 + 死区 0 + 驱动 0.03234 = 0.55494 W",
              "通态 0.52259 + 交叠 0.000017818 + 恢复 0 + 容性 0 + 死区 0 + 驱动 0.03234 = 0.55494 W"
            ]
          },
          {
            "label": "方案 MOSFET 通态损耗小计",
            "unit": "W",
            "isLoss": true,
            "isTotal": false,
            "values": [
              1.04517,
              0.940653
            ],
            "notes": [
              "已计 2 / 2 只（TJ=75 °C）",
              "已计 2 / 2 只（TJ=75 °C）"
            ]
          },
          {
            "label": "方案 MOSFET 已建模总损耗",
            "unit": "W",
            "isLoss": true,
            "isTotal": true,
            "values": [
              1.10989,
              1.00537
            ],
            "notes": [
              "1.0452 + 0.064716 = 1.1099 W",
              "0.94065 + 0.064716 = 1.0054 W"
            ]
          }
        ]
      }
    }
  ]
};
