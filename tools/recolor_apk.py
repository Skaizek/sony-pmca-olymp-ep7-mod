#!/usr/bin/env python3
"""Recolour an already-built, known-working mod APK (e.g. PictureEffectPlus_Ricoh.apk) with the
Olympus EP7 presets WITHOUT decompiling or rebuilding it.

Only data inside classes.dex is overwritten in place: the five 3x3 matrices, the five 1024-point
tone curves and the retro-photo LB shift literal. Every other byte of code stays identical, then
the APK is re-signed with tools/sign_apk.py (same key as the normal build: tools/debug.pem).

usage: python3 tools/recolor_apk.py -i PictureEffectPlus_Ricoh.apk -o PictureEffectPlus_Olympus_EP7.apk
"""
import os, sys, re, struct, zipfile, argparse, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.path.insert(0, ROOT)
from dexpatch import Dex, payload, replace_once
from sign_apk import sign_apk

OLD_M = {'pos': [991, 203, -170, -21, 1059, -14, 48, 260, 716],
         'neg': [848, -54, 230, 169, 641, 214, 66, 278, 680],
         'hcbw': [276, 633, 115] * 3,
         'daido': [625, 386, 13] * 3,
         'xpro': [1118, -62, -32, -23, 1070, -23, -45, -29, 1098]}
NEW_M = {'pos': [1178, -170, 16, 18, 986, 20, -45, -33, 1102],     # Olympus EP7 Natural
         'neg': [1248, -197, -27, 20, 961, 43, -41, -75, 1140],    # Olympus EP7 Vivid
         'hcbw': [1215, -174, -17, 44, 963, 17, -20, -51, 1095],   # Olympus EP7 Portrait
         'daido': [276, 633, 115] * 3,                             # Olympus EP7 Monotone
         'xpro': [1024, 0, 0, 0, 1024, 0, 0, 0, 1024]}             # Custom LUT slot (neutral fallback)
SLOTS = ['pos', 'neg', 'hcbw', 'daido', 'xpro']   # order of the gamma payloads in RicohHook


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('-i', '--input', required=True); ap.add_argument('-o', '--output', required=True)
    a = ap.parse_args()
    sys.argv = ['x']
    from tools.generate_ricoh_hook import curves as new_curves   # Olympus curves from the .cube files

    with zipfile.ZipFile(a.input) as z:
        dex = Dex(z.read('classes.dex'))
    d = dex.d
    for k in SLOTS:
        replace_once(d, payload(OLD_M[k], 4), payload(NEW_M[k], 4))
    hdr = struct.pack('<HHI', 0x300, 1, 2048)
    offs = [m.start() for m in re.finditer(re.escape(hdr), bytes(d))]
    assert len(offs) == 5, f"expected 5 tone-curve tables, found {len(offs)}"
    for k, o in zip(SLOTS, offs):
        d[o + 8:o + 8 + 2048] = bytes(new_curves[k])
    off, n = dex.find_code('Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/RicohHook;', 'getWhitebalanceShiftLB')
    code = bytes(d[off:off + 2 * n])
    hits = [i for i in range(0, len(code), 2) if code[i:i + 2] == b'\x12\x20']
    assert len(hits) <= 1, hits
    if hits:
        d[off + hits[0] + 1] = 0x00
    new_dex = dex.finalize()
    print("Recoloured: 5 matrices, 5 tone curves, LB shift")

    tmp = tempfile.NamedTemporaryFile(suffix='.apk', delete=False).name
    with zipfile.ZipFile(a.input) as zin, zipfile.ZipFile(tmp, 'w') as zout:
        for it in zin.infolist():
            if it.filename.startswith('META-INF/'):
                continue
            zi = zipfile.ZipInfo(it.filename, date_time=it.date_time)
            zi.compress_type = it.compress_type; zi.external_attr = it.external_attr
            zout.writestr(zi, new_dex if it.filename == 'classes.dex' else zin.read(it.filename))
    sign_apk(tmp, a.output)
    os.remove(tmp)


if __name__ == '__main__':
    main()
