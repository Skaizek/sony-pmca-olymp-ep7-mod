# Olympus PEN E-P7 looks

The five presets of this mod reproduce Olympus PEN E-P7 picture modes on Sony PMCA cameras.

| Menu slot (Sony key) | Preset | LUT | Matrix (Q10, rows sum to 1024) | WB LB/CC |
|---|---|---|---|---|
| 1 `pop-color` | Olympus EP7 Natural | `Olympus_EP7_Natural.cube` | 1178, -170, 16 / 18, 986, 20 / -45, -33, 1102 | 0 / 0 |
| 2 `retro-photo` | Olympus EP7 Vivid | `Olympus_EP7_Vivid.cube` | 1248, -197, -27 / 20, 961, 43 / -41, -75, 1140 | 0 / 0 |
| 3 `richtone-mono` | Olympus EP7 Portrait | `Olympus_EP7_Portrait.cube` | 1215, -174, -17 / 44, 963, 17 / -20, -51, 1095 | 0 / 0 |
| 4 `rough-mono` | Olympus EP7 Monotone | Natural tone curve | 276, 633, 115 (all rows, BT.601 luma) | 0 / 0 |
| 5 `watercolor` | Custom LUT | your `.cube` from `EP7LUT` (identity `Olympus_EP7_Standard.cube` fallback) | identity | 0 / 0 |

The hook turns Sony's own picture effect off and sets the Standard creative style before applying a preset, so any slot can hold any look.

![E-P7 looks on a colour chart](images/Olympus_EP7_looks_preview.png)

## How the LUTs were made

Source: Adobe's camera-matching profiles for the Olympus E-P7 (`Camera Natural`, `Camera Vivid`, `Camera Portrait`) and `Adobe Standard`, as installed with Lightroom / Camera Raw.

1. `tools/color_bench/dcp/dcp.py` parses each `.dcp` and reproduces Adobe's rendering pipeline: forward matrix → ProPhoto, HueSatMap, exposure offset, 3D LookTable (sRGB-encoded value axis), hue-preserving RGB tone curve, conversion to sRGB.
2. ~110k white-balanced camera colours are rendered through a **neutral baseline** and through each look. The baseline is Adobe Standard colour with the Camera Natural tone curve and exposure offset. This stands in for the Sony's own Standard rendering, which the hook selects before applying a preset.
3. A 33³ LUT is fitted from baseline → look. Samples where the baseline pipeline clips saturation or highlights are excluded, because they are many-to-one. Out-of-range look colours are gamut-compressed toward their own luminance rather than hard-clipped. Nodes outside the sampled gamut are filled by carrying over the nearest correction.
4. `tools/color_bench/decompose_cube.py` (unchanged) reduces each LUT to the hardware's 1024-point gamma table and 3×3 matrix.

Regenerate with:

```bash
python3 tools/color_bench/dcp/dcp_to_cube.py <folder with the .dcp files> .
python3 tools/generate_ricoh_hook.py
```

## Accuracy

| Look | LUT vs Adobe profile (avg ΔE00, chart at −1…+0.5 EV) | 1D+3×3 hardware vs LUT (avg / max ΔE00) |
|---|---|---|
| Natural | 0.5 – 1.0 | 1.96 / 4.13 |
| Vivid | 0.7 – 1.3 | 2.12 / 4.18 |
| Portrait | 0.7 – 1.5 | 1.92 / 4.60 |

For comparison, the shipped GR Positive and GR Negative LUTs decompose at 2.34 and 4.26 average ΔE00.

## Limits

- These are Adobe's interpretation of the E-P7 JPEG modes, not Olympus's in-camera processing.
- The hardware only has a tone curve and a 3×3 matrix. Hue-specific twists, such as Vivid's very bright saturated yellows and reds, come out somewhat tamer than in the LUT.
- The supplied "Standard" profile is Adobe Standard (Olympus has no Standard picture mode), so the Standard preset makes no colour change. If Lightroom lists other Olympus camera-matching profiles for your camera (for example i-Enhance or Muted), converting one would give a real fifth Olympus colour look.
- Monotone is not built from an Adobe profile. It is a neutral luminance B&W with the Natural tone curve.

## Your own LUT on the Custom LUT preset

The Custom LUT preset (`watercolor` slot) can load a `.cube` from the SD card instead of staying neutral.

1. On the **root of the SD card**, create a folder named `EP7LUT`.
2. Copy **one** `.cube` file into it. A short 8.3 name such as `CUSTOM.CUB` is safest. Long names also work: some cameras (e.g. A7 II) list the long name but can only open its 8.3 alias, and the loader handles that automatically. Keep only one `.cube`/`.CUB` file in the folder.
3. Open the app and select **Custom LUT**.

The first time after a new or changed LUT, the camera parses the file and fits the curve + matrix. This takes a few seconds, during which the screen pauses, when Custom LUT is first applied. It then writes `EP7LUT/STANDARD.TXT`, a cache of the curve and matrix. Later launches read only the cache, about 200x less work, so there's no noticeable delay. Taking photos is never slowed down.

* Changing the `.cube` (new name, size or date) re-parses it automatically on the next launch. Delete `STANDARD.TXT` to force a re-parse.
* If the LUT can't be used (not a 3D `.cube`, wrong point count, values out of the camera's range), Custom LUT stays neutral and `EP7LUT/ERROR.TXT` says why. It's removed after the next successful load.
* Remove the folder (or the `.cube`) to get neutral colour back.
* The hardware applies a tone curve + 3x3 matrix, not a full 3D LUT. Check how well a LUT survives with
  `python3 tools/color_bench/decompose_cube.py --cube MyLook.cube` (average ΔE00 ≲ 2–3 looks close).
  The camera computes exactly the same curve and matrix as this tool; the `STANDARD.TXT` values can be compared line by line.

Implementation: `src/smali/CustomLut.smali` (isolated class, every call wrapped in a catch-all in `RicohHook`), Java reference `tools/custom_lut/CustomLut.java`, checks: `python3 tools/custom_lut/test_custom_lut.py`.
