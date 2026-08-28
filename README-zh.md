<p align="center">
  <strong>mmd2ae-python</strong><br/>
  VMD 相机动作 → After Effects `.jsx` 合成脚本<br/>
  <sub>纯 Python 标准库 · 无第三方依赖</sub>
</p>

<p align="center">
  <a href="./README.md">English</a> | 简体中文
</p>

---

## 这个工具能做什么

**把 MMD 相机的 VMD 动作数据转换成 After Effects 可导入的 `.jsx` 合成脚本。**
输出与 **MMD2AE** 导出的空间数据完全一致，使相机与空对象落在完全相同的 3D 空间，
可直接用于 AE 后期合成（光晕、跟踪灯光、标题等）。

> 仅使用 Python 标准库，无第三方依赖，也无需虚拟环境。

---

## 致谢

本项目的转换算法旨在复刻免费工具 **MMD2AE**（VMD→AE 脚本）的行为，并遵循公开的
**MMD VMD** 文件格式规范。在此对原始工具作者表示感谢。本项目为独立实现，仅用于
互通/对拍，**与 MMD2AE 无隶属关系**。

---

## 目录结构

```
mmd2ae-python/
├── main.py            # CLI 入口：解析 VMD -> 转换 -> 渲染 jsx
├── parse_vmd.py       # VMD 相机帧二进制解析
├── convert.py         # VMD 帧 -> AE 属性轨道（坐标变换 / zoom 烘焙）
├── render_jsx.py      # 把属性轨道渲染成 .jsx 脚本
├── tools/
│   ├── compare_jsx.py      # 与 MMD2AE 输出的逐帧对拍工具
│   └── gen_camera_vmd.py   # 生成合成的相机 VMD（用于测试）
├── tests/data/
│   └── rotation_test_camera.vmd   # 干净合成样例（无用户数据）
├── LICENSE            # MIT
└── README.md
```

## 环境要求

- Python 3.8+（用到了 `dataclasses`、f-string）
- 无第三方依赖

---

## 使用方法

命令行格式：

```bash
python3 main.py <输入.vmd> [输出.jsx] [选项]
```

不带任何选项即按 MMD2AE 约定输出（合成 1080×1920 / 60fps）：

```bash
python3 main.py tests/data/rotation_test_camera.vmd out.jsx
```

指定分辨率与帧率（例如 4K）：

```bash
python3 main.py "相机动作.vmd" out.jsx --width 2160 --height 3840 --fps 60
```

只转储 VMD 相机帧内容为 JSON（用于检查解析是否正确）：

```bash
python3 main.py 相机动作.vmd --json
```

### 参数说明

| 参数 | 作用 | 默认值 |
|------|------|--------|
| `vmd` | 输入的 VMD 相机动作文件（位置参数） | 必填 |
| `out` | 输出 jsx 路径；省略则打印到屏幕 | — |
| `--width` / `--height` | 合成分辨率。`height` 还决定 zoom，两者共同决定 offset 中心 | `1080` / `1920` |
| `--fps` | 合成帧率，同时是 zoom 的烘焙频率 | `60` |
| `--vmd-fps` | VMD 基准帧率，`frame/vmd_fps` 换算为秒 | `30` |
| `--scale` | MMD 单位 -> AE 像素的比例因子 | `20`（MMD2AE 固定值）|
| `--offset` | 位移 `x,y,z`。默认不传自动取合成中心 `(w/2,h/2,0)` | 合成中心 |

### 默认约定

- `scale = 20`：MMD 单位映射到 AE 像素。
- `offset = 合成中心`：把坐标平移到画布中央。
- `zoom` 按 `height / (2·tan(fov/2))` 由 fov 换算，并对分辨率敏感。
- 对每个 position / anchorPoint 关键帧关闭空间自动贝塞尔，保证关键帧间直线运动。

### 直译模式（做纯坐标对拍）

需要拿到"未做任何缩放/位移对齐"的原始坐标时：

```bash
python3 main.py 相机动作.vmd out_raw.jsx --scale 1 --offset 0,0,0 --width 1080 --height 1920
```

---

## 验证方法

用**同一个 VMD**，分别由本工具和 MMD2AE 导出 jsx，再做逐帧对拍：

1. 生成自己的输出：
   ```bash
   python3 main.py "相机动作.vmd" myself.jsx --width 1080 --height 1920
   ```
2. 与 MMD2AE 导出的脚本对比：
   ```bash
   python3 tools/compare_jsx.py "MMD2AE导出的.jsx" myself.jsx
   ```

`compare_jsx.py` 会输出各属性关键帧数量、zoom 时间点差异、以及共同时间点上的最大数值误差。
没有通用的通过数值——取决于具体 VMD——但通用规则是：

- position / anchorPoint / 旋转的关键帧数量在两边一致；
- zoom 关键帧数量一致、时间点完全一一对应、误差在浮点精度内（约 1e-6）；
- `setSpatialAutoBezierAtKey` 调用次数一致。

对随包样例 `rotation_test_camera.vmd`（61 源帧，1080×1920 @ 60fps）的预期数量：
position=61、anchorPoint=61、旋转(x/y/z)各=61、zoom=115。

---

## 与 MMD2AE 的已知差异

1. **关键帧密度**：MMD2AE 若以"逐帧输出"模式导出，会把 position/anchorPoint/rotation
   写成每个合成帧一个、值按源关键帧**阶梯保持**（如 61 个源点展开为 121 个关键帧）。
   本工具按**源 VMD 关键帧时刻**输出（61 个）。两者在源关键帧时刻上的数值完全一致，
   仅中间重复帧的密度不同。
2. **zoom 的 fov 插值**：MMD 的 fov 抖动用贝塞尔曲线插值；本工具在中间帧用**线性近似**，
   只在与 MMD2AE 相同采样方式下才对得齐。在 fov 关键帧时刻两者数值一致，中间帧存在
   插值模型差异。若需中间帧也逐帧一致，需按贝塞尔插值复刻 fov 曲线。

**默认（推荐）口径**：按"源 VMD 关键帧时刻输出 + 线性 fov 近似"，在测试 VMD 的所有
通道上实测通过。

---

## 测试

- 随包干净样例：`tests/data/rotation_test_camera.vmd`（由 `tools/gen_camera_vmd.py`
  合成，无用户数据）。
- 如需重新生成合成相机 VMD，用任意真实相机 VMD 作为 `--source` 复用其头部与插值块：
  ```bash
  python3 tools/gen_camera_vmd.py --out tests/data/rotation_test_camera.vmd \
    --source /path/to/any_camera.vmd --frames 61
  ```

---

## 许可

[MIT](./LICENSE)