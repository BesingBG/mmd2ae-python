"""
mmd2ae-python CLI: 把 MMD 相机的 VMD 动作转换为 After Effects 的 .jsx 合成脚本。

用法:
  python main.py in.vmd out.jsx
  python main.py in.vmd out.jsx --scale 1 --offset 0,0,0 --width 1080 --height 1920 --fps 60
  python main.py in.vmd --json

默认采用 MMD2AE 的约定 (开箱即可复现 MMD2AE 的空间数据):
  scale  = 20 (MMD 单位 -> AE 像素)
  offset = 合成中心 (width/2, height/2)
要"直译"(纯坐标、不做方格对齐)做逐帧对拍时, 显式传 --scale 1 --offset 0,0,0。
"""

import argparse
import json
import os
import sys

import convert
import parse_vmd
import render_jsx


def parse_offset(s: str):
    parts = [float(p) for p in s.split(",")]
    if len(parts) != 3:
        raise argparse.ArgumentTypeError("offset 需为 x,y,z 三个数")
    return tuple(parts)


def main():
    ap = argparse.ArgumentParser(description="VMD 相机 -> AE jsx 转换")
    ap.add_argument("vmd", help="输入 VMD 文件")
    ap.add_argument("out", nargs="?", help="输出 jsx 路径 (省略则打印到 stdout)")
    ap.add_argument("--json", action="store_true", help="只转储 VMD 相机帧为 JSON")
    ap.add_argument("--scale", type=float, default=20.0, help="MMD 单位->AE 像素 (MMD2AE 固定 20)")
    ap.add_argument("--offset", type=parse_offset, default=None, help="位移 x,y,z (默认合成中心)")
    ap.add_argument("--width", type=float, default=1080, help="合成宽 (px)")
    ap.add_argument("--height", type=float, default=1920, help="合成高 (px), 影响 zoom")
    ap.add_argument("--fps", type=float, default=60, help="合成帧率, zoom 烘焙频率")
    ap.add_argument("--vmd-fps", type=float, default=30, help="VMD 基准帧率 (默认 30)")
    args = ap.parse_args()

    # MMD2AE 约定: offset 默认取合成中心 (width/2, height/2, 0)。
    if args.offset is None:
        args.offset = (args.width / 2.0, args.height / 2.0, 0.0)

    vmd = parse_vmd.load_vmd(args.vmd)

    if args.json:
        print(parse_vmd.to_json(vmd))
        return

    if not vmd.camera_frames:
        print("VMD 中无相机关键帧", file=sys.stderr)
        sys.exit(1)

    last_frame = max(f.frame for f in vmd.camera_frames)
    # MMD2AE: Duration = (最后关键帧 + 1) / vmd_fps, 即把合成时长在最后一帧关键
    # 之后再多留一 VMD 帧的余量。
    duration = (last_frame + 1) / args.vmd_fps

    tracks = convert.convert_camera(
        vmd.camera_frames,
        args.scale,
        args.offset,
        args.height,
        args.fps,
        args.vmd_fps,
    )
    jsx = render_jsx.render_jsx(tracks, args.width, args.height, args.fps, duration)

    if args.out and args.out != "-":
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(jsx)
        print(f"written: {args.out}  (frames={len(vmd.camera_frames)}, duration={duration:.4f}s)")
    else:
        print(jsx)


if __name__ == "__main__":
    main()