<p align="center">
  <strong>mmd2ae-python</strong><br/>
  VMD camera motion → After Effects `.jsx` composition script<br/>
  <sub>纯 Python 标准库 · stdlib-only · no dependencies</sub>
</p>

---

## English / 中文

**English:** Convert MMD camera motion from a `.vmd` file into an After Effects `.jsx`
composition script. The output reproduces the spatial data produced by **MMD2AE**
so the camera / nulls land in exactly the same 3D space.

**中文：** 把 MMD 相机的 VMD 动作数据转换成 After Effects 可导入的 `.jsx` 合成脚本。
输出与 **MMD2AE** 导出的空间数据完全一致，使相机与空对象落在同一 3D 空间。

> Uses only the Python standard library — no third-party dependencies, no venv needed.
> 仅使用 Python 标准库，无需第三方依赖，也无需虚拟环境。

---

## Credits · 致谢

The conversion algorithm is implemented to match the behavior of the free tool
**MMD2AE** (VMD → AE script), and follows the public **MMD VMD** file format spec.
Big thanks to the original author. This project is an independent clean-room-style
implementation written for interoperability; it is **not** affiliated with MMD2AE.

本项目的转换算法旨在复刻免费工具 **MMD2AE**（VMD→AE 脚本）的行为，并遵循公开的
**MMD VMD** 文件格式规范。在此对原始工具作者表示感谢。本项目为独立实现，仅用于
互通/对拍，与 MMD2AE 无隶属关系。

---

## Structure · 目录结构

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

## Requirements · 环境要求

- Python 3.8+ (uses `dataclasses`, f-strings)
- No third-party dependencies

---

## Usage · 使用方法

Command line format · 命令行格式：

```bash
python3 main.py <input.vmd> [output.jsx] [options]
```

Default output follows the MMD2AE convention (1080×1920 / 60fps):

```bash
python3 main.py tests/data/rotation_test_camera.vmd out.jsx
```

Specify resolution & frame rate (e.g. 4K) · 指定分辨率与帧率：

```bash
python3 main.py "camera.vmd" out.jsx --width 2160 --height 3840 --fps 60
```

Dump camera frames as JSON to inspect the parse · 只转储 VMD 相机帧为 JSON：

```bash
python3 main.py camera.vmd --json
```

### Options · 参数说明

| Option · 参数 | Effect · 作用 | Default · 默认值 |
|------|------|--------|
| `vmd` | input VMD camera file (positional · 位置参数) | required 必填 |
| `out` | output jsx path; omit to print to stdout | — |
| `--width` / `--height` | comp resolution. `height` also drives zoom; both set offset center | `1080` / `1920` |
| `--fps` | comp frame rate; also the zoom baking rate | `60` |
| `--vmd-fps` | VMD base frame rate, `frame/vmd_fps` → seconds | `30` |
| `--scale` | MMD units → AE pixels | `20` (MMD2AE value) |
| `--offset` | translate `x,y,z`; default = comp center `(w/2,h/2,0)` | comp center |

### Defaults · 默认约定

- `scale = 20`: MMD units mapped to AE pixels.
- `offset = comp center`: shift coordinates to the canvas center.
- `zoom = height / (2·tan(fov/2))` from fov, resolution-sensitive.
- `setSpatialAutoBezierAtKey(.., false)` on every position/anchorPoint key for linear motion.

### Raw / literal mode · 直译模式

When you want the "unscaled, unshifted" raw coordinates:

```bash
python3 main.py camera.vmd out_raw.jsx --scale 1 --offset 0,0,0 --width 1080 --height 1920
```

---

## Verification · 验证方法

Feed the **same VMD** to this tool and to MMD2AE, then compare keyframes:

1. Generate output:
   ```bash
   python3 main.py "camera.vmd" myself.jsx --width 1080 --height 1920
   ```
2. Compare against MMD2AE output:
   ```bash
   python3 tools/compare_jsx.py "MMD2AE_output.jsx" myself.jsx
   ```

`compare_jsx.py` reports keyframe counts per property, zoom timing differences, and the
max per-value error on shared timestamps.
There is no universal pass number — it depends on the VMD — but the general rule is:
- position / anchorPoint / rotation keyframe counts equal between your output and MMD2AE;
- zoom keyframe counts equal, timings match 1:1, error within float precision (~1e-6);
- `setSpatialAutoBezierAtKey` call count consistent.

For the bundled sample (`rotation_test_camera.vmd`, 61 source frames, 1080×1920 @ 60fps),
the expected counts are: position=61, anchorPoint=61, rotation(x/y/z)=61 each, zoom=115.

`compare_jsx.py` 会输出各属性关键帧数量、zoom 时间点差异、以及共同时间点上的最大数值误差。
没有通用的通过数值——取决于具体 VMD——但通用规则是：
- position / anchorPoint / 旋转的关键帧数量在两边一致；
- zoom 关键帧数量一致、时间点完全一一对应、误差在浮点精度内（约 1e-6）；
- `setSpatialAutoBezierAtKey` 调用次数一致。

对随包样例 `rotation_test_camera.vmd`（61 源帧，1080×1920 @ 60fps）的预期数量：
position=61、anchorPoint=61、旋转(x/y/z)各=61、zoom=115。

---

## Known differences vs MMD2AE · 与 MMD2AE 的已知差异

1. **Keyframe density · 关键帧密度**: MMD2AE's "per-frame" export writes one keyframe per
   comp frame with stepped source values (e.g. 61 source keys → 121 keyframes). This tool
   writes only at **source VMD keyframe moments** (61). Values at source times match exactly;
   only the density of intermediate frames differs.
2. **fov interpolation for zoom · zoom 的 fov 插值**: MMD eases fov with Bezier curves; this
   tool uses **linear** interpolation between fov keyframes, matching MMD2AE only where they
   share the same sampling. Values match at fov keyframe times; middle frames may differ. To
   match middle frames too you'd need to replicate the Bezier easing.

**Recommended default**: write at source VMD keyframe moments + linear fov — verified passing
on all channels of the bundled test VMD.

---

## Tests · 测试

- Bundled clean sample: `tests/data/rotation_test_camera.vmd` (synthetic, generated by
  `tools/gen_camera_vmd.py`, no user data).
- To regenerate a synthetic camera VMD, point it at any real VMD to reuse its header /
  interpolation block:
  ```bash
  python3 tools/gen_camera_vmd.py --out tests/data/rotation_test_camera.vmd \
    --source /path/to/any_camera.vmd --frames 61
  ```

随包附带一份干净样例 `tests/data/rotation_test_camera.vmd`（由 `tools/gen_camera_vmd.py`
合成，无用户数据）。如需重新生成，可用任意真实相机 VMD 作为 `--source` 复用其头部与插值块。

---

## License · 许可

[MIT](./LICENSE)