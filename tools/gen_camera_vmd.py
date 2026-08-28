"""
生成带明显旋转的 VMD 相机测试动作。

用于验证 MMD2AE / 本工具在"旋转"通道上的转换是否正确——现有测试动作
rotation 几乎为 0, 测不出旋转正负号/轴向差异。本脚本合成一份:

  - yaw    (rotation.y): 0~360° 完整扫过一圈
  - pitch  (rotation.x): ±25° 摆动
  - roll   (rotation.z): ±30° 明显侧倾/横滚
  - distance / location / fov 也同时取不同取值范围

头部与插值块复用真实 VMD 文件(保证字节级兼容, MMD/MMD2AE 可原样读取),
仅替换数值。用法:

  python3 gen_camera_vmd.py [-o out.vmd] [--source <真实vmd模板>] [--frames N]
"""

import argparse
import math
import os
import struct
import sys

# tools/ 下的脚本需要能 import 上级目录的模块。
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from parse_vmd import CAMERA_FRAME_SIZE, load_vmd


def synth_frames(n: int):
    """生成 n 帧相机数据(弧度), 每帧 (frame, distance, loc, rot, fov)。"""
    out = []
    for i in range(n):
        t = i / n  # 0..~1 平滑推进
        # yaw: 完整扫一圈 0~360°；pitch/roll: 明显摆动
        ry = 2.0 * math.pi * (i / (n - 1))
        rx = math.radians(25.0 * math.sin(2.0 * math.pi * i / max(12.0, n / 2)))
        rz = math.radians(30.0 * math.sin(2.0 * math.pi * i / max(8.0, n / 3)))
        # distance: 80~160 变化(避开 0)
        dist = 120.0 + 40.0 * math.sin(2.0 * math.pi * i / max(10.0, n / 2))
        # location: XZ 走圆 + Y 起伏, 给出真实推拉/平移
        a = 2.0 * math.pi * i / max(12.0, n / 2)
        loc = (
            100.0 + 50.0 * math.cos(a),
            150.0 + 40.0 * math.sin(2.0 * math.pi * i / max(8.0, n / 3)),
            100.0 + 50.0 * math.sin(a),
        )
        fov = int(round(35.0 + 15.0 * math.sin(2.0 * math.pi * i / max(10.0, n / 2))))
        out.append((i, dist, loc, (rx, ry, rz), fov))
    return out


def main():
    ap = argparse.ArgumentParser(description="生成带明显旋转的 VMD 相机测试动作")
    ap.add_argument("-o", "--out", default="旋转测试-相机.vmd", help="输出 VMD 路径")
    ap.add_argument("--source", required=True, help="复用头部/插值块的真实 VMD 模板(任意含相机帧的 VMD)")
    ap.add_argument("--frames", type=int, default=61, help="相机关键帧数量(默认 61, 约 2s@30fps)")
    args = ap.parse_args()
    n = args.frames

    # 读取真实 VMD 作为模板: 头部(0:50)和首个相机帧的插值块(24字节)
    tmpl = load_vmd(args.source)
    if not tmpl.camera_frames:
        raise SystemExit(f"模板文件无相机帧: {args.source}")
    src = open(args.source, "rb").read()
    header = src[0:50]  # magic(30) + 模型名(20)
    interp = tmpl.camera_frames[0].interpolation
    if len(interp) != 24:
        raise SystemExit("模板插值块长度异常")

    # 文件头: header(50) + 三个计数(12)。相机专用 => bone/morph 计数为 0。
    counts = struct.pack("<3i", 0, 0, n)
    blob = bytearray(header + counts)

    for frame, dist, loc, rot, fov in synth_frames(n):
        fx, fy, fz = loc
        block = (
            struct.pack("<if", frame, dist)
            + struct.pack("<3f", fx, fy, fz)
            + struct.pack("<3f", *rot)
            + bytes(interp)  # 24 字节插值块(复用模板)
            + struct.pack("<i", fov)
            + b"\x00"  # 尾部 1 字节填充
        )
        if len(block) != CAMERA_FRAME_SIZE:
            raise SystemExit(f"帧尺寸错误: {len(block)} != {CAMERA_FRAME_SIZE}")
        blob += block

    with open(args.out, "wb") as f:
        f.write(bytes(blob))
    print(f"written: {args.out}  (camera frames={n})")

    # 自检: 用解析器读回, 确认生成文件可被正常解析。
    back = load_vmd(args.out)
    assert len(back.camera_frames) == n, "round-trip 数量不一致"
    last = back.camera_frames[-1]
    print(
        "round-trip OK: 首帧=%.3f 末帧=%d  rot=%.3f,%.3f,%.3f(rad)"
        % (
            back.camera_frames[0].frame,
            last.frame,
            *last.rotation,
        )
    )


if __name__ == "__main__":
    main()