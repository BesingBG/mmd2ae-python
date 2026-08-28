"""对比 mmd2ae-python 与 MMD2AE 导出的 jsx 关键帧。

用法:
  python3 compare_jsx.py <ref_MMD2AE.jsx> <mine.jsx>

对比 position / anchorPoint / rotation(x,y,z) / zoom 的关键帧数量、
时间点是否一一对应, 以及共同时间点上的最大数值误差。
"""
import re
import sys

if len(sys.argv) < 3:
    sys.exit(__doc__)

MMD = sys.argv[1]
MINE = sys.argv[2]

ZP = r'layCam\.property\(\s*"zoom"\s*\)\.setValueAtTime\(\s*([0-9.-]+),\s*([0-9.-]+)'
PP = r'layNully\.position\.setValueAtTime\(\s*([0-9.-]+),\s*\[\s*([^]]+)\]'
AN = r'layNullx\.anchorPoint\.setValueAtTime\(\s*([0-9.-]+),\s*\[\s*([^]]+)\]'
# 三条旋转都是标量关键帧, 按属性分组
ROT = r'(layNully\.yRotation|layNullx\.xRotation|layNullx\.zRotation)\.setValueAtTime\(\s*([0-9.-]+),\s*([0-9.-]+)'


def _vec(s):
    return [float(x) for x in re.findall(r"-?[0-9.]+", s)]


def parse(fn):
    txt = open(fn, encoding="utf-8", errors="ignore").read()
    zoom = [(float(a), float(b)) for a, b in re.findall(ZP, txt)]
    pos = [(float(a), _vec(b)) for a, b in re.findall(PP, txt)]
    anchor = [(float(a), _vec(b)) for a, b in re.findall(AN, txt)]
    rot = {}
    for prop, a, b in re.findall(ROT, txt):
        rot.setdefault(prop, []).append((float(a), float(b)))
    return zoom, pos, anchor, rot


def _val_max_diff_atom(a, b):
    """a/b 可为标量或列表, 返回逐分量的最大绝对差。"""
    if isinstance(a, (list, tuple)):
        return max(abs(float(a[i]) - float(b[i])) for i in range(min(len(a), len(b))))
    return abs(float(a) - float(b))


def report(name, ref, mine, scale=1.0):
    mm = {round(t, 3): v for t, v in ref}
    xm = {round(t, 3): v for t, v in mine}
    onlym = [t for t in sorted(mm) if t not in xm]
    onlyx = [t for t in sorted(xm) if t not in mm]
    common = [t for t in mm if t in xm]
    md = max((_val_max_diff_atom(mm[t], xm[t]) for t in common), default=0.0)
    extra = ""
    if onlym or onlyx:
        extra = "  <-- 有额外关键帧!" + (
            f" (MMD2AE多{len(onlym)}:{onlym[:8]})" if onlym else ""
        ) + (f" (mine多{len(onlyx)}:{onlyx[:8]})" if onlyx else "")
    print(f"{name:9s} kf %d=%-3d maxdiff=%.4f%s"
          % (len(ref), len(mine), md / scale, extra))


mz, mp, ma, mrot = parse(MMD)
xz, xp, xa, xrot = parse(MINE)

report("zoom", mz, xz)
report("position", mp, xp)
report("anchor", ma, xa)
rotnames = ["layNully.yRotation", "layNullx.xRotation", "layNullx.zRotation"]
for rn in rotnames:
    report(rn, mrot.get(rn, []), xrot.get(rn, []))

# zoom 的时间点是否一一对应
tm = {round(t, 6): v for t, v in xz}
mm = {round(t, 6): v for t, v in mz}
onlym = [t for t in sorted(mm) if t not in tm]
onlyx = [t for t in sorted(tm) if t not in mm]
print("zoom time: MMD2AE多%d mine多%d -> %s"
      % (len(onlym), len(onlyx), "时间点一致" if not onlym and not onlyx else "不一致!"))