#!/usr/bin/env python3
"""Rebrand an already-built, known-working mod APK (e.g. PictureEffectPlus_Ricoh.apk) as the
Olympus EP7 app: full Olympus colours AND names.

Only the mod's own parts are replaced; all patched Sony code is kept exactly as in the working APK:
  1. RicohHook.smali   -> this project's src/smali/RicohHook.smali (Olympus colours, names, guides)
  2. MenuData.xml      -> Olympus EP7 menu titles
  3. resources.arsc    -> app name 'Olympus EP7' / '奧林巴斯 EP7' / '奥林巴斯 EP7'
Then it is rebuilt with apktool and signed with tools/debug.pem.

usage:
  python3 tools/generate_ricoh_hook.py        (only if you changed colours/names)
  python3 tools/rebrand_apk.py -i PictureEffectPlus_Ricoh.apk -o Olympus_EP7_Camera.apk
"""
import os, sys, shutil, argparse, tempfile, re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import patch_apk                      # run_cmd (Windows-safe), check_requirements, patch_resources_arsc
from update_menu_data import update_menu_data
from sign_apk import sign_apk

HOOK_REL = os.path.join('smali', 'com', 'sony', 'imaging', 'app', 'pictureeffectplus', 'shooting', 'camera', 'RicohHook.smali')


def main():
    ap = argparse.ArgumentParser(description="Rebrand a working mod APK with the Olympus EP7 hook, menu titles and app name")
    ap.add_argument('-i', '--input', required=True, help="Working mod APK, e.g. PictureEffectPlus_Ricoh.apk")
    ap.add_argument('-o', '--output', default='Olympus_EP7_Camera.apk')
    ap.add_argument('--keep', action='store_true', help="Keep the temporary working directory")
    ap.add_argument('--donor', help="APK with real images for your camera's screen type (fills Sony's 1x1 placeholders)")
    a = ap.parse_args()

    patch_apk.check_requirements()
    hook_src = os.path.join(ROOT, 'src', 'smali', 'RicohHook.smali')
    if not os.path.exists(hook_src):
        sys.exit("src/smali/RicohHook.smali missing - run: python3 tools/generate_ricoh_hook.py")

    work = tempfile.mkdtemp(prefix='olympus_rebrand_')
    print(f"==> Working directory: {work}")
    try:
        print("==> [1/5] Decompiling (no-res mode) ...")
        patch_apk.run_cmd(['apktool', 'd', '-r', '-f', os.path.abspath(a.input), '-o', work])

        ver = patch_apk.read_version_name(os.path.join(work, 'AndroidManifest.xml'))
        print(f"    Picture Effect+ base version: {ver or 'unknown'}")

        hook_dst = os.path.join(work, HOOK_REL)
        if not os.path.exists(hook_dst):
            sys.exit("This APK has no RicohHook - it is not a built mod APK. Use tools/patch_apk.py on Sony's original 1.31 APK instead.")

        print("==> [2/5] Replacing RicohHook.smali with the Olympus EP7 hook (+ CustomLut.smali) ...")
        shutil.copyfile(hook_src, hook_dst)
        shutil.copyfile(os.path.join(ROOT, 'src', 'smali', 'CustomLut.smali'),
                        os.path.join(os.path.dirname(hook_dst), 'CustomLut.smali'))

        print("==> [3/5] Updating MenuData.xml titles ...")
        update_menu_data(os.path.join(work, 'assets', 'MenuData.xml'))

        print("==> [4/5] Renaming the app in resources.arsc ...")
        patch_apk.patch_resources_arsc(os.path.join(work, 'resources.arsc'))

        from screen_assets import fill_work_dir
        st = fill_work_dir(work, a.donor, prefer_counterpart=set(os.listdir(os.path.join(ROOT, 'src', 'icons'))))
        print(f"    Filled placeholder images: {st['donor']} from donor, {st['reproportioned']} re-proportioned, {st['copied']} copied")

        print("==> [5/5] Rebuilding and signing ...")
        unsigned = os.path.join(work, 'unsigned.apk')
        patch_apk.run_cmd(['apktool', 'b', work, '-o', unsigned])
        sign_apk(unsigned, a.output)
        print(f"\nDone: {a.output}")
        print("Install:  adb install -r " + os.path.basename(a.output) +
              "   (if it says INCONSISTENT_CERTIFICATES: adb uninstall com.sony.imaging.app.pictureeffectplus first)")
    finally:
        if a.keep:
            print(f"Kept working directory: {work}")
        else:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == '__main__':
    main()
