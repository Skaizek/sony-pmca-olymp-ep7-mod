package com.sony.imaging.app.pictureeffectplus.shooting.camera;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileReader;
import java.io.FileWriter;
import java.util.StringTokenizer;

/**
 * Reference implementation of the on-camera custom LUT loader for the Standard preset.
 * Mirrors tools/color_bench/decompose_cube.py exactly; translated by hand into src/smali/CustomLut.smali.
 * The smali additionally: rejects curves outside 0..1023 and matrix values outside +-2048,
 * writes EP7LUT/ERROR.TXT when a LUT can't be used, and uses Environment.getExternalStorageDirectory().
 * Verify the smali with:  python3 tools/custom_lut/test_custom_lut.py
 *
 * Card layout:  <sdcard>/EP7LUT/<anything>.CUB   (8.3 names on the camera: MYLOOK~1.CUB is fine)
 * Cache:        <sdcard>/EP7LUT/STANDARD.TXT      (written after the first parse, reused while the .CUB is unchanged)
 */
public class CustomLut {
    private static boolean sTried;
    private static int[] sMatrix;
    private static byte[] sGamma;

    // Test hook only (not in smali): override the card root.
    public static String sRootOverride;

    public static synchronized int[] getMatrix() {
        load();
        return sMatrix;
    }

    public static synchronized byte[] getGamma() {
        load();
        return sGamma;
    }

    private static void load() {
        if (sTried) return;
        sTried = true;
        try {
            loadInner();
        } catch (Throwable t) {
            sMatrix = null;
            sGamma = null;
        }
    }

    private static File root() {
        if (sRootOverride != null) return new File(sRootOverride);
        return android_root();
    }

    // Replaced in smali by Environment.getExternalStorageDirectory()
    private static File android_root() {
        return new File("/sdcard");
    }

    private static void loadInner() throws Exception {
        File dir = new File(root(), "EP7LUT");
        if (!dir.isDirectory()) return;
        File cube = null;
        String[] names = dir.list();
        if (names == null) return;
        for (int i = 0; i < names.length; i++) {
            String up = names[i].toUpperCase();
            if (up.endsWith(".CUB") || up.endsWith(".CUBE")) {
                cube = new File(dir, names[i]);
                break;
            }
        }
        if (cube == null) return;
        String key = cube.getName() + "|" + cube.length() + "|" + cube.lastModified();
        File cache = new File(dir, "STANDARD.TXT");
        int[] g = new int[1024];
        int[] m = new int[9];
        if (!readCache(cache, key, g, m)) {
            decompose(cube, g, m);
            writeCache(cache, key, g, m);
        }
        byte[] b = new byte[2048];
        for (int i = 0; i < 1024; i++) {
            b[2 * i] = (byte) g[i];
            b[2 * i + 1] = (byte) (g[i] >> 8);
        }
        sGamma = b;
        sMatrix = m;
    }

    private static boolean readCache(File cache, String key, int[] g, int[] m) {
        if (!cache.isFile()) return false;
        BufferedReader br = null;
        try {
            br = new BufferedReader(new FileReader(cache));
            if (!"EP7LUT1".equals(br.readLine())) return false;
            if (!key.equals(br.readLine())) return false;
            StringTokenizer st = new StringTokenizer(br.readLine());
            for (int i = 0; i < 9; i++) m[i] = Integer.parseInt(st.nextToken());
            st = new StringTokenizer(br.readLine());
            for (int i = 0; i < 1024; i++) g[i] = Integer.parseInt(st.nextToken());
            return true;
        } catch (Throwable t) {
            return false;
        } finally {
            try { if (br != null) br.close(); } catch (Throwable t) { }
        }
    }

    private static void writeCache(File cache, String key, int[] g, int[] m) {
        FileWriter w = null;
        try {
            StringBuilder sb = new StringBuilder(8192);
            sb.append("EP7LUT1\n").append(key).append('\n');
            for (int i = 0; i < 9; i++) { if (i > 0) sb.append(' '); sb.append(m[i]); }
            sb.append('\n');
            for (int i = 0; i < 1024; i++) { if (i > 0) sb.append(' '); sb.append(g[i]); }
            sb.append('\n');
            w = new FileWriter(cache);
            w.write(sb.toString());
        } catch (Throwable t) {
            // cache is optional
        } finally {
            try { if (w != null) w.close(); } catch (Throwable t) { }
        }
    }

    // ---- parsing + decomposition (same maths as decompose_cube.py) ----

    private static void decompose(File cubeFile, int[] g, int[] m) throws Exception {
        BufferedReader br = new BufferedReader(new FileReader(cubeFile), 65536);
        int n = 0;
        int total = 0;
        int idx = 0;
        float[] lut = null;
        try {
            String line;
            while ((line = br.readLine()) != null) {
                line = line.trim();
                if (line.length() == 0) continue;
                char c = line.charAt(0);
                if (c == '#') continue;
                if (line.startsWith("LUT_3D_SIZE")) {
                    n = Integer.parseInt(line.substring(11).trim());
                    total = n * n * n;
                    lut = new float[total * 3];
                    continue;
                }
                if (lut == null || idx >= total) continue;
                if ((c >= '0' && c <= '9') || c == '-' || c == '.' || c == '+') {
                    StringTokenizer st = new StringTokenizer(line);
                    if (st.countTokens() != 3) continue;
                    int p = idx * 3;
                    lut[p] = Float.parseFloat(st.nextToken());
                    lut[p + 1] = Float.parseFloat(st.nextToken());
                    lut[p + 2] = Float.parseFloat(st.nextToken());
                    idx++;
                }
            }
        } finally {
            br.close();
        }
        if (lut == null || n < 2 || idx != total) throw new Exception("bad cube");

        double[] out = new double[3];
        // 1. neutral axis -> 1024-point curve
        for (int k = 0; k < 1024; k++) {
            double x = k / 1023.0;
            sample(lut, n, x, x, x, out);
            double v = (0.2126 * out[0] + 0.7152 * out[1] + 0.0722 * out[2]) * 1023.0;
            if (v < 0) v = 0;
            if (v > 1023) v = 1023;
            g[k] = (int) Math.rint(v);
        }
        // 2. 17^3 grid, constrained least squares per output channel
        double s00 = 0, s01 = 0, s11 = 0;
        double[] t0 = new double[3];
        double[] t1 = new double[3];
        for (int bi = 0; bi < 17; bi++) {
            double bx = bi / 16.0;
            double gb = curve(g, bx);
            for (int gi = 0; gi < 17; gi++) {
                double gx = gi / 16.0;
                double gg = curve(g, gx);
                for (int ri = 0; ri < 17; ri++) {
                    double rx = ri / 16.0;
                    double gr = curve(g, rx);
                    sample(lut, n, rx, gx, bx, out);
                    double a0 = gr - gb;
                    double a1 = gg - gb;
                    s00 += a0 * a0;
                    s01 += a0 * a1;
                    s11 += a1 * a1;
                    for (int c = 0; c < 3; c++) {
                        double y = out[c] - gb;
                        t0[c] += a0 * y;
                        t1[c] += a1 * y;
                    }
                }
            }
        }
        double det = s00 * s11 - s01 * s01;
        if (det < 1e-12 && det > -1e-12) throw new Exception("singular");
        for (int r = 0; r < 3; r++) {
            double m0 = (t0[r] * s11 - t1[r] * s01) / det;
            double m1 = (s00 * t1[r] - s01 * t0[r]) / det;
            double m2 = 1.0 - m0 - m1;
            int q0 = (int) Math.rint(m0 * 1024.0);
            int q1 = (int) Math.rint(m1 * 1024.0);
            int q2 = (int) Math.rint(m2 * 1024.0);
            m[3 * r] = q0;
            m[3 * r + 1] = q1;
            m[3 * r + 2] = q2;
            m[4 * r] += 1024 - (q0 + q1 + q2);   // diagonal fix: 4*r == 3*r + r
        }
    }

    /** Gamma table lookup with linear interpolation, returned in 0..1. */
    private static double curve(int[] g, double x) {
        double p = x * 1023.0;
        if (p < 0) p = 0;
        if (p > 1023) p = 1023;
        int f = (int) p;
        int c = f + 1;
        if (c > 1023) c = 1023;
        double fr = p - f;
        return (g[f] + fr * (g[c] - g[f])) / 1023.0;
    }

    /** Trilinear sample of the cube (R fastest), result clipped to 0..1. */
    private static void sample(float[] lut, int n, double r, double gch, double b, double[] out) {
        int nm = n - 1;
        double rp = clamp(r * nm, nm), gp = clamp(gch * nm, nm), bp = clamp(b * nm, nm);
        int r0 = (int) rp, g0 = (int) gp, b0 = (int) bp;
        int r1 = r0 + 1 > nm ? nm : r0 + 1;
        int g1 = g0 + 1 > nm ? nm : g0 + 1;
        int b1 = b0 + 1 > nm ? nm : b0 + 1;
        double dr = rp - r0, dg = gp - g0, db = bp - b0;
        for (int c = 0; c < 3; c++) {
            double c000 = lut[((b0 * n + g0) * n + r0) * 3 + c];
            double c100 = lut[((b0 * n + g0) * n + r1) * 3 + c];
            double c010 = lut[((b0 * n + g1) * n + r0) * 3 + c];
            double c110 = lut[((b0 * n + g1) * n + r1) * 3 + c];
            double c001 = lut[((b1 * n + g0) * n + r0) * 3 + c];
            double c101 = lut[((b1 * n + g0) * n + r1) * 3 + c];
            double c011 = lut[((b1 * n + g1) * n + r0) * 3 + c];
            double c111 = lut[((b1 * n + g1) * n + r1) * 3 + c];
            double c00 = c000 * (1 - dr) + c100 * dr;
            double c01 = c001 * (1 - dr) + c101 * dr;
            double c10 = c010 * (1 - dr) + c110 * dr;
            double c11 = c011 * (1 - dr) + c111 * dr;
            double c0 = c00 * (1 - dg) + c10 * dg;
            double c1 = c01 * (1 - dg) + c11 * dg;
            double v = c0 * (1 - db) + c1 * db;
            out[c] = v < 0 ? 0 : (v > 1 ? 1 : v);
        }
    }

    private static double clamp(double v, int max) {
        return v < 0 ? 0 : (v > max ? max : v);
    }
}
