#!/usr/bin/env python3
"""Runs src/smali/CustomLut.smali (via smali_sim) on .cube files and compares the result with
tools/color_bench/decompose_cube.py. Usage: python3 tools/custom_lut/test_custom_lut.py [cube ...]"""
import os, sys, shutil, tempfile, time, glob
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.dirname(__file__))
from smali_sim import run, check
from tools.color_bench.decompose_cube import decompose_cube
SMALI = os.path.join(ROOT, 'src', 'smali', 'CustomLut.smali')

def card_with(cube_src, name='MYLOOK~1.CUB'):
    root = tempfile.mkdtemp(); os.makedirs(os.path.join(root, 'EP7LUT'))
    if cube_src: shutil.copy(cube_src, os.path.join(root, 'EP7LUT', name))
    return root

def gamma_ints(b):
    return [(b[2*i] & 0xff) | ((b[2*i+1] & 0xff) << 8) for i in range(1024)]

def main():
    errs = check(SMALI)
    if errs: print('\n'.join(errs)); sys.exit(1)
    print('static check: OK')
    cubes = sys.argv[1:] or sorted(glob.glob(os.path.join(ROOT, '*.cube')))
    ok = True
    for c in cubes:
        ref = decompose_cube(c)
        rm = [v for row in ref['matrix_q10'] for v in row]; rg = ref['gamma_1024']
        root = card_with(c)
        t = time.time(); m, g, n1 = run(SMALI, root); t1 = time.time() - t
        cache = os.path.join(root, 'EP7LUT', 'STANDARD.TXT')
        t = time.time(); m2, g2, n2 = run(SMALI, root); t2 = time.time() - t
        same = m == rm and gamma_ints(g) == rg and m2 == m and g2 == g
        ok &= same
        print(f"{os.path.basename(c)[:30]:30s} {'MATCH' if same else 'DIFF '}  first run {n1:>8d} insns  cached {n2:>6d} insns  cache={os.path.isfile(cache)}")
        if not same:
            print('   smali', m, ' ref', rm, ' curve diffs', sum(a != b for a, b in zip(gamma_ints(g), rg)))
        shutil.rmtree(root)
    sys.exit(0 if ok else 1)

if __name__ == '__main__':
    main()
