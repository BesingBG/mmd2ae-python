"""
VMD 相机帧 -> AE 几何/属性转换层。

输入: VMD 相机帧 (distance, location/注视点, rotation/欧拉角, fov)
输出: 一组 AE 三层空对象控制属性的时序列表:
  - layNully.position       注视点 (Y 轴翻转)
  - layNully.yRotation      偏航 (取反)
  - layNullx.anchorPoint.z  相机到注视点距离 (取反)
  - layNullx.xRotation      俯仰
  - layNullx.zRotation      横滚
  - layCam.zoom             焦距 (由 fov 和合成高度换算)
  - frame -> 时间 = frame / fps

转换约定与 MMD2AE 输出一致:
  AE 的 y 轴向下, 因此 position 的 y 分量取反, 旋转的 y 分量取反。
  distance 在 VMD 中记为负值, AE anchorPoint.z = -distance 转回正值。
  缩放 scale 把 MMD 单位映射到 AE 像素 (MMD2AE 默认约 20), offset 把
  坐标平移到合成中央。
"""

import math
from dataclasses import dataclass, field

from parse_vmd import CameraFrame

DEG = 180.0 / math.pi


@dataclass
class AeKey:
    time: float
    value: object


@dataclass
class AeSample:
    """某条控制属性在单个时间点上的值。"""
    time: float
    value: object


@dataclass
class AeTracks:
    """三 null + camera 全部需要的属性轨道。"""
    pos: list = field(default_factory=list)        # layNully.position
    yrot: list = field(default_factory=list)       # layNully.yRotation
    anchorz: list = field(default_factory=list)    # layNullx.anchorPoint.z
    xrot: list = field(default_factory=list)       # layNullx.xRotation
    zrot: list = field(default_factory=list)       # layNullx.zRotation
    zoom: list = field(default_factory=list)       # layCam.zoom


def zoom_for(fov_deg: float, height: float) -> float:
    """AE 无视野(fov)字段, zoom 是相机镜头到传感器的像素距离。"""
    return height / (2.0 * math.tan(math.radians(fov_deg) / 2.0))


def bake_zoom(
    frames: list,
    height: float,
    comp_fps: float,
    vmd_fps: float = 30.0,
    forced_times: list = None,
):
    """
    逐帧烘焙 zoom: 按 MMD2AE 的方式, 用 fov 关键帧线性插值出每一 VMD 采样帧
    的 fov, 再折成 zoom, 以合成帧率 comp_fps 逐帧输出。

    时间 t(秒) 对应 VMD 帧 = t * vmd_fps。
    frames 需按 frame 升序, 且已含全部 fov 关键帧。

    forced_times: 额外的强制时间点(秒)。MMD2AE 在每个 position 关键帧时刻也会
    写一个 zoom 关键帧, 即使该时刻处于 fov 不变的区间(值恒定)。传入这些时间点
    即可补上 flat 区间内部的零星关键帧, 使采样点分布与 MMD2AE 完全一致。
    """
    fov_kfs = [(f.frame, f.fov) for f in frames]
    if not fov_kfs:
        return []

    last_frame = max(f.frame for f in frames)

    def fov_at(vmd_frame: float) -> float:
        before = after = None
        for fr, fv in fov_kfs:
            if fr <= vmd_frame:
                before = (fr, fv)
            else:
                after = (fr, fv)
                break
        if before is None:
            return after[1]
        if after is None or before[0] == after[0]:
            return before[1]
        t = (vmd_frame - before[0]) / (after[0] - before[0])
        return before[1] + (after[1] - before[1]) * t

    # 第一遍: 在 fov 变化的相邻关键帧区间内逐帧烘焙; flat 区间只保留段首一点。
    n = int(round(last_frame / vmd_fps * comp_fps)) + 1
    out = []
    prev_fov = None
    for i in range(n):
        t = i / comp_fps
        fov = fov_at(t * vmd_fps)
        if prev_fov is not None and abs(fov - prev_fov) < 1e-6:
            continue
        out.append(AeSample(t, zoom_for(fov, height)))
        prev_fov = fov

    # 第二遍: 补上 forced_times 中尚未输出的时刻(flat 区间内的 position 关键帧时刻)。
    already = {round(s.time, 6) for s in out}
    for t in forced_times or []:
        # 若该时刻恰好是某烘焙采样点(round 到 6 位), 说明已输出, 跳过。
        if round(t, 6) in already:
            continue
        fov = fov_at(t * vmd_fps)
        out.append(AeSample(t, zoom_for(fov, height)))

    out.sort(key=lambda s: s.time)
    return out


def convert_camera(
    frames: list,
    scale: float,
    offset,
    height: float,
    fps: float,
    vmd_fps: float = 30.0,
) -> AeTracks:
    """
    将 VMD 相机帧转换为 AE 属性轨道。

    position/rotation/anchorPoint 只在 VMD 关键帧时刻写入 (时间 = frame / vmd_fps);
    zoom 按 MMD2AE 行为, 用 fov 关键帧插值后以合成帧率 fps 逐帧烘焙。

    scale  : MMD 单位 -> AE 像素 (MMD2AE 约 20; 直译验证时传 1)
    offset : 平移到合成中央的位移, (ox, oy, oz)
    height : 合成高度(px), 影响 zoom
    fps    : 合成帧率, zoom 的烘焙频率
    vmd_fps: VMD 采样基准帧率 (VMD 标准为 30)
    """
    ox, oy, oz = offset
    tracks = AeTracks()
    for f in frames:
        t = f.frame / vmd_fps
        tx, ty, tz = f.location
        tracks.pos.append(
            AeSample(t, [tx * scale + ox, -ty * scale + oy, tz * scale + oz])
        )
        rx, ry, rz = f.rotation
        tracks.yrot.append(AeSample(t, -ry * DEG))
        tracks.xrot.append(AeSample(t, rx * DEG))
        tracks.zrot.append(AeSample(t, rz * DEG))
        tracks.anchorz.append(AeSample(t, -f.distance * scale))
    pos_times = [s.time for s in tracks.pos]
    tracks.zoom = bake_zoom(frames, height, fps, vmd_fps, forced_times=pos_times)
    return tracks