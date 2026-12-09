#!/usr/bin/env python3
"""Fill Sony's 1x1 placeholder images in Picture Effect+ builds.

Sony's store delivers Picture Effect+ stripped per camera: real images only in the folder
for that camera's screen type, 1x1 placeholders in the other one:
  * drawable-long-*     used by e.g. RX100 III, A7 II   (square pixels)
  * drawable-notlong-*  used by e.g. A6300              (artwork squeezed to 3/4 width)
A build from a copy stripped for the other screen type shows no icons at all.

For every placeholder this fills in, in order of preference:
  1. the same file from a donor APK that has the real image (e.g. your camera's own copy),
  2. the real image from the other screen-type folder, re-proportioned by 4/3 (or 3/4),
     which matches Sony's own long/notlong pairs to within resampling noise,
  3. the other folder's image unchanged, if Pillow is not installed.
9-patch images are never resampled.

Stand-alone: fix an already built APK and re-sign it with tools/debug.pem
  python3 tools/screen_assets.py -i Olympus_EP7_Camera.apk -o Olympus_EP7_Camera_fixed.apk --donor <your camera's Picture Effect+>.apk
"""
import io, os, struct, sys, zipfile, argparse, tempfile

LONG, NOTLONG = '-long-', '-notlong-'
STRETCH_TO_LONG = 4.0 / 3.0

try:
    from PIL import Image
except ImportError:          # build still works, just without re-proportioning
    Image = None


def png_size(data):
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        return None
    return struct.unpack('>II', data[16:24])


def is_placeholder(data):
    s = png_size(data)
    return s is not None and s[0] <= 1 and s[1] <= 1


def is_ninepatch(name, data):
    return name.endswith('.9.png') or b'npTc' in data


def counterpart(path):
    if LONG in path:
        return path.replace(LONG, NOTLONG, 1), STRETCH_TO_LONG
    if NOTLONG in path:
        return path.replace(NOTLONG, LONG, 1), 1.0 / STRETCH_TO_LONG
    return None, None


def reproportion(data, factor):
    """Stretch/squeeze horizontally by factor about the centre, keeping the canvas size."""
    if Image is None or factor == 1.0:
        return data
    im = Image.open(io.BytesIO(data)).convert('RGBA')
    w, h = im.size
    nw = max(1, int(round(w * factor)))
    r = im.resize((nw, h), Image.LANCZOS)
    if nw >= w:
        out = r.crop(((nw - w) // 2, 0, (nw - w) // 2 + w, h))
    else:
        out = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        out.paste(r, ((w - nw) // 2, 0))
    buf = io.BytesIO()
    out.save(buf, 'PNG', optimize=True)
    return buf.getvalue()


def fill(files, donor=None, prefer_counterpart=()):
    """files/donor: {'res/drawable-long-nodpi/x.png': bytes}. Returns {path: new bytes}, stats."""
    donor = donor or {}
    changed, stats = {}, {'donor': 0, 'reproportioned': 0, 'copied': 0, 'left': 0}
    for path, data in files.items():
        if not path.endswith('.png') or not is_placeholder(data):
            continue
        other, factor = counterpart(path)
        if other is None:
            continue
        name = path.rsplit('/', 1)[-1]
        d = donor.get(path)
        if d is not None and not is_placeholder(d) and name not in prefer_counterpart:
            changed[path] = d; stats['donor'] += 1
            continue
        src = files.get(other)
        if src is None or is_placeholder(src):
            stats['left'] += 1
            continue
        if is_ninepatch(name, src) or Image is None:
            changed[path] = src; stats['copied'] += 1
        else:
            changed[path] = reproportion(src, factor); stats['reproportioned'] += 1
    return changed, stats


# ---------------------------------------------------------------- apktool working directory
def _res_files(work_dir):
    """Map 'res/...' -> absolute path, for apktool 2 (res/) and apktool 3 -r (unknown/res/)."""
    out = {}
    for base in (os.path.join(work_dir, 'res'), os.path.join(work_dir, 'unknown', 'res')):
        for root, _, names in os.walk(base):
            for n in names:
                full = os.path.join(root, n)
                rel = 'res/' + os.path.relpath(full, base).replace(os.sep, '/')
                out[rel] = full
    return out


def load_apk_res(apk_path):
    with zipfile.ZipFile(apk_path) as z:
        return {n: z.read(n) for n in z.namelist() if n.startswith('res/') and n.endswith('.png')}


def fill_work_dir(work_dir, donor_apk=None, prefer_counterpart=()):
    paths = _res_files(work_dir)
    files = {k: open(v, 'rb').read() for k, v in paths.items() if k.endswith('.png')}
    donor = load_apk_res(donor_apk) if donor_apk else None
    changed, stats = fill(files, donor, prefer_counterpart)
    for k, data in changed.items():
        with open(paths[k], 'wb') as f:
            f.write(data)
    return stats


# ---------------------------------------------------------------- fix a built APK in place
def main():
    ap = argparse.ArgumentParser(description="Fill 1x1 placeholder icons in a built Picture Effect+ mod APK and re-sign it")
    ap.add_argument('-i', '--input', required=True)
    ap.add_argument('-o', '--output', required=True)
    ap.add_argument('--donor', help="APK with real images for your screen type (e.g. the copy from your camera)")
    a = ap.parse_args()
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, here)
    from sign_apk import sign_apk

    icons_dir = os.path.join(os.path.dirname(here), 'src', 'icons')
    mod_icons = set(os.listdir(icons_dir)) if os.path.isdir(icons_dir) else set()
    files = load_apk_res(a.input)
    donor = load_apk_res(a.donor) if a.donor else None
    changed, stats = fill(files, donor, prefer_counterpart=mod_icons)
    print(f"Filled placeholders: {stats['donor']} from donor, {stats['reproportioned']} re-proportioned, "
          f"{stats['copied']} copied, {stats['left']} left (no source)")
    tmp = tempfile.NamedTemporaryFile(suffix='.apk', delete=False).name
    with zipfile.ZipFile(a.input) as zin, zipfile.ZipFile(tmp, 'w') as zout:
        for it in zin.infolist():
            if it.filename.startswith('META-INF/'):
                continue
            zi = zipfile.ZipInfo(it.filename, date_time=it.date_time)
            zi.compress_type = it.compress_type; zi.external_attr = it.external_attr
            zout.writestr(zi, changed.get(it.filename, zin.read(it.filename)))
    sign_apk(tmp, a.output)
    os.remove(tmp)


if __name__ == '__main__':
    main()
