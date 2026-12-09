"""Usage: python3 tools/color_bench/dcp/dcp_to_cube.py <folder with .dcp files> <output folder>

Build sRGB->sRGB .cube LUTs that turn a neutral rendering into Adobe's
Olympus camera-matching looks, using the DCP profiles themselves.

Baseline ("neutral") = Adobe Standard colour + the Camera Natural tone curve and
exposure offset, so the Natural LUT changes colour but keeps tone neutral, and the
other looks carry their own tone/colour differences relative to it.
"""
import sys
import glob
import os
import numpy as np
from scipy.interpolate import LinearNDInterpolator
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dcp import Profile, srgb_encode  # noqa: E402

IN_DIR, OUT_DIR = sys.argv[1], sys.argv[2]
N = 33

files = sorted(glob.glob(os.path.join(IN_DIR, "*.dcp")))
profiles = {}
for f in files:
    pr = Profile(f)
    profiles.setdefault(pr.name, pr)
std = profiles["Adobe Standard"]
nat = profiles["Camera Natural"]
std.tone = nat.tone
std.exp = nat.exp

# Sample white-balanced camera RGB densely (cube-root spacing -> more shadow samples)
t = np.linspace(0, 1, 48) ** 2.2 * 1.6
cam = np.stack(np.meshgrid(t, t, t, indexing="ij"), -1).reshape(-1, 3)

base_lin = std.render(cam)
keep = np.all((base_lin > -0.002) & (base_lin < 1.002), axis=1) & ~std._bad
x = srgb_encode(base_lin[keep])

# Lattice of LUT input nodes (cube order: R fastest)
g = np.linspace(0, 1, N)
bb, gg, rr = np.meshgrid(g, g, g, indexing="ij")
nodes = np.stack([rr.ravel(), gg.ravel(), bb.ravel()], 1)

LUMA = np.array([0.2126, 0.7152, 0.0722])


def gamut_compress(lin):
    """Pull out-of-range linear sRGB toward its own luminance (hue-preserving)."""
    Y = np.clip(lin @ LUMA, 0, 1)[:, None]
    d = lin - Y
    # largest t in [0,1] so Y + t*d stays in [0,1] on every channel
    with np.errstate(divide="ignore", invalid="ignore"):
        lo = np.where(d < 0, (0 - Y) / d, np.inf)
        hi = np.where(d > 0, (1 - Y) / d, np.inf)
    t = np.clip(np.minimum(lo, hi).min(1, keepdims=True), 0, 1)
    return Y + t * d


tri = None
report = []
for name in ["Camera Vivid", "Camera Natural", "Camera Portrait", "Adobe Standard"]:
    if name not in profiles:
        continue
    y = srgb_encode(gamut_compress(profiles[name].render(cam)[keep]))
    if tri is None:
        interp = LinearNDInterpolator(x, y)
        tri = interp.tri
    else:
        interp = LinearNDInterpolator(tri, y)
    out = interp(nodes)
    miss = np.isnan(out[:, 0])
    # Outside the sampled gamut: inverse-distance blend of nearest in-gamut nodes
    good_idx = np.where(~miss)[0]
    tree = cKDTree(nodes[good_idx])
    d, k = tree.query(nodes[miss], k=8)
    w = 1.0 / np.maximum(d, 1e-6) ** 2
    delta = out[good_idx][k] - nodes[good_idx][k]  # carry the *correction*, not the colour
    out[miss] = nodes[miss] + (delta * w[..., None]).sum(1) / w.sum(1)[:, None]
    out = np.clip(out, 0, 1)
    if name == "Adobe Standard":
        out = nodes.copy()  # the baseline itself: exact identity

    # Self-check: apply LUT to the baseline samples and compare to the real render
    from scipy.interpolate import RegularGridInterpolator
    lut = out.reshape(N, N, N, 3)  # [b,g,r]
    rgi = RegularGridInterpolator((g, g, g), lut)
    pred = rgi(x[:, ::-1])
    ae = np.abs(pred - y).max(1) * 255
    err = (ae.mean(), np.percentile(ae, 50), np.percentile(ae, 99))

    short = name.replace("Camera ", "").replace("Adobe ", "")
    path = os.path.join(OUT_DIR, f"Olympus_EP7_{short}.cube")
    with open(path, "w") as fh:
        fh.write(f'TITLE "Olympus E-P7 {short} (from Adobe camera-matching DCP)"\n')
        fh.write("# Input: neutral sRGB rendering. Output: E-P7 look.\n")
        fh.write(f"LUT_3D_SIZE {N}\nDOMAIN_MIN 0.0 0.0 0.0\nDOMAIN_MAX 1.0 1.0 1.0\n")
        for r, gr, b in out:
            fh.write(f"{r:.6f} {gr:.6f} {b:.6f}\n")
    report.append((short, path, miss.mean() * 100, err))

for short, path, pm, err in report:
    print(f"{short:9s} -> {path}  (extrapolated nodes {pm:.1f}%, fit error mean/median/p99 {err[0]:.2f}/{err[1]:.2f}/{err[2]:.2f} of 255)")
