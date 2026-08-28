"""
VMD (Vocaloid Motion Data) 相机帧二进制解析器。

只解析 VMD v2.0/v2.1 相机关键帧，做 VMD→AE 转换的最小入口，遵循 MMD VMD 格式规范。

VMD v2 文件布局（小端）:
  0x00   header: "Vocaloid Motion Data 0002" 30 字节
  0x1E   模型名 (20字节 Shift-JIS, 以 \\x00 截断)
  之后依次是三个关键帧计数 (int32):
    bone keyframe 计数 (offset 0x32 = 50)
    morph keyframe 计数  (54)
    camera keyframe 计数 (58)
  （光源计数可能紧随其后，本解析器不读取，因为相机数据紧跟计数区。
    实际以该文件实测为准：相机数据从 62 开始。）

  相机关键帧一条 61 字节:
    frame      : int32
    distance   : float32      (相机到注视点距离)
    location   : float32 x3   (注视点 x,y,z)
    rotation   : float32 x3   (相机欧拉角, 弧度)
    interpolation: 24 字节
    fov        : int32        (视场角, 度)

本解析器读取计数后, 跳过骨格/表情数据, 只保留相机段数据。
"""

import argparse
import io
import json
import struct
from dataclasses import dataclass, field


CAMERA_FRAME_SIZE = 61
BONE_FRAME_SIZE = 111
MORPH_FRAME_SIZE = 23
LIGHT_FRAME_SIZE = 28


@dataclass
class CameraFrame:
    frame: int
    distance: float
    location: tuple  # (x, y, z)
    rotation: tuple  # (x, y, z) 弧度
    interpolation: bytes
    fov: int


@dataclass
class VmdData:
    model_name: str = ""
    camera_frames: list = field(default_factory=list)
    raw_size: int = 0


def _decode_seg_name(raw: bytes) -> str:
    if b"\x00" in raw:
        raw = raw.split(b"\x00")[0]
    for enc in ("shift-jis", "utf-8", "latin1"):
        try:
            return raw.decode(enc).strip()
        except Exception:
            continue
    return ""


def load_vmd(path: str) -> VmdData:
    """读取 VMD, 返回相机帧数据。"""
    with open(path, "rb") as f:
        data = f.read()

    if not data.startswith(b"Vocaloid Motion Data"):
        raise ValueError(f"不是 VMD 文件: header={data[:40]!r}")

    model_name = _decode_seg_name(data[30:50])
    bone_count = struct.unpack_from("<i", data, 50)[0]
    morph_count = struct.unpack_from("<i", data, 54)[0]
    camera_count = struct.unpack_from("<i", data, 58)[0]

    # 相机数据起点: header(30) + 模型名(20) + 3 个计数(12)，
    # 之后是 bone/morph 数据区占用的字节。
    offset = 62 + bone_count * BONE_FRAME_SIZE + morph_count * MORPH_FRAME_SIZE

    camera_frames = parse_camera_data(data, offset, camera_count)

    return VmdData(
        model_name=model_name,
        camera_frames=camera_frames,
        raw_size=len(data),
    )


def parse_camera_data(data: bytes, offset: int, count: int) -> list:
    frames = []
    for i in range(count):
        start = offset + i * CAMERA_FRAME_SIZE
        raw = data[start : start + CAMERA_FRAME_SIZE]
        if len(raw) < CAMERA_FRAME_SIZE:
            break
        frame, distance = struct.unpack_from("<if", raw, 0)
        loc = struct.unpack_from("<3f", raw, 8)
        rot = struct.unpack_from("<3f", raw, 20)
        interp = raw[32:56]
        fov = struct.unpack_from("<i", raw, 56)[0]
        frames.append(
            CameraFrame(
                frame=frame,
                distance=distance,
                location=(loc[0], loc[1], loc[2]),
                rotation=(rot[0], rot[1], rot[2]),
                interpolation=interp,
                fov=fov,
            )
        )
    return frames


def to_json(vmd: VmdData, indent=2) -> str:
    def _f(f: CameraFrame):
        return {
            "frame": f.frame,
            "distance": f.distance,
            "location": list(f.location),
            "rotation": list(f.rotation),
            "fov_deg": f.fov,
        }

    return json.dumps(
        {
            "model_name": vmd.model_name,
            "camera_frames": [_f(f) for f in vmd.camera_frames],
        },
        ensure_ascii=False,
        indent=indent,
    )


def main():
    ap = argparse.ArgumentParser(description="解析 VMD 相机帧")
    ap.add_argument("vmd", help="VMD 文件路径")
    ap.add_argument("--json", action="store_true", help="输出完整 JSON")
    args = ap.parse_args()

    vmd = load_vmd(args.vmd)
    print(f"model_name={vmd.model_name!r}  cam_frames={len(vmd.camera_frames)}  size={vmd.raw_size}")
    for f in vmd.camera_frames[:5]:
        print(
            f"  {f.frame:5d}  dist={f.distance: .5f}  "
            f"loc=({f.location[0]:.5f},{f.location[1]:.5f},{f.location[2]:.5f})  "
            f"rot=({f.rotation[0]:.5f},{f.rotation[1]:.5f},{f.rotation[2]:.5f})  fov={f.fov}"
        )
    if len(vmd.camera_frames) > 5:
        last = vmd.camera_frames[-1]
        print(f"  ... last frame={last.frame} dist={last.distance:.5f}")


if __name__ == "__main__":
    main()