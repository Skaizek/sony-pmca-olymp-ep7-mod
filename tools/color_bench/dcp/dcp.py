"""Minimal DCP (DNG Camera Profile) parser + Adobe-style rendering of the profile's colour pipeline."""
import struct
import numpy as np

TYPE_SIZES = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 7: 1, 9: 4, 10: 8, 11: 4, 12: 8}
TAGS = {
    50778: "CalibrationIlluminant1", 50779: "CalibrationIlluminant2",
    50721: "ColorMatrix1", 50722: "ColorMatrix2",
    50964: "ForwardMatrix1", 50965: "ForwardMatrix2",
    50936: "ProfileName", 50937: "HueSatMapDims",
    50938: "HueSatMapData1", 50939: "HueSatMapData2",
    50940: "ToneCurve", 50981: "LookTableDims", 50982: "LookTableData",
    51107: "HueSatMapEncoding", 51108: "LookTableEncoding",
    51109: "BaselineExposureOffset", 51110: "DefaultBlackRender",
    50708: "UniqueCameraModel", 50941: "EmbedPolicy", 50942: "Copyright",
}


def parse_dcp(path):
    data = open(path, "rb").read()
    bo = data[:2]
    assert bo in (b"II", b"MM"), "not a DCP"
    e = "<" if bo == b"II" else ">"
    magic, off = struct.unpack(e + "HI", data[2:8])
    assert magic == 0x4352, hex(magic)
    n = struct.unpack(e + "H", data[off:off + 2])[0]
    out = {}
    for i in range(n):
        tag, typ, cnt, val = struct.unpack(e + "HHI4s", data[off + 2 + 12 * i: off + 14 + 12 * i])
        size = TYPE_SIZES[typ] * cnt
        raw = val[:size] if size <= 4 else data[struct.unpack(e + "I", val)[0]:][:size]
        if typ == 2:
            v = raw.rstrip(b"\0").decode("latin1")
        elif typ == 3:
            v = list(struct.unpack(e + f"{cnt}H", raw))
        elif typ == 4:
            v = list(struct.unpack(e + f"{cnt}I", raw))
        elif typ == 11:
            v = list(struct.unpack(e + f"{cnt}f", raw))
        elif typ == 10:
            p = struct.unpack(e + f"{2 * cnt}i", raw)
            v = [p[2 * k] / p[2 * k + 1] for k in range(cnt)]
        elif typ == 5:
            p = struct.unpack(e + f"{2 * cnt}I", raw)
            v = [p[2 * k] / p[2 * k + 1] for k in range(cnt)]
        else:
            v = raw
        out[TAGS.get(tag, tag)] = v
    return out


# --- colour space constants -------------------------------------------------
PROPHOTO_TO_XYZ = np.array([[0.7976749, 0.1351917, 0.0313534],
                            [0.2880402, 0.7118741, 0.0000857],
                            [0.0000000, 0.0000000, 0.8252100]])
XYZ_TO_PROPHOTO = np.linalg.inv(PROPHOTO_TO_XYZ)
# sRGB D65 primaries, Bradford-adapted to D50
SRGB_TO_XYZ_D50 = np.array([[0.4360747, 0.3850649, 0.1430804],
                            [0.2225045, 0.7168786, 0.0606169],
                            [0.0139322, 0.0971045, 0.7141733]])
XYZ_D50_TO_SRGB = np.linalg.inv(SRGB_TO_XYZ_D50)


def srgb_encode(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def srgb_decode(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.04045, x / 12.92, np.power((x + 0.055) / 1.055, 2.4))


# --- HSV helpers (hue in 0..6) ------------------------------------------------
def rgb_to_hsv(rgb):
    r, g, b = rgb[:, 0], rgb[:, 1], rgb[:, 2]
    mx = rgb.max(1); mn = rgb.min(1); gap = mx - mn
    h = np.zeros_like(mx)
    s = np.where(mx > 0, gap / np.where(mx > 0, mx, 1), 0)
    nz = gap > 0
    gg = np.where(nz, gap, 1)
    hr = (g - b) / gg; hr = np.where(hr < 0, hr + 6, hr)
    hg = (b - r) / gg + 2
    hb = (r - g) / gg + 4
    h = np.where(r == mx, hr, np.where(g == mx, hg, hb))
    h = np.where(nz, h, 0)
    return h, s, mx


def hsv_to_rgb(h, s, v):
    h = np.mod(h, 6.0)
    i = np.floor(h).astype(int) % 6
    f = h - np.floor(h)
    p = v * (1 - s); q = v * (1 - s * f); t = v * (1 - s * (1 - f))
    choices = [np.stack(c, 1) for c in
               [(v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q)]]
    out = np.zeros((len(h), 3))
    for k in range(6):
        m = i == k
        out[m] = choices[k][m]
    return out


def apply_hsv_table(rgb, dims, table, encoding, return_flag=False):
    """DNG SDK RefBaselineHueSatMap equivalent (trilinear in hue/sat/val)."""
    hd, sd, vd = dims
    t = np.asarray(table, dtype=np.float64).reshape(vd, hd, sd, 3)
    h, s, v = rgb_to_hsv(rgb)
    if encoding == 1:  # sRGB-gamma value axis
        v_idx_src = srgb_encode(v)
    else:
        v_idx_src = v
    hs = h * hd / 6.0
    h0 = np.floor(hs).astype(int); hf = hs - h0
    h0 %= hd; h1 = (h0 + 1) % hd
    ss = np.clip(s, 0, 1) * (sd - 1)
    s0 = np.clip(np.floor(ss).astype(int), 0, max(sd - 2, 0)); sf = ss - s0
    s1 = np.minimum(s0 + 1, sd - 1)
    if vd > 1:
        vs = np.clip(v_idx_src, 0, 1) * (vd - 1)
        v0 = np.clip(np.floor(vs).astype(int), 0, vd - 2); vf = vs - v0; v1 = v0 + 1
    else:
        v0 = v1 = np.zeros_like(h0); vf = np.zeros_like(hf)

    def lerp_hs(vi):
        a = t[vi, h0, s0] * (1 - sf)[:, None] + t[vi, h0, s1] * sf[:, None]
        b = t[vi, h1, s0] * (1 - sf)[:, None] + t[vi, h1, s1] * sf[:, None]
        return a * (1 - hf)[:, None] + b * hf[:, None]

    m = lerp_hs(v0) * (1 - vf)[:, None] + lerp_hs(v1) * vf[:, None]
    h = h + m[:, 0] * 6.0 / 360.0
    s_new = s * m[:, 1]
    clipped = s_new >= 0.999
    s = np.minimum(s_new, 1.0)
    if encoding == 1:
        v = srgb_decode(np.minimum(srgb_encode(v) * m[:, 2], 1.0))
    elif vd > 1:
        v = np.minimum(v * m[:, 2], 1.0)
    else:  # 2.5D table on unclipped linear data: no value clamp
        v = v * m[:, 2]
    if return_flag:
        return hsv_to_rgb(h, s, v), clipped
    return hsv_to_rgb(h, s, v)


def apply_rgb_tone(rgb, curve_pts):
    """Adobe hue-preserving RGB tone curve (RefBaselineRGBTone)."""
    pts = np.asarray(curve_pts, dtype=np.float64).reshape(-1, 2)
    f = lambda x: np.interp(np.clip(x, 0, 1), pts[:, 0], pts[:, 1])
    out = np.empty_like(rgb)
    idx = np.argsort(rgb, axis=1)
    lo = np.take_along_axis(rgb, idx[:, :1], 1)[:, 0]
    mid = np.take_along_axis(rgb, idx[:, 1:2], 1)[:, 0]
    hi = np.take_along_axis(rgb, idx[:, 2:], 1)[:, 0]
    hi2 = f(hi); lo2 = f(lo)
    denom = np.where(hi - lo > 1e-12, hi - lo, 1)
    mid2 = np.where(hi - lo > 1e-12, lo2 + (hi2 - lo2) * (mid - lo) / denom, f(mid))
    vals = np.stack([lo2, mid2, hi2], 1)
    np.put_along_axis(out, idx, vals, 1)
    return out


# --- profile rendering ------------------------------------------------------
D65 = 21


def pick(prof, base):
    """Prefer the D65 calibration of a dual-illuminant tag."""
    il2 = prof.get("CalibrationIlluminant2")
    if il2 and il2[0] == D65 and (base + "2") in prof:
        return prof[base + "2"]
    if (base + "1") in prof:
        return prof[base + "1"]
    return prof.get(base + "2")


class Profile:
    def __init__(self, path):
        self.p = parse_dcp(path)
        p = self.p
        self.name = p.get("ProfileName", path)
        fm = pick(p, "ForwardMatrix")
        self.fm = np.array(fm).reshape(3, 3) if fm else None
        self.hsm = pick(p, "HueSatMapData")
        self.hsm_dims = p.get("HueSatMapDims")
        self.hsm_enc = (p.get("HueSatMapEncoding") or [0])[0]
        self.look = p.get("LookTableData")
        self.look_dims = p.get("LookTableDims")
        self.look_enc = (p.get("LookTableEncoding") or [0])[0]
        self.tone = p.get("ToneCurve")
        self.exp = (p.get("BaselineExposureOffset") or [0.0])[0]

    def render(self, cam_rgb, extra_ev=0.0, return_valid=False):
        """White-balanced camera RGB (neutral=1,1,1) -> linear sRGB (unclipped).
        valid=False where the pipeline clipped (saturation or highlight), i.e. many-to-one."""
        xyz = cam_rgb @ self.fm.T
        pp = xyz @ XYZ_TO_PROPHOTO.T
        bad = np.any(pp < 0, axis=1)
        pp = np.clip(pp, 0, None)
        if self.hsm is not None:
            pp, f = apply_hsv_table(pp, self.hsm_dims, self.hsm, self.hsm_enc, True)
            bad |= f
        pp = pp * 2.0 ** (self.exp + extra_ev)
        bad |= pp.max(1) >= 0.999
        if self.look is not None:
            pp, f = apply_hsv_table(np.clip(pp, 0, 1), self.look_dims, self.look, self.look_enc, True)
            bad |= f
        self._bad = bad
        if self.tone is not None:
            pp = apply_rgb_tone(np.clip(pp, 0, 1), self.tone)
        srgb_lin = (pp @ PROPHOTO_TO_XYZ.T) @ XYZ_D50_TO_SRGB.T
        return srgb_lin  # linear, unclipped
