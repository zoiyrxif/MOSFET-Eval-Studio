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
package ch.technokrat.gecko.geckocircuits.circuit.circuitcomponents;

import ch.technokrat.gecko.geckocircuits.circuit.CachedMatrix;
import java.io.*;
import java.nio.file.*;
import java.util.*;

/**
 * Parameterized 7-topology GeckoCIRCUITS 1.0 MNA live runner for MOSFET Eval Studio Stage 3.
 * Uses unmodified GeckoCIRCUITS IdealSwitchCalculator, InductorCalculator, CapacitorCalculator,
 * and CachedMatrix LU solver.
 *
 * CLI args:
 *   topo vin vout iload fs_kHz L_uH C_uF rOn_mOhm dead_ns extra1 extra2 outDir
 *
 * extra1 / extra2 per topology:
 *   buck:    rOnLS_mOhm, esr_mOhm
 *   bq:      boostFlag(0=auto,1=buck,2=boost), dcr_mOhm
 *   fly:     turnsRatio_NpNs, esr_mOhm
 *   forward: turnsRatio_NsNp, Lm_uH
 *   pfc:     fLine_Hz, esr120_Ohm
 *   llc:     Cr_nF, Lm_uH (nTurns fixed or derived from extra3 if given)
 *   load:    rSense_mOhm, pLim_W
 */
public class ParameterizedGeckoRunner {

    static void stampG(double[][] a, int n, int m, double g) {
        if (n > 0) a[n][n] += g;
        if (m > 0) a[m][m] += g;
        if (n > 0 && m > 0) { a[n][m] -= g; a[m][n] -= g; }
    }

    static void stampI(double[] b, int from, int to, double current) {
        if (from > 0) b[from] -= current;
        if (to > 0) b[to] += current;
    }

    static void fixVoltage(double[][] a, double[] b, int node, double v) {
        Arrays.fill(a[node], 0.0);
        a[node][node] = 1.0;
        b[node] = v;
    }

    static CapacitorCalculator makeCap(double cVal, int nPos, int nNeg) {
        CapacitorCircuit cc = new CapacitorCircuit();
        cc._capacitance.setValueWithoutUndo(cVal);
        CapacitorCalculator cap = new CapacitorCalculator(cc);
        cap.matrixIndices = new int[]{nPos, nNeg};
        return cap;
    }

    static IdealSwitchCalculator makeSw(int nPos, int nNeg, double rOn) {
        IdealSwitchCalculator sw = new IdealSwitchCalculator(new IdealSwitch());
        sw.matrixIndices = new int[]{nPos, nNeg};
        sw.setROn(Math.max(1e-5, rOn));
        sw.setROff(1e9);
        return sw;
    }

    static String toJson(Object obj) {
        if (obj == null) return "null";
        if (obj instanceof String) return "\"" + ((String) obj).replace("\\", "\\\\").replace("\"", "\\\"") + "\"";
        if (obj instanceof Number || obj instanceof Boolean) return obj.toString();
        if (obj instanceof Map) {
            StringBuilder sb = new StringBuilder("{");
            boolean first = true;
            for (Map.Entry<?, ?> e : ((Map<?, ?>) obj).entrySet()) {
                if (!first) sb.append(",");
                first = false;
                sb.append(toJson(e.getKey().toString())).append(":").append(toJson(e.getValue()));
            }
            return sb.append("}").toString();
        }
        if (obj instanceof List) {
            StringBuilder sb = new StringBuilder("[");
            boolean first = true;
            for (Object x : (List<?>) obj) {
                if (!first) sb.append(",");
                first = false;
                sb.append(toJson(x));
            }
            return sb.append("]").toString();
        }
        return toJson(obj.toString());
    }

    // 1. Sync Buck (Q1 HS + Q2 LS + dead-time body diode + L + Co + ESR)
    static double[] buckCycle(double vin, double vo, double iload, double fs, double L, double C,
                              double rHS, double rLS, double td, double esr,
                              double i0, double v0, double duty, int mesh, PrintWriter out, double[] m) {
        final double dcr = 0.0005, vfBody = 0.78;
        IdealSwitchCalculator q1 = makeSw(1, 2, rHS), q2 = makeSw(2, 0, rLS);
        CapacitorCalculator cap = makeCap(C, 4, 0);
        double[] u = {0, vin, 0, v0, v0};
        cap.updateHistory(u);
        double i = i0, t = 0, vMean = 0, iPk = -1e9, iVal = 1e9, vMin = 1e9, vMax = -1e9;
        double q1Sq = 0, q2Sq = 0, pDead = 0, pDcr = 0;
        double tOn = Math.max(2 * td, duty / fs);
        double tOff = Math.max(2 * td, (1.0 - duty) / fs - 2.0 * td);
        double[] dur = {tOn, td, tOff, td};

        for (int mode = 0; mode < 4; mode++) {
            int n = Math.max(6, (int) Math.ceil(dur[mode] * fs * mesh));
            double dt = dur[mode] / n;
            for (int s = 0; s < n; s++) {
                boolean hs = (mode == 0), ls = (mode == 2), dead = (mode == 1 || mode == 3);
                q1.setROn(rHS); q1.setGateSignal(hs);
                if (ls) { q2.setROn(rLS); q2.setGateSignal(true); }
                else if (dead && i > 0) { q2.setROn(vfBody / Math.max(i, 0.05)); q2.setGateSignal(true); }
                else if (dead && i < 0) { q1.setROn(vfBody / Math.max(-i, 0.05)); q1.setGateSignal(true); q2.setGateSignal(false); }
                else { q2.setGateSignal(false); }

                double[][] a = new double[5][5]; double[] b = new double[5];
                q1.stampMatrixA(a, dt); q2.stampMatrixA(a, dt);
                double gL = dt / (L + dcr * dt);
                stampG(a, 2, 3, gL); stampI(b, 2, 3, i * L / (L + dcr * dt));
                cap.stampMatrixA(a, dt); cap.stampVectorB(b, t, dt);
                stampG(a, 3, 4, 1.0 / Math.max(1e-5, esr));
                a[3][3] += iload / vo;
                fixVoltage(a, b, 1, vin);

                CachedMatrix lu = new CachedMatrix(a); lu.initLUDecomp(); u = lu.solve(b);
                i = (L * i + (u[2] - u[3]) * dt) / (L + dcr * dt);
                cap.calculateCurrent(u, dt, t); cap.updateHistory(u);
                q1.updateHistory(u); q2.updateHistory(u);

                double wDt = dt * fs;
                if (hs) q1Sq += i * i * wDt;
                else if (ls) q2Sq += i * i * wDt;
                else pDead += Math.abs(i) * vfBody * wDt;
                pDcr += i * i * dcr * wDt;
                vMean += u[3] * wDt;
                iPk = Math.max(iPk, i); iVal = Math.min(iVal, i);
                vMax = Math.max(vMax, u[3]); vMin = Math.min(vMin, u[3]);
                t += dt;
                if (out != null) {
                    out.printf(Locale.ROOT, "%.9e,%.6f,%.6f,%.6f,%.6f,%.6f%n",
                        t, u[2], i, u[3], hs ? i : 0.0, ls ? i : 0.0);
                }
            }
        }
        if (m != null) {
            m[0] = duty * 100.0; m[1] = iPk; m[2] = iVal; m[3] = (vMax - vMin) * 1000.0;
            m[4] = Math.sqrt(q1Sq); m[5] = Math.sqrt(q2Sq);
            m[6] = q1Sq * rHS + q2Sq * rLS; m[7] = pDead; m[8] = pDcr;
            m[9] = Math.abs(i - i0) * 1000.0;
        }
        return new double[]{i - i0, u[4] - v0, vMean - vo};
    }

    static Map<String, Object> simBuck(Path outDir, double vin, double vo, double iload, double fs, double L, double C,
                                       double rHS, double rLS, double td, double esr) throws Exception {
        double d0 = Math.max(0.05, Math.min(0.92, vo / vin));
        double dI = (vin - vo) * d0 / (L * fs);
        double[] x = {iload - 0.5 * dI, vo, d0}, eps = {1e-3, 1e-4, 1e-5};
        for (int it = 0; it < 12; it++) {
            double[] r = buckCycle(vin, vo, iload, fs, L, C, rHS, rLS, td, esr, x[0], x[1], x[2], 512, null, null);
            if (Math.abs(r[0]) < 1e-6 && Math.abs(r[1]) < 1e-8 && Math.abs(r[2]) < 1e-7) break;
            double[][] J = new double[4][4]; double[] b = {0, -r[0], -r[1], -r[2]};
            for (int k = 0; k < 3; k++) {
                double[] z = x.clone(); z[k] += eps[k];
                double[] rz = buckCycle(vin, vo, iload, fs, L, C, rHS, rLS, td, esr, z[0], z[1], z[2], 512, null, null);
                for (int j = 0; j < 3; j++) J[j + 1][k + 1] = (rz[j] - r[j]) / eps[k];
            }
            CachedMatrix lu = new CachedMatrix(J); lu.initLUDecomp(); double[] dx = lu.solve(b);
            for (int k = 0; k < 3; k++) x[k] += dx[k + 1];
            x[2] = Math.max(0.03, Math.min(0.95, x[2]));
        }
        double[] m = new double[10];
        try (PrintWriter w = new PrintWriter(Files.newBufferedWriter(outDir.resolve("wave.csv")))) {
            w.println("t_s,vSW_V,iL_A,vOut_V,iQ1_A,iQ2_A");
            buckCycle(vin, vo, iload, fs, L, C, rHS, rLS, td, esr, x[0], x[1], x[2], 1024, w, m);
        }
        Map<String, Object> res = new LinkedHashMap<>();
        res.put("topology", "buck"); res.put("fs_kHz", fs / 1e3); res.put("duty_pct", m[0]);
        res.put("iL_peak_A", m[1]); res.put("iL_valley_A", m[2]); res.put("vout_ripple_mVpp", m[3]);
        res.put("rms_A", Map.of("Q1", m[4], "Q2", m[5]));
        res.put("p_mos_cond_W", m[6]); res.put("p_dead_W", m[7]); res.put("p_ind_dcr_W", m[8]);
        res.put("period_residual_mA", m[9]); res.put("csv", "wave.csv");
        return res;
    }

    // 2. NVDC 4-Switch Buck-Boost
    static double[] nvdcCycle(boolean boost, double vin, double vo, double iload, double fs, double L, double C,
                              double rOn, double td, double dcr, double i0, double v0, double duty, int mesh,
                              PrintWriter out, double[] m) {
        final double vfBody = 0.75;
        IdealSwitchCalculator q1 = makeSw(1, 2, rOn), q2 = makeSw(2, 0, rOn);
        IdealSwitchCalculator q3 = makeSw(3, 0, rOn), q4 = makeSw(3, 4, rOn);
        CapacitorCalculator cap = makeCap(C, 4, 0);
        double[] u = {0, vin, boost ? vin : 0, boost ? 0 : v0, v0};
        cap.updateHistory(u);
        double i = i0, t = 0, vMean = 0, iPk = -1e9, iVal = 1e9, vMin = 1e9, vMax = -1e9;
        double[] qSq = new double[4]; double pDead = 0, pDcr = 0;
        double tOn = Math.max(2 * td, duty / fs), tOff = Math.max(2 * td, (1.0 - duty) / fs - 2.0 * td);
        double[] dur = {tOn, td, tOff, td};
        for (int mode = 0; mode < 4; mode++) {
            int n = Math.max(6, (int) Math.ceil(dur[mode] * fs * mesh)); double dt = dur[mode] / n;
            for (int s = 0; s < n; s++) {
                boolean active = (mode == 0), free = (mode == 2), dead = (mode == 1 || mode == 3);
                if (!boost) {
                    q4.setROn(rOn); q4.setGateSignal(true); q3.setGateSignal(false);
                    q1.setROn(rOn); q1.setGateSignal(active);
                    if (free) { q2.setROn(rOn); q2.setGateSignal(true); }
                    else if (dead && i > 0) { q2.setROn(vfBody / Math.max(i, 0.05)); q2.setGateSignal(true); }
                    else { q2.setGateSignal(false); }
                } else {
                    q1.setROn(rOn); q1.setGateSignal(true); q2.setGateSignal(false);
                    q3.setROn(rOn); q3.setGateSignal(active);
                    if (free) { q4.setROn(rOn); q4.setGateSignal(true); }
                    else if (dead && i > 0) { q4.setROn(vfBody / Math.max(i, 0.05)); q4.setGateSignal(true); }
                    else { q4.setGateSignal(false); }
                }
                double[][] a = new double[5][5]; double[] b = new double[5];
                q1.stampMatrixA(a, dt); q2.stampMatrixA(a, dt); q3.stampMatrixA(a, dt); q4.stampMatrixA(a, dt);
                double gL = dt / (L + dcr * dt);
                stampG(a, 2, 3, gL); stampI(b, 2, 3, i * L / (L + dcr * dt));
                cap.stampMatrixA(a, dt); cap.stampVectorB(b, t, dt);
                a[4][4] += iload / vo;
                fixVoltage(a, b, 1, vin);
                CachedMatrix lu = new CachedMatrix(a); lu.initLUDecomp(); u = lu.solve(b);
                i = (L * i + (u[2] - u[3]) * dt) / (L + dcr * dt);
                cap.calculateCurrent(u, dt, t); cap.updateHistory(u);
                q1.updateHistory(u); q2.updateHistory(u); q3.updateHistory(u); q4.updateHistory(u);
                double wDt = dt * fs;
                if (!dead) {
                    qSq[0] += q1.getCurrent() * q1.getCurrent() * wDt;
                    qSq[1] += q2.getCurrent() * q2.getCurrent() * wDt;
                    qSq[2] += q3.getCurrent() * q3.getCurrent() * wDt;
                    qSq[3] += q4.getCurrent() * q4.getCurrent() * wDt;
                } else {
                    if (!boost) { qSq[3] += q4.getCurrent() * q4.getCurrent() * wDt; pDead += Math.abs(q2.getCurrent()) * vfBody * wDt; }
                    else { qSq[0] += q1.getCurrent() * q1.getCurrent() * wDt; pDead += Math.abs(q4.getCurrent()) * vfBody * wDt; }
                }
                pDcr += i * i * dcr * wDt; vMean += u[4] * wDt;
                iPk = Math.max(iPk, i); iVal = Math.min(iVal, i);
                vMax = Math.max(vMax, u[4]); vMin = Math.min(vMin, u[4]);
                t += dt;
                if (out != null) {
                    out.printf(Locale.ROOT, "%.9e,%.6f,%.6f,%.6f,%.6f,%.6f%n",
                        t, i, boost ? u[3] : u[2], u[4], boost ? q4.getCurrent() : i, q1.getCurrent());
                }
            }
        }
        if (m != null) {
            m[0] = duty * 100.0; m[1] = iPk; m[2] = iVal; m[3] = (vMax - vMin) * 1000.0;
            m[4] = Math.sqrt(qSq[0]); m[5] = Math.sqrt(qSq[1]); m[6] = Math.sqrt(qSq[2]); m[7] = Math.sqrt(qSq[3]);
            m[8] = (qSq[0] + qSq[1] + qSq[2] + qSq[3]) * rOn; m[9] = pDead; m[10] = pDcr;
            m[11] = Math.abs(i - i0) * 1000.0;
        }
        return new double[]{i - i0, u[4] - v0, vMean - vo};
    }

    static Map<String, Object> simNVDC(Path outDir, double vin, double vo, double iload, double fs, double L, double C,
                                       double rOn, double td, double dcr) throws Exception {
        boolean boost = vin < vo;
        double d0 = boost ? Math.max(0.05, 1.0 - vin / vo) : Math.min(0.92, vo / vin);
        double iAvg = boost ? (vo * iload / vin) : iload;
        double[] x = {Math.max(0.05, iAvg - 0.4), vo, d0}, eps = {1e-3, 1e-4, 1e-5};
        for (int it = 0; it < 12; it++) {
            double[] r = nvdcCycle(boost, vin, vo, iload, fs, L, C, rOn, td, dcr, x[0], x[1], x[2], 512, null, null);
            if (Math.abs(r[0]) < 1e-6 && Math.abs(r[1]) < 1e-8 && Math.abs(r[2]) < 1e-7) break;
            double[][] J = new double[4][4]; double[] b = {0, -r[0], -r[1], -r[2]};
            for (int k = 0; k < 3; k++) {
                double[] z = x.clone(); z[k] += eps[k];
                double[] rz = nvdcCycle(boost, vin, vo, iload, fs, L, C, rOn, td, dcr, z[0], z[1], z[2], 512, null, null);
                for (int j = 0; j < 3; j++) J[j + 1][k + 1] = (rz[j] - r[j]) / eps[k];
            }
            CachedMatrix lu = new CachedMatrix(J); lu.initLUDecomp(); double[] dx = lu.solve(b);
            for (int k = 0; k < 3; k++) x[k] += dx[k + 1];
            x[2] = Math.max(0.04, Math.min(0.94, x[2]));
        }
        double[] m = new double[12];
        try (PrintWriter w = new PrintWriter(Files.newBufferedWriter(outDir.resolve("wave.csv")))) {
            w.println("t_s,iL_A,vSW_V,vOut_V,iSys_A,iQ1_A");
            nvdcCycle(boost, vin, vo, iload, fs, L, C, rOn, td, dcr, x[0], x[1], x[2], 1024, w, m);
        }
        Map<String, Object> res = new LinkedHashMap<>();
        res.put("topology", "bq"); res.put("mode", boost ? "Boost" : "Buck");
        res.put("fs_kHz", fs / 1e3); res.put("duty_pct", m[0]);
        res.put("iL_peak_A", m[1]); res.put("iL_valley_A", m[2]); res.put("vout_ripple_mVpp", m[3]);
        res.put("rms_A", Map.of("Q1", m[4], "Q2", m[5], "Q3", m[6], "Q4", m[7]));
        res.put("p_mos_cond_W", m[8]); res.put("p_dead_W", m[9]); res.put("p_ind_dcr_W", m[10]);
        res.put("period_residual_mA", m[11]); res.put("csv", "wave.csv");
        return res;
    }

    // 3. Non-Sync Flyback
    static double[] flyCycle(double vin, double vo, double iload, double fs, double Lp, double C,
                             double rQ1, double nTurns, double esr, double im0, double v0, double duty,
                             int mesh, PrintWriter out, double[] m) {
        final double rSense = 0.020, rPri = 0.025, vfSec = 0.55, rSec = 0.030;
        IdealSwitchCalculator q1 = makeSw(2, 0, rQ1 + rSense);
        CapacitorCalculator cap = makeCap(C, 4, 0);
        double[] u = {0, vin, vin, v0, v0}; cap.updateHistory(u);
        double im = im0, t = 0, vMean = 0, iPk = 0, iVal = 1e9, vMin = 1e9, vMax = -1e9, q1Sq = 0, pSec = 0, vFlat = 0;
        int nOn = Math.max(16, (int) Math.ceil(duty * mesh)), nOff = Math.max(16, mesh - nOn);
        double dtOn = (duty / fs) / nOn, dtOff = ((1.0 - duty) / fs) / nOff;
        for (int phase = 0; phase < 2; phase++) {
            int steps = (phase == 0) ? nOn : nOff; double dt = (phase == 0) ? dtOn : dtOff;
            for (int s = 0; s < steps; s++) {
                boolean on = (phase == 0); q1.setGateSignal(on);
                double[][] a = new double[5][5]; double[] b = new double[5];
                q1.stampMatrixA(a, dt); cap.stampMatrixA(a, dt); cap.stampVectorB(b, t, dt);
                stampG(a, 3, 4, 1.0 / Math.max(1e-4, esr)); a[3][3] += iload / vo;
                double iPri = 0, iSec = 0, vDrain = vin;
                if (on) {
                    double gL = dt / (Lp + rPri * dt);
                    stampG(a, 1, 2, gL); stampI(b, 1, 2, im * Lp / (Lp + rPri * dt));
                    fixVoltage(a, b, 1, vin);
                    CachedMatrix lu = new CachedMatrix(a); lu.initLUDecomp(); u = lu.solve(b);
                    im = (Lp * im + (u[1] - u[2]) * dt) / (Lp + rPri * dt);
                    iPri = im; vDrain = u[2];
                } else {
                    fixVoltage(a, b, 1, vin);
                    if (im > 1e-6) {
                        double denom = Lp + nTurns * nTurns * rSec * dt;
                        a[3][3] += (nTurns * nTurns * dt) / denom;
                        b[3] += nTurns * (Lp * im - nTurns * vfSec * dt) / denom;
                        fixVoltage(a, b, 2, vin + nTurns * (u[3] + vfSec));
                        CachedMatrix lu = new CachedMatrix(a); lu.initLUDecomp(); u = lu.solve(b);
                        double imNext = (Lp * im - nTurns * (u[3] + vfSec) * dt) / denom;
                        if (imNext <= 0) { im = 0; iSec = 0; vDrain = vin; }
                        else { im = imNext; iSec = nTurns * im; vDrain = vin + nTurns * (u[3] + vfSec + rSec * iSec); vFlat = Math.max(vFlat, vDrain); }
                    } else {
                        im = 0; fixVoltage(a, b, 2, vin);
                        CachedMatrix lu = new CachedMatrix(a); lu.initLUDecomp(); u = lu.solve(b);
                    }
                }
                cap.calculateCurrent(u, dt, t); cap.updateHistory(u); q1.updateHistory(u);
                double wDt = dt * fs; q1Sq += iPri * iPri * wDt; pSec += (iSec * vfSec + iSec * iSec * rSec) * wDt;
                vMean += u[3] * wDt; iPk = Math.max(iPk, im); iVal = Math.min(iVal, im);
                vMax = Math.max(vMax, u[3]); vMin = Math.min(vMin, u[3]); t += dt;
                if (out != null) out.printf(Locale.ROOT, "%.9e,%.6f,%.6f,%.6f,%.6f,%.6f%n", t, im, iPri, iSec, vDrain, u[3]);
            }
        }
        if (m != null) {
            m[0] = duty * 100.0; m[1] = iPk; m[2] = iVal; m[3] = (vMax - vMin) * 1000.0;
            m[4] = Math.sqrt(q1Sq); m[5] = q1Sq * rQ1; m[6] = pSec; m[7] = vFlat; m[8] = Math.abs(im - im0) * 1000.0;
        }
        return new double[]{im - im0, u[4] - v0, vMean - vo};
    }

    static Map<String, Object> simFly(Path outDir, double vin, double vo, double iload, double fs, double Lp, double C,
                                      double rQ1, double nTurns, double esr) throws Exception {
        double d0 = (nTurns * (vo + 0.55)) / (vin + nTurns * (vo + 0.55));
        double[] x = {0.2, vo, d0}, eps = {1e-3, 1e-4, 1e-5};
        for (int it = 0; it < 16; it++) {
            double[] r = flyCycle(vin, vo, iload, fs, Lp, C, rQ1, nTurns, esr, x[0], x[1], x[2], 512, null, null);
            if (Math.abs(r[0]) < 1e-6 && Math.abs(r[1]) < 1e-7 && Math.abs(r[2]) < 1e-6) break;
            double[][] J = new double[4][4]; double[] b = {0, -r[0], -r[1], -r[2]};
            for (int k = 0; k < 3; k++) {
                double[] z = x.clone(); z[k] += eps[k];
                double[] rz = flyCycle(vin, vo, iload, fs, Lp, C, rQ1, nTurns, esr, z[0], z[1], z[2], 512, null, null);
                for (int j = 0; j < 3; j++) J[j + 1][k + 1] = (rz[j] - r[j]) / eps[k];
            }
            CachedMatrix lu = new CachedMatrix(J); lu.initLUDecomp(); double[] dx = lu.solve(b);
            for (int k = 0; k < 3; k++) x[k] += 0.8 * dx[k + 1];
            x[0] = Math.max(0.0, x[0]); x[2] = Math.max(0.05, Math.min(0.85, x[2]));
        }
        double[] m = new double[9];
        try (PrintWriter w = new PrintWriter(Files.newBufferedWriter(outDir.resolve("wave.csv")))) {
            w.println("t_s,im_A,iQ1_A,iSec_A,vDrain_V,vOut_V");
            flyCycle(vin, vo, iload, fs, Lp, C, rQ1, nTurns, esr, x[0], x[1], x[2], 1024, w, m);
        }
        Map<String, Object> res = new LinkedHashMap<>();
        res.put("topology", "fly"); res.put("mode", m[2] < 1e-3 ? "DCM" : "CCM");
        res.put("fs_kHz", fs / 1e3); res.put("duty_pct", m[0]);
        res.put("iL_peak_A", m[1]); res.put("iL_valley_A", m[2]); res.put("vout_ripple_mVpp", m[3]);
        res.put("v_reflected_V", m[7]); res.put("rms_A", Map.of("Q1", m[4]));
        res.put("p_mos_cond_W", m[5]); res.put("p_sec_diode_W", m[6]);
        res.put("period_residual_mA", m[8]); res.put("csv", "wave.csv");
        return res;
    }

    // 4. Active-Clamp Forward
    static double[] fwdCycle(double vin, double vo, double iload, double fs, double Lo, double Co,
                             double rQ1, double nSecPri, double Lm, double iLo0, double v0, double duty,
                             int mesh, PrintWriter out, double[] m) {
        final double dcrLo = 0.0051, rFree = rQ1, rPri = rQ1, rClamp = 0.24;
        double vSecSrc = nSecPri * vin;
        IdealSwitchCalculator qRect = makeSw(1, 2, rQ1 + 0.5 * rPri * nSecPri * nSecPri);
        IdealSwitchCalculator qFree = makeSw(2, 0, 0.5 * rFree);
        CapacitorCalculator cap = makeCap(Co, 3, 0);
        double[] u = {0, vSecSrc, 0, v0}; cap.updateHistory(u);
        double iLo = iLo0, t = 0, vMean = 0, iPk = -1e9, iVal = 1e9, vMin = 1e9, vMax = -1e9;
        double q1Sq = 0, q2Sq = 0, q4Sq = 0, q6Sq = 0, pDcr = 0;
        double imPp = vin * duty / (Lm * fs), vClamp = vin / Math.max(0.05, 1.0 - duty);
        int nOn = Math.max(16, (int) Math.ceil(duty * mesh)), nOff = Math.max(16, mesh - nOn);
        double dtOn = (duty / fs) / nOn, dtOff = ((1.0 - duty) / fs) / nOff;
        for (int phase = 0; phase < 2; phase++) {
            int steps = (phase == 0) ? nOn : nOff; double dt = (phase == 0) ? dtOn : dtOff;
            for (int s = 0; s < steps; s++) {
                boolean on = (phase == 0); qRect.setGateSignal(on); qFree.setGateSignal(!on);
                double[][] a = new double[4][4]; double[] b = new double[4];
                qRect.stampMatrixA(a, dt); qFree.stampMatrixA(a, dt);
                double gL = dt / (Lo + dcrLo * dt);
                stampG(a, 2, 3, gL); stampI(b, 2, 3, iLo * Lo / (Lo + dcrLo * dt));
                cap.stampMatrixA(a, dt); cap.stampVectorB(b, t, dt); a[3][3] += iload / vo;
                fixVoltage(a, b, 1, on ? vSecSrc : 0.0);
                CachedMatrix lu = new CachedMatrix(a); lu.initLUDecomp(); u = lu.solve(b);
                iLo = (Lo * iLo + (u[2] - u[3]) * dt) / (Lo + dcrLo * dt);
                cap.calculateCurrent(u, dt, t); cap.updateHistory(u); qRect.updateHistory(u); qFree.updateHistory(u);
                double frac = (s + 0.5) / steps;
                double im = on ? (-0.5 * imPp + imPp * frac) : (0.5 * imPp - imPp * frac);
                double iQ1 = on ? iLo : 0.0, iQ2 = on ? 0.0 : 0.5 * iLo, iQ4 = on ? 0.5 * (nSecPri * iLo + im) : 0.0, iQ6 = on ? 0.0 : im;
                double wDt = dt * fs;
                q1Sq += iQ1 * iQ1 * wDt; q2Sq += iQ2 * iQ2 * wDt; q4Sq += iQ4 * iQ4 * wDt; q6Sq += iQ6 * iQ6 * wDt;
                pDcr += iLo * iLo * dcrLo * wDt; vMean += u[3] * wDt;
                iPk = Math.max(iPk, iLo); iVal = Math.min(iVal, iLo); vMax = Math.max(vMax, u[3]); vMin = Math.min(vMin, u[3]);
                t += dt;
                if (out != null) out.printf(Locale.ROOT, "%.9e,%.6f,%.6f,%.6f,%.6f,%.6f%n", t, iLo, im, on ? iQ4 * rPri : vClamp, u[2], u[3]);
            }
        }
        if (m != null) {
            m[0] = duty * 100.0; m[1] = iPk; m[2] = iVal; m[3] = (vMax - vMin) * 1000.0;
            m[4] = Math.sqrt(q1Sq); m[5] = Math.sqrt(q2Sq); m[6] = Math.sqrt(q4Sq); m[7] = Math.sqrt(q6Sq);
            m[8] = q1Sq * rQ1 + 2.0 * q2Sq * rFree + 2.0 * q4Sq * rPri + q6Sq * rClamp; m[9] = pDcr; m[10] = vClamp; m[11] = Math.abs(iLo - iLo0) * 1000.0;
        }
        return new double[]{iLo - iLo0, u[3] - v0, vMean - vo};
    }

    static Map<String, Object> simForward(Path outDir, double vin, double vo, double iload, double fs, double Lo, double Co,
                                          double rQ1, double nSecPri, double Lm) throws Exception {
        double d0 = Math.max(0.05, Math.min(0.70, vo / (nSecPri * vin)));
        double[] x = {Math.max(0.2, iload - 1.5), vo, d0}, eps = {1e-3, 1e-4, 1e-5};
        for (int it = 0; it < 12; it++) {
            double[] r = fwdCycle(vin, vo, iload, fs, Lo, Co, rQ1, nSecPri, Lm, x[0], x[1], x[2], 512, null, null);
            if (Math.abs(r[0]) < 1e-6 && Math.abs(r[1]) < 1e-8 && Math.abs(r[2]) < 1e-7) break;
            double[][] J = new double[4][4]; double[] b = {0, -r[0], -r[1], -r[2]};
            for (int k = 0; k < 3; k++) {
                double[] z = x.clone(); z[k] += eps[k];
                double[] rz = fwdCycle(vin, vo, iload, fs, Lo, Co, rQ1, nSecPri, Lm, z[0], z[1], z[2], 512, null, null);
                for (int j = 0; j < 3; j++) J[j + 1][k + 1] = (rz[j] - r[j]) / eps[k];
            }
            CachedMatrix lu = new CachedMatrix(J); lu.initLUDecomp(); double[] dx = lu.solve(b);
            for (int k = 0; k < 3; k++) x[k] += dx[k + 1];
            x[2] = Math.max(0.05, Math.min(0.75, x[2]));
        }
        double[] m = new double[12];
        try (PrintWriter w = new PrintWriter(Files.newBufferedWriter(outDir.resolve("wave.csv")))) {
            w.println("t_s,iLo_A,iLm_A,vPriSw_V,vSecSw_V,vOut_V");
            fwdCycle(vin, vo, iload, fs, Lo, Co, rQ1, nSecPri, Lm, x[0], x[1], x[2], 1024, w, m);
        }
        Map<String, Object> res = new LinkedHashMap<>();
        res.put("topology", "forward"); res.put("fs_kHz", fs / 1e3); res.put("duty_pct", m[0]);
        res.put("iL_peak_A", m[1]); res.put("iL_valley_A", m[2]); res.put("vout_ripple_mVpp", m[3]);
        res.put("v_clamp_V", m[10]);
        res.put("rms_A", Map.of("Q1", m[4], "Q2", m[5], "Q3", m[5], "Q4", m[6], "Q5", m[6], "Q6", m[7]));
        res.put("p_mos_cond_W", m[8]); res.put("p_ind_dcr_W", m[9]); res.put("period_residual_mA", m[11]); res.put("csv", "wave.csv");
        return res;
    }

    // 5. 2-Phase Interleaved Boost PFC (HF 200 kHz + 120 Hz bus cap MNA)
    static double[] pfcHf(double vRect, double vBus, double duty, double fs, double L, double rOn,
                          double iA0, double iB0, int mesh, PrintWriter out, double[] stat) {
        final double rDcr = 0.12, rDiode = 0.15, vfD = 1.3;
        IdealSwitchCalculator q1 = makeSw(2, 0, rOn), d1 = makeSw(2, 4, rDiode);
        IdealSwitchCalculator q2 = makeSw(3, 0, rOn), d2 = makeSw(3, 4, rDiode);
        double[] u = {0, vRect, 0, 0, vBus};
        double iA = iA0, iB = iB0, dt = 1.0 / (fs * mesh), t = 0;
        double q1Sq = 0, iAavg = 0, iApk = 0, iAval = 1e9, sumMin = 1e9, sumMax = -1e9, iDavg = 0, iDmin = 1e9, iDmax = -1e9;
        for (int s = 0; s < mesh; s++) {
            double phA = (s + 0.5) / mesh, phB = (phA + 0.5) % 1.0;
            boolean onA = phA < duty, onB = phB < duty, cDA = (!onA && iA > 1e-5), cDB = (!onB && iB > 1e-5);
            q1.setGateSignal(onA); d1.setGateSignal(cDA); q2.setGateSignal(onB); d2.setGateSignal(cDB);
            double[][] a = new double[5][5]; double[] b = new double[5];
            q1.stampMatrixA(a, dt); d1.stampMatrixA(a, dt); q2.stampMatrixA(a, dt); d2.stampMatrixA(a, dt);
            double gL = dt / (L + rDcr * dt);
            stampG(a, 1, 2, gL); stampI(b, 1, 2, iA * L / (L + rDcr * dt));
            stampG(a, 1, 3, gL); stampI(b, 1, 3, iB * L / (L + rDcr * dt));
            if (cDA) stampI(b, 4, 2, vfD / rDiode);
            if (cDB) stampI(b, 4, 3, vfD / rDiode);
            fixVoltage(a, b, 1, vRect); fixVoltage(a, b, 4, vBus);
            CachedMatrix lu = new CachedMatrix(a); lu.initLUDecomp(); u = lu.solve(b);
            double iAn = (L * iA + (u[1] - u[2]) * dt) / (L + rDcr * dt);
            double iBn = (L * iB + (u[1] - u[3]) * dt) / (L + rDcr * dt);
            iA = (!onA && iAn < 0) ? 0 : iAn; iB = (!onB && iBn < 0) ? 0 : iBn;
            q1.updateHistory(u); q2.updateHistory(u); d1.updateHistory(u); d2.updateHistory(u);
            double iq1 = onA ? iA : 0.0, iD = (cDA ? iA : 0.0) + (cDB ? iB : 0.0);
            q1Sq += iq1 * iq1 / mesh; iAavg += iA / mesh; iDavg += iD / mesh;
            iDmax = Math.max(iDmax, iD); iDmin = Math.min(iDmin, iD);
            iApk = Math.max(iApk, iA); iAval = Math.min(iAval, iA);
            double sum = iA + iB; sumMax = Math.max(sumMax, sum); sumMin = Math.min(sumMin, sum); t += dt;
            if (out != null) out.printf(Locale.ROOT, "%.9e,%.6f,%.6f,%.6f,%.6f,%.6f%n", t, iA, iB, sum, u[2], vRect);
        }
        if (stat != null) {
            stat[0] = q1Sq; stat[2] = iAavg; stat[3] = iApk; stat[4] = iAval;
            stat[5] = sumMax - sumMin; stat[6] = iDavg; stat[7] = iDmax - iDmin; stat[8] = iApk - iAval;
        }
        return new double[]{iA, iB};
    }

    static Map<String, Object> simPFC(Path outDir, double vacRms, double vBusNom, double iloadBus, double fs, double L, double Cbus,
                                      double rOn, double fLine, double esr120) throws Exception {
        double powerW = vBusNom * iloadBus;
        double etaEst = vacRms <= 95.0 ? 0.928 : vacRms <= 130.0 ? 0.950 : 0.973;
        double pinW = powerW / etaEst, esrHf = Math.min(0.45, esr120 * 0.42);
        int nAngles = 72;
        double q1SqLine = 0, iPkLine = 0, ccmFrac = 0, sumRip = 0, singleRip = 1e-6, dutyPeak = 0, iValPeak = 0;
        double[] vRectArr = new double[nAngles], iInArr = new double[nAngles], iDsumArr = new double[nAngles], dIdHfArr = new double[nAngles];

        for (int idx = 0; idx < nAngles; idx++) {
            double th = Math.PI * (idx + 0.5) / nAngles;
            double vRect = Math.sqrt(2.0) * vacRms * Math.sin(th);
            double iTarget = (pinW / vacRms) * Math.sqrt(2.0) * Math.sin(th) / 2.0;
            double dCcm = Math.max(0.02, Math.min(0.95, 1.0 - Math.max(1.0, vRect - iTarget * 0.45) / (vBusNom + 1.3)));
            double dI = vRect * dCcm / (L * fs);
            boolean isCcm = iTarget >= 0.5 * dI;
            double duty = isCcm ? dCcm : Math.min(0.95, Math.sqrt(Math.max(0, 2.0 * iTarget * L * fs * dCcm / Math.max(1.0, vRect))));
            double iVal = isCcm ? (iTarget - 0.5 * dI) : 0.0;
            double[] st = {iVal, iVal}, stat = new double[9];
            for (int trim = 0; trim < 4; trim++) {
                for (int c = 0; c < 10; c++) st = pfcHf(vRect, vBusNom, duty, fs, L, rOn, st[0], st[1], 160, null, stat);
                double err = iTarget - stat[2];
                if (Math.abs(err) < 0.004) break;
                duty = Math.max(0.02, Math.min(0.95, duty + 0.015 * err / Math.max(0.2, iTarget)));
            }
            vRectArr[idx] = vRect; iInArr[idx] = 2.0 * stat[2]; iDsumArr[idx] = stat[6]; dIdHfArr[idx] = stat[7];
            q1SqLine += stat[0] / nAngles; iPkLine = Math.max(iPkLine, stat[3]);
            if (stat[4] > 1e-4) ccmFrac += 1.0 / nAngles;
            if (idx == nAngles / 2) {
                dutyPeak = duty * 100.0;
                try (PrintWriter w = new PrintWriter(Files.newBufferedWriter(outDir.resolve("wave.csv")))) {
                    w.println("t_s,iPhaseA_A,iPhaseB_A,iSum_A,vSwA_V,vRect_V");
                    pfcHf(vRect, vBusNom, duty, fs, L, rOn, st[0], st[1], 512, w, stat);
                }
                sumRip = stat[5]; singleRip = Math.max(1e-6, stat[8]); iValPeak = stat[4];
            }
        }
        double iDmean = 0; for (double x : iDsumArr) iDmean += x / nAngles;
        double scaleBus = (powerW / vBusNom) / Math.max(1e-6, iDmean), rLoad = (vBusNom * vBusNom) / powerW;
        double dtLine = (1.0 / (2.0 * fLine)) / nAngles;
        CapacitorCalculator busCap = makeCap(Cbus, 2, 0);
        double[] uL = {0, vBusNom, vBusNom}; busCap.updateHistory(uL);
        double tL = 0, vMin120 = 1e9, vMax120 = -1e9, vMinTot = 1e9, vMaxTot = -1e9, vMean = 0;
        double[] vB = new double[nAngles], vHi = new double[nAngles], vLo = new double[nAngles];
        for (int cyc = 0; cyc < 80; cyc++) {
            vMin120 = 1e9; vMax120 = -1e9; vMinTot = 1e9; vMaxTot = -1e9; vMean = 0;
            for (int idx = 0; idx < nAngles; idx++) {
                double[][] aL = new double[3][3]; double[] bL = new double[3];
                busCap.stampMatrixA(aL, dtLine); busCap.stampVectorB(bL, tL, dtLine);
                stampG(aL, 1, 2, 1.0 / Math.max(0.01, esr120)); aL[1][1] += 1.0 / rLoad; bL[1] += iDsumArr[idx] * scaleBus;
                CachedMatrix luL = new CachedMatrix(aL); luL.initLUDecomp(); uL = luL.solve(bL);
                busCap.calculateCurrent(uL, dtLine, tL); busCap.updateHistory(uL); tL += dtLine;
                double hfHalf = 0.5 * dIdHfArr[idx] * esrHf;
                vB[idx] = uL[1]; vHi[idx] = uL[1] + hfHalf; vLo[idx] = uL[1] - hfHalf;
                vMin120 = Math.min(vMin120, uL[1]); vMax120 = Math.max(vMax120, uL[1]);
                vMinTot = Math.min(vMinTot, uL[1] - hfHalf); vMaxTot = Math.max(vMaxTot, uL[1] + hfHalf);
                vMean += uL[1] / nAngles;
            }
        }
        try (PrintWriter wl = new PrintWriter(Files.newBufferedWriter(outDir.resolve("wave_line.csv")))) {
            wl.println("t_s,vRect_V,iIn_A,iBusDiode_A,vBus_V,vBusRipple_V,vBusHi_V,vBusLo_V");
            for (int half = 0; half < 2; half++) {
                double sgn = (half == 0) ? 1.0 : -1.0;
                for (int idx = 0; idx < nAngles; idx++) {
                    double ts = (half * nAngles + idx + 0.5) * dtLine;
                    wl.printf(Locale.ROOT, "%.9e,%.4f,%.5f,%.5f,%.4f,%.4f,%.4f,%.4f%n",
                        ts, sgn * vRectArr[idx], sgn * iInArr[idx], iDsumArr[idx] * scaleBus,
                        vB[idx], vB[idx] - vMean, vHi[idx] - vMean, vLo[idx] - vMean);
                }
            }
        }
        double rms = Math.sqrt(q1SqLine);
        Map<String, Object> res = new LinkedHashMap<>();
        res.put("topology", "pfc"); res.put("fs_kHz", fs / 1e3); res.put("duty_at_peak_pct", dutyPeak);
        res.put("iL_peak_A", iPkLine); res.put("iL_valley_at_peak_A", iValPeak);
        res.put("single_phase_ripple_App", singleRip); res.put("interleaved_sum_ripple_App", sumRip);
        res.put("ripple_cancel_pct", (1.0 - sumRip / singleRip) * 100.0);
        res.put("vbus_120Hz_ripple_Vpp", vMax120 - vMin120); res.put("vbus_2f_ripple_Vpp", vMaxTot - vMinTot);
        res.put("ccm_fraction_pct", ccmFrac * 100.0);
        res.put("rms_A", Map.of("Q1", rms, "Q2", rms)); res.put("p_mos_cond_W", 2.0 * q1SqLine * rOn);
        res.put("csv", "wave.csv"); res.put("line_csv", "wave_line.csv");
        return res;
    }

    // 6. Half-Bridge LLC
    static double llcPeriod(double vBus, double vo, double iload, double fs, double Lr, double Cr, double Lm,
                            double rOn, double td, double nTurns, int mesh, PrintWriter out, double[] m) {
        final double vfSec = 0.50, rSecDrop = 0.008;
        final double vClamp = nTurns * (vo + vfSec + rSecDrop * iload);
        double dt = 1.0 / (fs * mesh), ir = 0, im = 0, vc = 0.5 * vBus;
        double iOutMean = 0, q1Sq = 0, q2Sq = 0, irAtOn = 0, irPk = 0, imPk = 0;
        boolean settled = false;
        int deadSteps = Math.max(2, (int) Math.round(td / dt));
        final int maxCyc = 1400;
        for (int cyc = 0; cyc < maxCyc; cyc++) {
            double ir0 = ir, im0 = im, vc0 = vc;
            boolean rec = settled || (cyc == maxCyc - 1);
            iOutMean = 0; q1Sq = 0; q2Sq = 0; irPk = 0; imPk = 0;
            for (int s = 0; s < mesh; s++) {
                boolean q1On = (s >= deadSteps && s < mesh / 2), q2On = (s >= mesh / 2 + deadSteps && s < mesh);
                double vHb = q1On ? vBus : q2On ? 0.0 : (s < deadSteps ? vBus * ((s + 0.5) / deadSteps) : vBus * (1.0 - (s - mesh / 2 + 0.5) / deadSteps));
                double gLr = dt / Lr, gLm = dt / Lm, uAc = vHb - 0.5 * vBus, aDen = 1.0 + gLr * (rOn + dt / Cr);
                double vmUn = ((ir + gLr * (uAc - (vc - 0.5 * vBus))) / aDen - im) / (gLr / aDen + gLm);
                int rMode = vmUn > vClamp ? 1 : vmUn < -vClamp ? -1 : 0;
                double[][] A = new double[5][5]; double[] b = new double[5];
                A[1][1] = 1.0 + gLr * rOn; A[1][2] = gLr; A[1][4] = gLr; b[1] = ir + gLr * uAc;
                A[2][1] = -dt / Cr; A[2][2] = 1.0; b[2] = vc - 0.5 * vBus;
                A[3][3] = 1.0; A[3][4] = -gLm; b[3] = im;
                if (rMode == 0) { A[4][1] = 1.0; A[4][3] = -1.0; } else { A[4][4] = 1.0; b[4] = rMode * vClamp; }
                CachedMatrix lu = new CachedMatrix(A); lu.initLUDecomp(); double[] x = lu.solve(b);
                ir = x[1]; vc = x[2] + 0.5 * vBus; im = x[3];
                double iOut = nTurns * Math.abs(ir - im);
                if (s == deadSteps) irAtOn = ir;
                iOutMean += iOut / mesh;
                if (s < mesh / 2) q1Sq += ir * ir / mesh; else q2Sq += ir * ir / mesh;
                irPk = Math.max(irPk, Math.abs(ir)); imPk = Math.max(imPk, Math.abs(im));
                if (rec && out != null) out.printf(Locale.ROOT, "%.9e,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f%n", (s + 1) * dt, ir, im, iOut, x[2], x[4], vHb);
            }
            if (rec) break;
            if (cyc > 8 && Math.max(Math.abs(ir - ir0), Math.max(Math.abs(im - im0), Math.abs(vc - vc0) / 100.0)) < 1e-5) settled = true;
        }
        if (m != null) {
            m[0] = fs / 1e3; m[1] = iOutMean; m[2] = Math.sqrt(q1Sq); m[3] = Math.sqrt(q2Sq);
            m[4] = (q1Sq + q2Sq) * rOn; m[5] = irPk; m[6] = imPk; m[7] = irAtOn; m[8] = iOutMean * vfSec;
        }
        return iOutMean;
    }

    static Map<String, Object> simLLC(Path outDir, double vBus, double vo, double iload, double Lr, double Cr, double Lm,
                                      double rOn, double td, double nTurns) throws Exception {
        double fr = 1.0 / (2.0 * Math.PI * Math.sqrt(Lr * Cr));
        double hi = fr * 1.45, lo = fr * 0.65, prevF = hi, prevI = llcPeriod(vBus, vo, iload, hi, Lr, Cr, Lm, rOn, td, nTurns, 400, null, null);
        for (double f = hi - 3e3; f >= fr * 0.55; f -= 3e3) {
            double iNow = llcPeriod(vBus, vo, iload, f, Lr, Cr, Lm, rOn, td, nTurns, 400, null, null);
            if (iNow >= iload && prevI <= iload) { lo = f; hi = prevF; break; }
            prevF = f; prevI = iNow;
        }
        for (int k = 0; k < 14; k++) {
            double mid = 0.5 * (lo + hi);
            if (llcPeriod(vBus, vo, iload, mid, Lr, Cr, Lm, rOn, td, nTurns, 512, null, null) > iload) lo = mid; else hi = mid;
        }
        lo = Math.max(fr * 0.55, lo - 3e3); hi = Math.min(fr * 1.5, hi + 3e3);
        for (int k = 0; k < 12; k++) {
            double mid = 0.5 * (lo + hi);
            if (llcPeriod(vBus, vo, iload, mid, Lr, Cr, Lm, rOn, td, nTurns, 1024, null, null) > iload) lo = mid; else hi = mid;
        }
        double fs = 0.5 * (lo + hi); double[] m = new double[9];
        try (PrintWriter w = new PrintWriter(Files.newBufferedWriter(outDir.resolve("wave.csv")))) {
            w.println("t_s,ir_A,im_A,iOutRect_A,vCrAc_V,vPri_V,vHB_V");
            llcPeriod(vBus, vo, iload, fs, Lr, Cr, Lm, rOn, td, nTurns, 1024, w, m);
        }
        Map<String, Object> res = new LinkedHashMap<>();
        res.put("topology", "llc"); res.put("fs_kHz", m[0]); res.put("fr_kHz", fr / 1e3);
        res.put("iout_achieved_A", m[1]); res.put("ir_peak_A", m[5]); res.put("im_peak_A", m[6]);
        res.put("ir_at_Q1_turnon_A", m[7]); res.put("zvs_inductive", m[7] < 0);
        res.put("rms_A", Map.of("Q1", m[2], "Q2", m[3]));
        res.put("p_mos_cond_W", m[4]); res.put("p_sec_diode_W", m[8]); res.put("csv", "wave.csv");
        return res;
    }

    // 7. Load Switch / Hot-Swap transient startup
    static Map<String, Object> simLoad(Path outDir, double vin, double iload, double C, double rOn, double rSense, double pLim) throws Exception {
        final double iLim = 0.055 / Math.max(1e-4, rSense);
        CapacitorCalculator cap = makeCap(C, 3, 0);
        IdealSwitchCalculator q = makeSw(2, 3, rOn);
        double[] u = {0, vin, vin, 0}; cap.updateHistory(u);
        double t = 0, dt = 5e-6, end = 0.025, ePulse = 0, pkI = 0, pkP = 0, tDone = 0, pSteady = 0;
        double gLoad = iload / Math.max(0.5, vin);
        try (PrintWriter w = new PrintWriter(Files.newBufferedWriter(outDir.resolve("wave.csv")))) {
            w.println("t_s,vOut_V,vDS_V,iQ1_A,pQ1_W");
            for (int step = 0; step < 5000 && t < end; step++) {
                double old = u[3], G = C / dt + gLoad, free = old * (C / dt / G), delta = vin - free, r = rSense + 1.0 / G;
                double ion = delta / (rOn + r), disc = delta * delta - 4.0 * r * pLim;
                double ip = disc > 0 ? 2.0 * pLim / (delta + Math.sqrt(disc)) : Double.POSITIVE_INFINITY;
                double target = Math.min(ion, Math.min(iLim, ip));
                double rq = target > 0 ? Math.max(rOn, delta / target - r) : rOn;
                boolean limited = rq > rOn + 1e-6;
                q.setROn(rq); q.setGateSignal(true);
                double[][] a = new double[4][4]; double[] b = new double[4];
                a[2][2] += 1.0 / rSense; a[2][1] -= 1.0 / rSense; a[3][3] += gLoad;
                q.stampMatrixA(a, dt); cap.stampMatrixA(a, dt); cap.stampVectorB(b, t, dt);
                fixVoltage(a, b, 1, vin);
                CachedMatrix lu = new CachedMatrix(a); lu.initLUDecomp(); u = lu.solve(b);
                double iq = (vin - u[2]) / rSense, vds = u[2] - u[3], p = iq * vds;
                cap.calculateCurrent(u, dt, t); cap.updateHistory(u); q.updateHistory(u); t += dt;
                pkI = Math.max(pkI, iq); pkP = Math.max(pkP, p);
                if (tDone == 0) { ePulse += p * dt; if (!limited) tDone = t; }
                else pSteady = p;
                if (step % 4 == 0) w.printf(Locale.ROOT, "%.9e,%.6f,%.6f,%.6f,%.6f%n", t, u[3], vds, iq, p);
                if (tDone > 0 && t > tDone + 0.002) break;
            }
        }
        Map<String, Object> res = new LinkedHashMap<>();
        res.put("topology", "load"); res.put("startup_ms", tDone * 1000.0); res.put("startup_energy_mJ", ePulse * 1000.0);
        res.put("peak_I_A", pkI); res.put("peak_P_W", pkP); res.put("p_mos_cond_W", pSteady); res.put("csv", "wave.csv");
        return res;
    }

    public static void main(String[] args) throws Exception {
        Locale.setDefault(Locale.ROOT);
        String topo = args[0].toLowerCase();
        double vin = Double.parseDouble(args[1]);
        double vout = Double.parseDouble(args[2]);
        double iload = Double.parseDouble(args[3]);
        double fsHz = Double.parseDouble(args[4]) * 1e3;
        double L = Double.parseDouble(args[5]) * 1e-6;
        double C = Double.parseDouble(args[6]) * 1e-6;
        double rOn = Double.parseDouble(args[7]) * 1e-3;
        double td = Double.parseDouble(args[8]) * 1e-9;
        double extra1 = Double.parseDouble(args[9]);
        double extra2 = Double.parseDouble(args[10]);
        Path outDir = Paths.get(args[11]);
        Files.createDirectories(outDir);

        Map<String, Object> res;
        switch (topo) {
            case "buck":    res = simBuck(outDir, vin, vout, iload, fsHz, L, C, rOn, extra1 * 1e-3, td, extra2 * 1e-3); break;
            case "bq":      res = simNVDC(outDir, vin, vout, iload, fsHz, L, C, rOn, td, extra2 * 1e-3); break;
            case "fly":     res = simFly(outDir, vin, vout, iload, fsHz, L, C, rOn, extra1, extra2 * 1e-3); break;
            case "forward": res = simForward(outDir, vin, vout, iload, fsHz, L, C, rOn, extra1, extra2 * 1e-6); break;
            case "pfc":     res = simPFC(outDir, vin, vout, iload, fsHz, L, C, rOn, extra1, extra2); break;
            case "llc":     res = simLLC(outDir, vin, vout, iload, L, extra1 * 1e-9, extra2 * 1e-6, rOn, td, 17.0); break;
            case "load":    res = simLoad(outDir, vin, iload, C, rOn, extra1 * 1e-3, extra2); break;
            default: throw new IllegalArgumentException("Unsupported topology: " + topo);
        }
        res.put("engine", "GeckoCIRCUITS 1.0 (ParameterizedGeckoRunner MNA)");
        Files.writeString(outDir.resolve("result.json"), toJson(res));
        System.out.println(toJson(res));
    }
}
