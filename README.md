<p align="center">
  <strong>mmd2ae-python</strong><br/>
  VMD camera motion → After Effects `.jsx` composition script<br/>
  <sub>stdlib-only · no third-party dependencies</sub>
</p>

<p align="center">
  English | <a href="./README-zh.md">简体中文</a>
</p>

---

## What it does

**Convert MMD camera motion from a `.vmd` file into an After Effects `.jsx`
composition script.** The output reproduces the spatial data produced by MMD2AE,
so the camera and null layers land in exactly the same 3D space — ready for
AE compositing (glows, tracked lights, titles, etc.).

> Uses only the Python standard library — no dependencies, no venv needed.

---

## Credits

The conversion algorithm is implemented to match the behavior of the free tool
**MMD2AE** (VMD → AE script) and follows the public **MMD VMD** file format spec.
Big thanks to the original author. This project is an independent
clean-room-style implementation written for interoperability; it is **not**
affiliated with MMD2AE.

---

## Structure

```
mmd2ae-python/
├── main.py            # CLI entry: parse VMD → convert → render jsx
├── parse_vmd.py       # VMD camera-frame binary parser
├── convert.py         # VMD frames → AE attribute tracks (coords / zoom baking)
├── render_jsx.py      # attribute tracks → .jsx script text
├── tools/
│   ├── compare_jsx.py      # keyframe-by-keyframe comparison vs MMD2AE output
│   └── gen_camera_vmd.py   # generate a synthetic camera VMD (for tests)
├── tests/data/
│   └── rotation_test_camera.vmd   # clean synthetic sample (no user data)
├── LICENSE            # MIT
└── README.md
```

## Requirements

- Python 3.8+ (uses `dataclasses`, f-strings)
- No third-party dependencies

---

## Usage

Command line format:

```bash
python3 main.py <input.vmd> [output.jsx] [options]
```

Default output follows the MMD2AE convention (1080×1920 / 60fps):

```bash
python3 main.py tests/data/rotation_test_camera.vmd out.jsx
```

Specify resolution & frame rate (e.g. 4K):

```bash
python3 main.py "camera.vmd" out.jsx --width 2160 --height 3840 --fps 60
```

Dump camera frames as JSON to inspect the parse:

```bash
python3 main.py camera.vmd --json
```

### Options

| Option | Effect | Default |
|--------|--------|---------|
| `vmd` | input VMD camera file (positional) | required |
| `out` | output jsx path; omit to print to stdout | — |
| `--width` / `--height` | comp resolution. `height` also drives zoom; both set offset center | `1080` / `1920` |
| `--fps` | comp frame rate; also the zoom baking rate | `60` |
| `--vmd-fps` | VMD base frame rate, `frame/vmd_fps` → seconds | `30` |
| `--scale` | MMD units → AE pixels | `20` (MMD2AE value) |
| `--offset` | translate `x,y,z`; default = comp center `(w/2,h/2,0)` | comp center |

### Defaults

- `scale = 20`: MMD units mapped to AE pixels.
- `offset = comp center`: shift coordinates to the canvas center.
- `zoom = height / (2·tan(fov/2))` from fov, resolution-sensitive.
- `setSpatialAutoBezierAtKey(.., false)` on every position/anchorPoint key for
  linear motion between keyframes.

### Raw / literal mode

When you want the "unscaled, unshifted" raw coordinates:

```bash
python3 main.py camera.vmd out_raw.jsx --scale 1 --offset 0,0,0 --width 1080 --height 1920
```

---

## Verification

Feed the **same VMD** to this tool and to MMD2AE, then compare keyframes:

1. Generate output:
   ```bash
   python3 main.py "camera.vmd" myself.jsx --width 1080 --height 1920
   ```
2. Compare against MMD2AE output:
   ```bash
   python3 tools/compare_jsx.py "MMD2AE_output.jsx" myself.jsx
   ```

`compare_jsx.py` reports keyframe counts per property, zoom timing differences,
and the max per-value error on shared timestamps.
There is no universal pass number — it depends on the VMD — but the general rule is:

- position / anchorPoint / rotation keyframe counts equal between your output and MMD2AE;
- zoom keyframe counts equal, timings match 1:1, error within float precision (~1e-6);
- `setSpatialAutoBezierAtKey` call count consistent.

For the bundled sample (`rotation_test_camera.vmd`, 61 source frames,
1080×1920 @ 60fps), the expected counts are: position=61, anchorPoint=61,
rotation(x/y/z)=61 each, zoom=115.

---

## Known differences vs MMD2AE

1. **Keyframe density**: MMD2AE's "per-frame" export writes one keyframe per comp
   frame with stepped source values (e.g. 61 source keys → 121 keyframes). This
   tool writes only at **source VMD keyframe moments** (61). Values at source
   times match exactly; only the density of intermediate frames differs.
2. **fov interpolation for zoom**: MMD eases fov with Bezier curves; this tool uses
   **linear** interpolation between fov keyframes, matching MMD2AE only where they
   share the same sampling. Values match at fov keyframe times; middle frames may
   differ. To match middle frames too you'd need to replicate the Bezier easing.

**Recommended default**: write at source VMD keyframe moments + linear fov —
verified passing on all channels of the bundled test VMD.

---

## Tests

- Bundled clean sample: `tests/data/rotation_test_camera.vmd` (synthetic,
  generated by `tools/gen_camera_vmd.py`, no user data).
- To regenerate a synthetic camera VMD, point it at any real VMD to reuse its
  header / interpolation block:
  ```bash
  python3 tools/gen_camera_vmd.py --out tests/data/rotation_test_camera.vmd \
    --source /path/to/any_camera.vmd --frames 61
  ```

---

## License

[MIT](./LICENSE)