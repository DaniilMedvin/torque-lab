# Шасси, детали колеса и кузов: blender --background --python tools/car.py -- public/car.glb
import math
import sys
import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.interpolate import poly_3d_calc

AXLE, TRACK, HUB_Z = 1.3, 0.78, 0.33
COLORS = {"steel": (0.62, 0.64, 0.66), "dark": (0.03, 0.032, 0.035), "alu": (0.8, 0.81, 0.83), "rubber": (0.018, 0.018, 0.02),
          "accent": (1.0, 0.1, 0.01), "paint": (0.3, 0.32, 0.34), "glass": (0.01, 0.012, 0.015), "lamp": (1, 0.9, 0.8), "tail": (1, 0.03, 0.01),
          "gloss": (0.012, 0.013, 0.015), "ruby": (0.13, 0.004, 0.004), "lens": (0.5, 0.55, 0.6), "seat": (0.09, 0.092, 0.098),
          "frame": (0.2, 0.21, 0.228), "cast": (0.42, 0.43, 0.44)}
ALPHA = {"glass": 0.66, "lens": 0.13}
ROUGH = {"steel": 0.32, "alu": 0.2, "dark": 0.5, "rubber": 0.8, "accent": 0.35, "paint": 0.25, "glass": 0.05, "lamp": 0.3, "tail": 0.3, "gloss": 0.18, "ruby": 0.08, "lens": 0.03, "seat": 0.6, "frame": 0.33, "cast": 0.5}
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
mats = {}
for name, color in COLORS.items():
    m = mats[name] = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = ROUGH[name]
    b.inputs["Alpha"].default_value = ALPHA.get(name, 1)
    b.inputs["Metallic"].default_value = {"steel": 1, "alu": 1, "cast": 1, "paint": 0.6, "frame": 0.85}.get(name, 0)


def obj(verts, faces, mat, bevel=0.0):
    me = bpy.data.meshes.new("m")
    me.from_pydata([tuple(map(float, v)) for v in verts], [], faces)
    me.materials.append(mats[mat])
    o = bpy.data.objects.new("m", me)
    bpy.context.collection.objects.link(o)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    if bevel:
        mod = o.modifiers.new("b", "BEVEL")
        mod.width, mod.segments, mod.limit_method = bevel, 2, "ANGLE"
    return o


def lathe(profile, mat, segs=72, at=(0, 0, 0), axis="y", mod=None):
    """Тело вращения: профиль [(вдоль оси, радиус)], замыкается сам на себя"""
    n, v = len(profile), []
    for i in range(segs):
        a = 2 * math.pi * i / segs
        for j, (h, r) in enumerate(profile):
            r = r + (mod(i, j, h) if mod else 0)
            c, s = r * math.cos(a), r * math.sin(a)
            p = {"y": (c, h, s), "x": (h, c, s), "z": (c, s, h)}[axis]
            v.append([p[k] + at[k] for k in range(3)])
    f = [(i * n + j, i * n + (j + 1) % n, ((i + 1) % segs) * n + (j + 1) % n, ((i + 1) % segs) * n + j) for i in range(segs) for j in range(n)]
    return obj(v, f, mat)


def cyl(h0, h1, r, mat, at=(0, 0, 0), axis="y", segs=32, c=0.004):
    return lathe([(h0, 0.0001), (h0, r - c), (h0 + c, r), (h1 - c, r), (h1, r - c), (h1, 0.0001)], mat, segs, at, axis)


def tube(points, r, mat, segs=14, caps=True):
    pts = [Vector(p) for p in points]
    v, side = [], None
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        side = (side - d * side.dot(d)).normalized() if side else d.orthogonal().normalized()
        up = d.cross(side)
        v += [p + (side * math.cos(a) + up * math.sin(a)) * r for a in (2 * math.pi * k / segs for k in range(segs))]
    f = [(i * segs + k, i * segs + (k + 1) % segs, (i + 1) * segs + (k + 1) % segs, (i + 1) * segs + k) for i in range(len(pts) - 1) for k in range(segs)]
    return obj(v, f + ([tuple(range(segs)), tuple(range(len(v) - segs, len(v)))] if caps else []), mat)


def curve(points, n=28):
    """Плавная линия через точки (Катмулл — Ром)"""
    p = [np.array(points[0], float)] + [np.array(q, float) for q in points] + [np.array(points[-1], float)]
    out = []
    for i in range(1, len(p) - 2):
        for t in np.linspace(0, 1, n // (len(points) - 1) + 2)[: None if i == len(p) - 3 else -1]:
            out.append(0.5 * (2 * p[i] + (p[i + 1] - p[i - 1]) * t + (2 * p[i - 1] - 5 * p[i] + 4 * p[i + 1] - p[i + 2]) * t**2 + (3 * p[i] - p[i - 1] - 3 * p[i + 1] + p[i + 2]) * t**3))
    return out


def box(c, s, mat, bevel=0.008):
    v = [(c[0] + x * s[0] / 2, c[1] + y * s[1] / 2, c[2] + z * s[2] / 2) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    return obj(v, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], mat, bevel)


def beam(points, w, h, mat, bevel=0.008):
    v = []
    for p in points:
        v += [(p[0], p[1] - w / 2, p[2] - h / 2), (p[0], p[1] + w / 2, p[2] - h / 2), (p[0], p[1] + w / 2, p[2] + h / 2), (p[0], p[1] - w / 2, p[2] + h / 2)]
    f = [(i * 4 + k, i * 4 + (k + 1) % 4, i * 4 + 4 + (k + 1) % 4, i * 4 + 4 + k) for i in range(len(points) - 1) for k in range(4)]
    return obj(v, f + [(0, 1, 2, 3), tuple(len(v) - 4 + k for k in range(4))], mat, bevel)


def boolean(o, cutter):
    """Вырез. Решатель иногда теряет всё тело, тогда берём другой и чуть сдвигаем резак"""
    bpy.context.view_layer.objects.active = o
    size = lambda me: sum(q.area for q in me.polygons)
    before, whole = o.data.copy(), size(o.data)
    for solver, shift in (("MANIFOLD", 0), ("EXACT", 0), ("MANIFOLD", 4e-4), ("EXACT", 4e-4), ("EXACT", -7e-4)):
        cutter.location = (shift, shift, shift)
        mod = o.modifiers.new("cut", "BOOLEAN")
        mod.operation, mod.object, mod.solver = "DIFFERENCE", cutter, solver
        bpy.ops.object.modifier_apply(modifier="cut")
        if 0.8 * whole < size(o.data) < 2.2 * whole and abs(size(o.data) - whole) > 1e-7:
            break
        o.data = before.copy()
    else:
        raise RuntimeError("вырез не удался")
    bpy.data.objects.remove(cutter)


def join(name, parts, angle=35):
    bpy.ops.object.select_all(action="DESELECT")
    for o in parts:
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        for m in list(o.modifiers):
            bpy.ops.object.modifier_apply(modifier=m.name)
        o.select_set(False)
    for o in parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = o.data.name = name
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(angle))
    return o


sp = lambda v: math.copysign(abs(v) ** 0.7, v)
ring = lambda n, r, off=0.0: [(r * math.cos(2 * math.pi * i / n + off), r * math.sin(2 * math.pi * i / n + off)) for i in range(n)]



def arc_text(text, r, mid, y, size, mat, depth=0.0012):
    """Выпуклая надпись по окружности, читается снаружи колеса"""
    glyphs, widths = [], []
    for ch_ in text:
        c = bpy.data.curves.new("t", "FONT")
        c.body, c.size, c.extrude, c.resolution_u, c.offset = ch_, size, depth, 3, size * 0.012
        o = bpy.data.objects.new("t", c)
        me = bpy.data.meshes.new_from_object(o)
        glyphs.append(([tuple(v.co) for v in me.vertices], [tuple(q.vertices) for q in me.polygons]))
        widths.append((max(v[0] for v in glyphs[-1][0]) if ch_ != " " else size * 0.3) + size * 0.14)
        bpy.data.objects.remove(o)
    at, out = -sum(widths) / 2, []
    for (v, f), w in zip(glyphs, widths):
        if f:
            pts = []
            for x_, up_, d_ in v:
                a_ = mid + (at + x_) / r
                pts.append(((r + up_) * math.cos(a_), y + d_, (r + up_) * math.sin(a_)))
            out.append(obj(pts, f, mat))
        at += w
    return out


# --- Детали одного колеса: ось вдоль Y, наружу +Y, центр в нуле ---
tread = [(-0.115, 0.316), (-0.1, 0.328), (-0.072, 0.331), (-0.068, 0.322), (-0.058, 0.322), (-0.054, 0.332), (-0.02, 0.333), (-0.016, 0.323), (-0.006, 0.323), (-0.002, 0.333),
         (0.034, 0.333), (0.038, 0.323), (0.048, 0.323), (0.052, 0.332), (0.072, 0.331), (0.1, 0.328), (0.115, 0.316)]
wall = [(0.124, 0.295), (0.125, 0.272), (0.118, 0.252), (0.104, 0.24), (0.096, 0.238)]
tire_profile = tread + wall + [(-h, r) for h, r in reversed(wall)]
tire = join("tire", [lathe(tire_profile, "rubber", 256, mod=lambda i, j, h: -0.007 if j < len(tread) and (i + (2 if h > 0 else 0)) % 5 == 0 and abs(h) > 0.03 else 0),
                     *[lathe([(s * 0.1235, 0.262), (s * 0.127, 0.264), (s * 0.1235, 0.266)], "rubber", 128) for s in (-1, 1)],
                     *[lathe([(0.1215, q), (0.1262, q + 0.0012), (0.1262, q + 0.0024), (0.1215, q + 0.0036)], "rubber", 160) for q in (0.2535, 0.2885)],
                     *[g for mid in (math.pi / 2, -math.pi / 2) for g in arc_text("TORQUE LAB", 0.2685, mid, 0.125, 0.0195, "rubber", 0.0016)],
                     *[g for mid in (0, math.pi) for g in arc_text("245/45 R18 100Y", 0.2705, mid, 0.125, 0.0125, "rubber", 0.0014)]], 30)

rim = [lathe([(0.112, 0.243), (0.118, 0.24), (0.118, 0.232), (0.104, 0.226), (0.07, 0.214), (-0.02, 0.206), (-0.09, 0.214), (-0.112, 0.236), (-0.112, 0.243), (-0.1, 0.24), (-0.07, 0.218), (0.0, 0.212), (0.07, 0.22), (0.1, 0.24)], "alu", 144),
       lathe([(0.045, 0.0001), (0.045, 0.07), (0.07, 0.066), (0.078, 0.05), (0.08, 0.032), (0.074, 0.03), (0.074, 0.0001)], "alu", 72), cyl(0.07, 0.082, 0.028, "dark")]
for i in range(10):
    a = 2 * math.pi * (i // 2) / 5 + (0.17 if i % 2 else -0.17) + math.pi / 2
    v = []
    for t in np.linspace(0, 1, 9):
        rad, w = 0.05 + t * 0.172, 0.017 - 0.004 * math.sin(math.pi * t)
        front, thick = 0.074 - 0.022 * math.sin(math.pi * t * 0.8) + 0.03 * t**3, 0.034 - 0.012 * t
        ang = a + (0.09 if i % 2 else -0.09) * (t - 0.4)
        c, s = math.cos(ang), math.sin(ang)
        for du, h in ((-w, front - thick), (w, front - thick), (w * 0.8, front), (-w * 0.8, front)):
            v.append((c * rad - s * du, h, s * rad + c * du))
    rim.append(obj(v, [(k * 4 + j, k * 4 + (j + 1) % 4, k * 4 + 4 + (j + 1) % 4, k * 4 + 4 + j) for k in range(8) for j in range(4)] + [(0, 1, 2, 3), (32, 33, 34, 35)], "alu", 0.0035))
rim += [cyl(0.062, 0.08, 0.0085, "steel", (cx, 0, cz), segs=6, c=0.002) for cx, cz in ring(5, 0.05, math.pi / 2 + math.pi / 5)]
rim = join("rim", rim, 32)

disc = [lathe([(y, 0.085), (y, 0.178), (y + 0.002, 0.18), (y + 0.007, 0.18), (y + 0.009, 0.178), (y + 0.009, 0.085)], "steel", 144) for y in (-0.012, 0.009)]
holes = [cyl(-0.05, 0.05, 0.0048, "dark", (cx, 0, cz), segs=12, c=0.0005) for k in range(12) for cx, cz in [(rr * math.cos(2 * math.pi * k / 12 + q * 0.17), rr * math.sin(2 * math.pi * k / 12 + q * 0.17)) for q, rr in enumerate((0.108, 0.132, 0.157))]]
cutter = join("holes", holes)
for d in disc:
    boolean(d, cutter.copy() if False else (lambda c: (bpy.context.collection.objects.link(c), c)[1])(cutter.copy()))
bpy.data.objects.remove(cutter)
for i in range(36):
    a = 2 * math.pi * i / 36
    c, s = math.cos(a), math.sin(a)
    disc.append(obj([(c * r_ - s * d_, y, s * r_ + c * d_) for r_, d_ in ((0.092, -0.0025), (0.092, 0.0025), (0.174, 0.0025), (0.174, -0.0025)) for y in (-0.004, 0.01)], [(0, 2, 3, 1), (2, 4, 5, 3), (4, 6, 7, 5), (6, 0, 1, 7)], "steel"))
disc.append(lathe([(0.009, 0.098), (0.018, 0.094), (0.03, 0.078), (0.045, 0.074), (0.045, 0.03), (0.038, 0.03), (0.038, 0.07), (0.018, 0.074), (0.009, 0.082)], "dark", 96))
disc += [cyl(0.03, 0.0458, 0.0075, "alu", (cx, 0, cz), segs=24, c=0.001) for cx, cz in ring(5, 0.053, math.pi / 2 + math.pi / 5)]
disc = join("disc", disc, 30)


def arc_block(a0, a1, r0, r1, y0, y1, mat, n=14, bevel=0.006):
    v = [(r_ * math.cos(a), y, r_ * math.sin(a)) for a in np.linspace(a0, a1, n) for r_, y in ((r0, y0), (r1, y0), (r1, y1), (r0, y1))]
    return obj(v, [(k * 4 + j, k * 4 + (j + 1) % 4, k * 4 + 4 + (j + 1) % 4, k * 4 + 4 + j) for k in range(n - 1) for j in range(4)] + [(0, 1, 2, 3), tuple(len(v) - 4 + j for j in range(4))], mat, bevel)


A = 0.62  # суппорт спереди-сверху, виден между спицами
block = lambda a0, a1, r0, r1, y0, y1, mat, bevel=0.006: arc_block(A + a0, A + a1, r0, r1, y0, y1, mat, 26, bevel)
cal = [block(-0.4, 0.4, 0.116, 0.196, 0.027, 0.046, "accent", 0.009), block(-0.4, 0.4, 0.116, 0.196, -0.062, -0.021, "accent", 0.009)]
cal += [block(a0, a1, 0.184, 0.203, -0.058, 0.044, "accent", 0.005) for a0, a1 in ((-0.4, -0.25), (-0.045, 0.045), (0.25, 0.4))]
cal += [block(-0.33, 0.33, 0.12, 0.186, 0.0185, 0.024, "dark", 0.0015), block(-0.33, 0.33, 0.12, 0.186, -0.018, -0.0125, "dark", 0.0015)]
cal += [block(-0.33, 0.33, 0.12, 0.188, 0.024, 0.0275, "steel", 0.001), block(-0.33, 0.33, 0.12, 0.188, -0.0215, -0.018, "steel", 0.001)]
for d in (-0.25, 0, 0.25):  # поршневые колодцы снаружи и внутри
    c_ = (0.147 * math.cos(A + d), 0, 0.147 * math.sin(A + d))
    cal += [cyl(0.03, 0.0482, 0.0185, "accent", c_, segs=48, c=0.0022), cyl(-0.068, -0.05, 0.02, "accent", c_, segs=48, c=0.003), cyl(-0.0705, -0.06, 0.0085, "steel", c_, segs=6, c=0.001)]
for d in (-0.352, 0.352):  # стяжные болты
    c_ = (0.183 * math.cos(A + d), 0, 0.183 * math.sin(A + d))
    cal += [cyl(0.03, 0.0525, 0.0075, "steel", c_, segs=32, c=0.0012), cyl(0.05, 0.0532, 0.0042, "dark", c_, segs=6, c=0.0005)]
cal += [tube([(q * math.cos(A + d), y_, q * math.sin(A + d)) for d in np.linspace(-0.3, 0.3, 16)], 0.0022, "steel", 10) for q, y_ in ((0.2, 0.0),)]
cal += [tube([(q * math.cos(A + 0.36), -0.045, q * math.sin(A + 0.36)) for q in (0.196, 0.213)], 0.0035, "steel", 12), tube([(q * math.cos(A + 0.36), -0.045, q * math.sin(A + 0.36)) for q in (0.211, 0.219)], 0.0052, "rubber", 14)]
cal += arc_text("TORQUE LAB", 0.1735, A, 0.0462, 0.0122, "alu", 0.0008)
caliper = join("caliper", cal, 35)

hub = [lathe([(-0.05, 0.022), (-0.05, 0.04), (0.02, 0.04), (0.026, 0.068), (0.037, 0.068), (0.038, 0.034), (0.062, 0.03), (0.062, 0.022)], "steel", 72),
       lathe([(-0.052, 0.058), (-0.052, 0.068), (-0.006, 0.068), (-0.006, 0.058)], "alu", 72)]
hub += [cyl(0.03, 0.075, 0.006, "alu", (cx, 0, cz), segs=16, c=0.001) for cx, cz in ring(5, 0.05, math.pi / 2 + math.pi / 5)]
hub += [tube([(cx + 0.0058 * math.cos(t), 0.046 + 0.0017 * t / 6.2832, cz + 0.0058 * math.sin(t)) for t in np.linspace(0, 6.2832 * 15, 15 * 14)], 0.0007, "alu", 5) for cx, cz in ring(5, 0.05, math.pi / 2 + math.pi / 5)]
for cx, cz in ring(14, 0.049):
    hub.append(lathe([(-0.044 + 0.0085 - 0.0085 * math.cos(t), max(0.0001, 0.0085 * math.sin(t))) for t in np.linspace(0, math.pi, 9)], "alu", 14, (cx, 0, cz)))
hub = join("hub", hub, 35)

top, low = Vector((0, -0.3, 0.44)), Vector((0, -0.2, -0.1))
helix = [low.lerp(top, 0.42 + 0.5 * t) + Vector((0.058 * math.cos(t * 2 * math.pi * 6.5), 0.058 * math.sin(t * 2 * math.pi * 6.5) * 0.98, 0)) for t in np.linspace(0, 1, 170)]
susp = [tube(helix, 0.0075, "accent", 10), tube([low, low.lerp(top, 0.45)], 0.028, "dark", 24), tube([low.lerp(top, 0.4), top], 0.013, "alu", 20),
        tube([low.lerp(top, 0.39), low.lerp(top, 0.41)], 0.07, "steel", 32), tube([low.lerp(top, 0.93), low.lerp(top, 0.97)], 0.07, "steel", 32),
        *[tube(curve([(0, -0.1, -0.115), (s * 0.06, -0.24, -0.125), (s * 0.2, -0.4, -0.09)]), 0.017, "steel") for s in (-1, 1)], tube([(-0.09, -0.27, -0.118), (0.09, -0.27, -0.118)], 0.014, "steel"),
        *[tube(curve([(0, -0.1, 0.13), (s * 0.05, -0.2, 0.15), (s * 0.15, -0.34, 0.14)]), 0.013, "steel") for s in (-1, 1)],
        *[tube([(s * 0.2 - 0.03, -0.4, -0.09), (s * 0.2 + 0.03, -0.4, -0.09)], 0.03, "dark", 20) for s in (-1, 1)],
        tube(curve([(0, -0.1, -0.12), (0, -0.075, -0.05), (0, -0.075, 0.06), (0, -0.1, 0.135)]), 0.024, "steel"), lathe([(-0.1, 0.045), (-0.1, 0.066), (-0.054, 0.072), (-0.054, 0.045)], "steel", 48),
        tube([(-0.02, -0.09, 0.02), (-0.14, -0.2, 0.0), (-0.16, -0.42, 0.0)], 0.01, "alu")]
suspension = join("suspension", susp, 40)

# --- Скелет: рама, двигатель, трансмиссия, валы ---
ch = []
for s in (-1, 1):
    y = s * 0.36
    ch.append(beam([(2.0, y, 0.42), (1.75, y, 0.42), (1.45, y, 0.46), (1.05, y, 0.44), (0.8, s * 0.42, 0.28), (-0.75, s * 0.42, 0.28), (-1.0, y, 0.44), (-1.45, y, 0.48), (-2.0, y, 0.44)], 0.07, 0.11, "frame", 0.009))
    ch += [beam([(0.72, s * 0.78, 0.25), (-0.72, s * 0.78, 0.25)], 0.09, 0.09, "frame", 0.009)]
    ch += [tube([(x_, s * 0.42, 0.27), (x_, s * 0.75, 0.25)], 0.028, "frame", 24) for x_ in (0.6, 0.0, -0.6)]
    ch += [tube([(x_, s * 0.05, HUB_Z), (x_, s * 0.7, HUB_Z)], 0.018, "alu", 20) for x_ in (AXLE, -AXLE)]
    for x_ in (AXLE, -AXLE):  # гофрированные пыльники полуосей
        ch += [lathe([(s * (y0 + k * 0.012), 0.045 - 0.0035 * k + (0.008 if k % 2 else 0)) for k in range(8)] + [(s * (y0 + 0.084), 0.015), (s * y0, 0.015)], "rubber", 40, (x_, 0, HUB_Z)) for y0 in (0.15,)]
        ch.append(tube([(x_, y, 0.47), (x_, s * 0.45, 0.74)], 0.03, "frame", 24))
        ch.append(cyl(0.765, 0.79, 0.085, "steel", (x_, s * 0.48, 0), "z"))
for x_, w in ((2.0, 1.1), (1.0, 0.72), (0.35, 0.84), (-0.5, 0.84), (-1.65, 0.72), (-2.0, 1.1)):
    z_ = 0.42 if abs(x_) > 0.9 else 0.28
    ch.append(tube([(x_, -w / 2, z_), (x_, w / 2, z_)], 0.034, "frame", 24))
ch += [tube([(x_, -0.46, 0.75), (x_, 0.46, 0.75)], 0.022, "accent", 20) for x_ in (AXLE,)]
ch += [box((1.42, 0, 0.5), (0.62, 0.36, 0.26), "cast", 0.02), box((1.42, 0, 0.67), (0.6, 0.2, 0.09), "dark", 0.02), box((1.42, 0, 0.36), (0.56, 0.3, 0.08), "dark", 0.02)]
for s in (-1, 1):
    ch.append(box((1.42, s * 0.16, 0.65), (0.56, 0.11, 0.1), "accent" if s > 0 else "accent", 0.02))
    ch += [tube(curve([(1.2 + k * 0.14, s * 0.18, 0.55), (1.18 + k * 0.13, s * 0.27, 0.5), (1.1 + k * 0.05, s * 0.28, 0.35), (0.9, s * 0.2, 0.24)]), 0.019, "alu") for k in range(4)]
    ch.append(tube(curve([(0.9, s * 0.2, 0.24), (0.3, s * 0.2, 0.2), (-0.9, s * 0.2, 0.2), (-1.3, s * 0.27, 0.23), (-1.75, s * 0.3, 0.27), (-2.12, s * 0.3, 0.3)], 40), 0.03, "alu", 20))
    ch.append(cyl(-1.95, -1.6, 0.075, "alu", (0, s * 0.3, 0.28), "x", 40, 0.02))
ch += [cyl(1.735, 1.77, r_, "steel", (0, cy, cz), "x", 40) for r_, cy, cz in ((0.085, 0, 0.42), (0.055, 0.12, 0.57), (0.05, -0.12, 0.55))]
ch += [lathe([(1.12, 0.0001), (1.12, 0.17), (1.0, 0.15), (0.85, 0.1), (0.5, 0.075), (0.45, 0.05), (0.45, 0.0001)], "cast", 40, (0, 0, 0.42), "x"),
       tube([(0.48, 0, 0.42), (-0.15, 0, 0.38), (-1.12, 0, 0.35)], 0.034, "alu", 28), cyl(-0.19, -0.11, 0.055, "steel", (0, 0, 0.38), "x"),
       lathe([(-0.15, 0.05), (-0.12, 0.09), (-0.05, 0.13), (0.05, 0.13), (0.12, 0.09), (0.15, 0.05)], "cast", 48, (-AXLE, 0, HUB_Z)), cyl(-1.2, -1.08, 0.055, "steel", (0, 0, 0.35), "x"),
       lathe([(-0.15, 0.05), (-0.1, 0.085), (0.1, 0.085), (0.15, 0.05)], "cast", 48, (AXLE, 0, HUB_Z)), box((-1.72, 0, 0.42), (0.36, 0.56, 0.2), "dark", 0.04),
       box((1.86, 0, 0.48), (0.05, 0.78, 0.32), "dark", 0.01), *[box((1.89, 0, 0.35 + k * 0.026), (0.012, 0.74, 0.006), "alu", 0) for k in range(11)]]
# сварные швы там, где трубы входят в лонжероны и пороги
bead = lambda x_, y, z_, r: lathe([(-0.009, r - 0.004), (-0.005, r + 0.005), (0.001, r + 0.007), (0.006, r + 0.004), (0.009, r - 0.004)], "frame", 96, (x_, y, z_), mod=lambda i, j, h: 0.0016 * math.sin(i * math.pi / 3 + h * 260))
for s in (-1, 1):
    ch += [bead(x_, s * y, z_, 0.028) for x_ in (0.6, 0.0, -0.6) for y, z_ in ((0.455, 0.268), (0.735, 0.251))]
    ch += [bead(x_, s * y, z_, 0.034) for x_, y, z_ in ((1.0, 0.325, 0.42), (0.35, 0.385, 0.28), (-0.5, 0.385, 0.28))]
chassis = join("chassis", ch, 35)
# без этого нормали расплываются через фаску и балки выглядят надутыми
chassis.modifiers.new("flat", "WEIGHTED_NORMAL").keep_sharp = True
bpy.ops.object.modifier_apply(modifier="flat")

# --- Кузов: спортивный универсал. Сечение проходит через продольные линии (порог, плечо, крыло, капот), торцы заданы отдельными поверхностями ---


def line(*pts, smooth=0.1):
    xs, ys = zip(*sorted(pts))
    g = np.linspace(-2.6, 2.6, 1041)
    k = np.exp(-(np.arange(-80, 81) * 0.005 / smooth) ** 2)
    v = np.convolve(np.pad(np.interp(g, xs, ys), 80, "edge"), k / k.sum(), "valid")
    return lambda x: float(np.interp(x, g, v))


def spline(pts, n):
    """Кривая через точки, n точек на отрезок, без последней"""
    p = [2 * pts[0] - pts[1], *pts, 2 * pts[-1] - pts[-2]]
    return [0.5 * (2 * p[i] + (p[i + 1] - p[i - 1]) * t + (2 * p[i - 1] - 5 * p[i] + 4 * p[i + 1] - p[i + 2]) * t**2 + (3 * p[i] - p[i - 1] - 3 * p[i + 1] + p[i + 2]) * t**3)
            for i in range(1, len(p) - 2) for t in np.linspace(0, 1, n, endpoint=False)]


def loft(rails, x_front, x_back, center, stations, radius, mat, n=8):
    """rails: группы линий (y(x), z(x)) снизу вверх, между группами острое ребро. Возвращает замкнутое тело"""

    def key(rail, s):
        x = -2.2 + 4.4 * s
        for _ in range(14):
            y, z = rail[0](x), rail[1](x)
            f, b_ = x_front(y, z) - radius(z), x_back(y, z) + radius(z)
            x = 0.5 * x + 0.5 * (b_ + (f - b_) * s)
        return np.array([x, y, z])

    rows = []
    for s in stations:
        half = []
        for group in rails:
            half += spline([key(r, s) for r in group], n)
        half.append(key(rails[-1][-1], s))
        rows.append(np.array(half + [q * (1, -1, 1) for q in half[-2:0:-1]]))
    mid = np.array(center)

    def cap(row, front):
        out, yz = [], row[:, 1:]
        to = mid - yz
        dist = np.linalg.norm(to, axis=1, keepdims=True)
        rad = np.array([[radius(z)] for z in yz[:, 1]])
        for a_ in np.linspace(0, math.pi / 2, 11)[1:]:
            q = yz + to / dist * rad * (1 - math.cos(a_))
            out.append((q, rad[:, 0] * (1 - math.sin(a_))))
        edge = out[-1][0]
        out += [(mid + (edge - mid) * k, rad[:, 0] * 0) for k in np.linspace(1, 0.02, 40)[1:]]
        face = x_front if front else x_back
        return [np.array([(face(y, z) - i_ * (1 if front else -1), y, z) for (y, z), i_ in zip(q, inset)]) for q, inset in out]

    rows = cap(rows[0], False)[::-1] + rows + cap(rows[-1], True)
    m = len(rows[0])
    f = [(i * m + k, i * m + (k + 1) % m, (i + 1) * m + (k + 1) % m, (i + 1) * m + k) for i in range(len(rows) - 1) for k in range(m)]
    return obj([p_ for r_ in rows for p_ in r_], f + [tuple(range(m)), tuple(range((len(rows) - 1) * m, len(rows) * m))], mat)


def tree_of(o):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    t = BVHTree.FromBMesh(bm)
    bm.free()
    return t


const = lambda v: (lambda x: v)
fender_z = line((2.2, 0.655), (1.9, 0.705), (1.6, 0.765), (1.3, 0.815), (0.8, 0.85), (0, 0.868), (-1.3, 0.9), (-2.2, 0.885))
fender_y = line((2.2, 0.72), (1.6, 0.8), (1.2, 0.815), (0.7, 0.795), (0, 0.785), (-1.3, 0.79), (-2.2, 0.7))
hood_z = line((2.2, 0.675), (1.9, 0.745), (1.5, 0.81), (1.1, 0.855), (0.8, 0.875), (0, 0.88), (-2.2, 0.9))
should_z = line((2.2, 0.6), (1.7, 0.675), (1.3, 0.715), (0.6, 0.715), (-0.6, 0.725), (-1.3, 0.76), (-2.2, 0.77))
should_y = line((2.2, 0.8), (1.75, 0.905), (1.3, 0.935), (0.75, 0.885), (0, 0.872), (-0.7, 0.885), (-1.3, 0.945), (-1.75, 0.915), (-2.2, 0.8))
flank_y = line((2.2, 0.8), (1.75, 0.915), (1.3, 0.94), (0.75, 0.868), (0, 0.852), (-0.7, 0.868), (-1.3, 0.95), (-1.75, 0.925), (-2.2, 0.81))
sill_y = line((2.2, 0.8), (1.7, 0.905), (1.3, 0.92), (0.8, 0.895), (-0.8, 0.895), (-1.3, 0.93), (-1.75, 0.91), (-2.2, 0.8))
ridge_y = line((2.2, 0.3), (1.6, 0.4), (0.9, 0.56), (0, 0.56), (-2.2, 0.5))
low = line((2.2, 0.17), (1.7, 0.165), (-1.7, 0.18), (-2.2, 0.22))
up = lambda f, d: (lambda x: f(x) + d)
ease = lambda a_, b_, v: (lambda t: t * t * (3 - 2 * t))(min(1, max(0, (v - a_) / (b_ - a_))))


def across(k):
    """Линия вдоль капота: 1 у крыла, 0 на ребре, -1 по центру"""
    y = lambda x: ridge_y(x) + k * (fender_y(x) - 0.07 - ridge_y(x) if k > 0 else ridge_y(x))

    def z(x):
        edge, t = fender_z(x) + 0.014, y(x) / (fender_y(x) - 0.07)
        dome = 0.013 * (1 - ease(1.5, 2.02, x)) * ease(0.7, 1.0, x)
        return hood_z(x) + 0.004 - (hood_z(x) + 0.004 - edge) * t**2.2 + dome * (ease(0.13, -0.03, k) if k < 0.13 else 0) * (1 - 0.4 * ease(-0.2, -1, k))

    return y, z


rails = [
    [(const(0.0), low), (lambda x: sill_y(x) - 0.09, low)],
    [(lambda x: sill_y(x) - 0.09, low), (sill_y, up(low, 0.055))],
    [(sill_y, up(low, 0.055)), (lambda x: (sill_y(x) + flank_y(x)) / 2 - 0.012, up(low, 0.15)), (flank_y, const(0.46)), (lambda x: (flank_y(x) + should_y(x)) / 2 - 0.004, const(0.6)), (should_y, should_z)],
    [(should_y, should_z), (lambda x: (should_y(x) + fender_y(x)) / 2 + 0.022, lambda x: (should_z(x) + fender_z(x)) / 2 + 0.012), (fender_y, fender_z), (lambda x: fender_y(x) - 0.07, up(fender_z, 0.014))],
    [across(k) for k in (1, 0.8, 0.6, 0.4, 0.25, 0.14, 0.07, 0.02, -0.03, -0.09, -0.2, -0.45, -0.75, -1)],
]
nose = lambda y, z: 2.2 - 0.27 * (abs(y) / 0.9) ** 2.7 - 0.55 * max(0, z - 0.52) ** 1.6 - 0.35 * max(0, 0.34 - z) ** 1.5
tail_step = line((0.1, 0.9), (0.2, 0.5), (0.3, 0), (0.49, 0), (0.57, 0.75), (0.9, 1.3), smooth=0.03)
tail = lambda y, z: -2.2 + 0.2 * (abs(y) / 0.9) ** 3 + 0.05 * tail_step(z)
hull = loft(rails, nose, tail, (0, 0.45), np.linspace(0, 1, 130), lambda z: 0.03 + 0.05 * ease(0.5, 0.66, z), "paint", 6)

roof_z = line((0.7, 1.19), (0.3, 1.262), (-0.2, 1.298), (-0.9, 1.29), (-1.9, 1.232), (-2.2, 1.21))
base_y = line((1.1, 0.7), (0.4, 0.745), (-0.6, 0.75), (-1.5, 0.725), (-2.2, 0.66))
top_y = line((0.6, 0.545), (-0.1, 0.575), (-0.9, 0.57), (-1.9, 0.525))
cab_rails = [
    [(const(0.0), const(0.82)), (base_y, const(0.82))],
    [(base_y, const(0.82)), (lambda x: base_y(x) * 0.6 + top_y(x) * 0.4 + 0.016, lambda x: 0.6 * 0.86 + 0.4 * roof_z(x) - 0.01), (lambda x: top_y(x) + 0.012, up(roof_z, -0.075)), (lambda x: top_y(x) - 0.045, up(roof_z, -0.026)), (lambda x: top_y(x) * 0.55, up(roof_z, -0.004)), (const(0.0), roof_z)],
]
screen = lambda y, z: 1.04 - 1.5 * (z - 0.86) - 0.17 * (abs(y) / 0.7) ** 2.2
hatch = lambda y, z: -2.12 + 0.62 * max(0, z - 0.9) + 0.1 * (abs(y) / 0.65) ** 2.5
cabin = loft(cab_rails, screen, hatch, (0, 1.0), np.linspace(0, 1, 70), lambda z: 0.035, "paint")
for o in (hull, cabin):  # иначе первый вырез красится в цвет кузова
    for name in ("dark", "gloss"):
        o.data.materials.append(mats[name])


def smooth_normals(o):
    """Нормали целой поверхности: после вырезов бликам нужна именно она"""
    me = o.data
    return tree_of(o), [v.normal.copy() for v in me.vertices], [tuple(q.vertices) for q in me.polygons], [v.co.copy() for v in me.vertices]


SMOOTH = [smooth_normals(hull), smooth_normals(cabin)]
HULL, CAB = SMOOTH[0][0], SMOOTH[1][0]


def clean_shading(o):
    me, out = o.data, []
    glassy = {i for i, m_ in enumerate(me.materials) if m_.name in ("glass", "lens")}
    skin = me.attributes["skin"].data
    for q in me.polygons:
        if not skin[q.index].value:
            out += [Vector()] * len(q.vertices)
            continue
        reach = 0.014 if q.material_index in glassy else 0.0006
        near = [h for h in ((t.find_nearest(q.center, reach), k) for k, (t, *_) in enumerate(SMOOTH)) if h[0][0]]
        near = min(near, key=lambda h: h[0][3])[1] if near else None
        for vi in q.vertices:
            n = Vector()
            if near is not None:
                t, normals, polys, cos_ = SMOOTH[near]
                p_, _, face, _ = t.find_nearest(me.vertices[vi].co)
                ids = polys[face]
                w = poly_3d_calc([cos_[i] for i in ids], p_)
                n = sum((normals[i] * w_ for i, w_ in zip(ids, w)), Vector()).normalized()
                if n.dot(q.normal) < 0:
                    n = -n
                if n.dot(q.normal) < 0.88:
                    n = Vector()
            out.append(n)
    me.normals_split_custom_set(out)


def hollow():
    """Внутренняя поверхность салона"""
    _, normals, polys, cos_ = SMOOTH[1]
    return obj([c_ - n_ * 0.03 for c_, n_ in zip(cos_, normals)], polys, "dark")


boolean(cabin, hollow())


class View:
    """Плоскость, с которой линии и контуры проецируются на поверхность: u вбок, v вверх"""

    def __init__(self, tree, direction, u, origin=(0, 0, 0)):
        self.tree, self.d, self.u = tree, Vector(direction).normalized(), Vector(u)
        self.o, self.v = Vector(origin), Vector((0, 0, 1)) if abs(Vector(direction).normalized().z) < 0.5 else Vector((1, 0, 0))

    def hit(self, a_, b_, lift=0.0):
        h = self.tree.ray_cast(self.o + self.u * a_ + self.v * b_ - self.d * 4, self.d)
        return h[0] - self.d * lift if h[0] else None

    def tube(self, pts, r, mat, lift=0.0, closed=False, n=60):
        pts = [np.array(q, float) for q in pts]
        path = curve(pts, n) if len(pts) > 2 else [pts[0] + (pts[1] - pts[0]) * t for t in np.linspace(0, 1, 16)]
        return tube([h for h in (self.hit(*q, lift) for q in path) if h], r, mat, 6)

    def rings(self, outline, count=12, step=0.02):
        """Контур и его уменьшенные копии до центра"""
        dense = []
        for i, q in enumerate(outline):
            q, w = np.array(q, float), np.array(outline[(i + 1) % len(outline)], float)
            dense += [q + (w - q) * t for t in np.linspace(0, 1, max(2, int(np.linalg.norm(w - q) / step)), endpoint=False)]
        for _ in range(2):  # чуть скругляем углы
            dense = [(dense[i - 1] + 2 * dense[i] + dense[(i + 1) % len(dense)]) / 4 for i in range(len(dense))]
        c = sum(dense) / len(dense)
        return [[c + (q - c) * k for q in dense] for k in np.linspace(1, 0.02, count)]

    def patch(self, outline, mat, lift=0.003, count=12):
        v, rows = [], self.rings(outline, count, 0.025)
        for row in rows:
            for q in row:
                v.append(self.hit(*q, lift) or v[-1])
        m = len(rows[0])
        f = [(i * m + k, i * m + (k + 1) % m, (i + 1) * m + (k + 1) % m, (i + 1) * m + k) for i in range(count - 1) for k in range(m)]
        return obj(v, f + [tuple(range((count - 1) * m, count * m))], mat)

    def groove(self, body, pts, r=0.0042, n=60):
        boolean(body, self.tube(pts, r, "dark", 0.0, n=n))

    def pocket(self, body, outline, depth, mat="dark"):
        """Вырезает нишу по контуру: дно повторяет поверхность кузова"""
        rows, m = self.rings(outline, 8), 0
        m = len(rows[0])
        v, f = [], []
        for lift in (0.08, -depth):
            for row in rows:
                for q in row:
                    v.append(self.hit(*q, lift) or v[-1])
        n = len(rows) * m
        for side in (0, n):
            f += [(side + i * m + k, side + i * m + (k + 1) % m, side + (i + 1) * m + (k + 1) % m, side + (i + 1) * m + k) for i in range(len(rows) - 1) for k in range(m)] + [tuple(range(side + n - m, side + n))]
        f += [(k, (k + 1) % m, n + (k + 1) % m, n + k) for k in range(m)]
        boolean(body, obj(v, f, mat))

    def comb(self, outline, cell, lift, mat="gloss", squash=0.62, wide=0.0042, deep=0.009):
        """Соты внутри контура: стенки с глубиной, обрезанные по краю"""
        poly = np.array(self.rings(outline)[0], float)

        def inside(q):
            a, b_ = poly, np.roll(poly, 1, 0)
            cross = (a[:, 1] > q[1]) != (b_[:, 1] > q[1])
            with np.errstate(divide="ignore", invalid="ignore"):
                return np.count_nonzero(cross & (q[0] < (b_[:, 0] - a[:, 0]) * (q[1] - a[:, 1]) / (b_[:, 1] - a[:, 1]) + a[:, 0])) % 2 == 1

        lo, hi, v, f = poly.min(0) - cell, poly.max(0) + cell, [], []
        w, h = cell * 1.5, cell * math.sqrt(3) * squash
        for i in range(int((hi[0] - lo[0]) / w) + 2):
            for j in range(int((hi[1] - lo[1]) / h) + 2):
                c = np.array((lo[0] + i * w, lo[1] + (j + 0.5 * (i % 2)) * h))
                corner = [c + (cell * math.cos(k * math.pi / 3), cell * squash * math.sin(k * math.pi / 3)) for k in range(4)]
                for a, b_ in zip(corner, corner[1:]):
                    if not inside(a):
                        a, b_ = b_, a
                    if not inside(a):
                        continue
                    if not inside(b_):
                        t0, t1 = 0.0, 1.0
                        for _ in range(10):
                            t = (t0 + t1) / 2
                            t0, t1 = (t, t1) if inside(a + (b_ - a) * t) else (t0, t)
                        b_ = a + (b_ - a) * t1
                    off = np.array((a[1] - b_[1], b_[0] - a[0]))
                    off = off / (np.linalg.norm(off) + 1e-9) * wide / 2
                    pts = [self.hit(*(q + off * o_), l_) for q in (a, b_) for o_, l_ in ((-1, lift - deep), (-0.55, lift), (0.55, lift), (1, lift - deep))]
                    if all(pts):
                        n = len(v)
                        v += pts
                        f += [(n + k, n + k + 1, n + 5 + k, n + 4 + k) for k in range(3)]
        return [obj(v, f, mat)]


mirror = lambda pts: [(-a_, b_) for a_, b_ in pts]
trim = []
front, back, above = View(HULL, (-1, 0, 0), (0, 1, 0)), View(HULL, (1, 0, 0), (0, 1, 0)), View(HULL, (0, 0, -1), (0, 1, 0))

# Решётка и нижняя губа
grille = [(-0.4, 0.615), (0.4, 0.615), (0.475, 0.5), (0.37, 0.265), (-0.37, 0.265), (-0.475, 0.5)]
front.pocket(hull, grille, 0.085)
trim += front.comb(grille, 0.036, -0.022)
trim.append(tube([front.hit(*q, 0.002) for q in front.rings(grille)[0]] + [front.hit(*front.rings(grille)[0][0], 0.002)], 0.011, "gloss", 10))
trim.append(front.tube([(-0.872, 0.21), (-0.8, 0.202), (-0.4, 0.195), (0, 0.195), (0.4, 0.195), (0.8, 0.202), (0.872, 0.21)], 0.017, "gloss", 0.012))

for s in (-1, 1):
    m = (lambda pts: pts) if s > 0 else mirror
    # Боковые воздухозаборники
    intake = [(0.575, 0.485), (0.8, 0.515), (0.845, 0.44), (0.79, 0.25), (0.56, 0.235), (0.63, 0.35)]
    front.pocket(hull, m(intake), 0.075)
    trim += front.comb(m(intake), 0.034, -0.018)
    edge = [front.hit(*q, 0.001) for q in front.rings(m(intake))[0]]
    trim.append(tube(edge + edge[:2], 0.006, "gloss", 10))
    trim.append(front.tube(m([(0.7, 0.262), (0.73, 0.37), (0.735, 0.49)]), 0.007, "gloss", -0.006))
    trim += [front.patch([(s * u + 0.011 * math.cos(t), v_ + 0.011 * math.sin(t)) for t in np.linspace(0, 6.28, 16, endpoint=False)], "gloss", 0.0015, 4) for u, v_ in ((0.53, 0.6), (0.72, 0.205))]
    # Фары: смотрим по диагонали, чтобы они заходили на крыло
    corner = View(HULL, (-0.8, -0.6 * s, 0), (-0.6, 0.8 * s, 0))
    lamp = [(-0.885, 0.578), (-0.865, 0.607), (-0.66, 0.642), (-0.44, 0.683), (-0.385, 0.69), (-0.42, 0.63), (-0.53, 0.58), (-0.72, 0.553)]
    corner.pocket(hull, lamp, 0.045)
    trim.append(corner.patch(lamp, "lens", -0.0015, 8))
    trim.append(corner.tube([(-0.86, 0.59), (-0.66, 0.627), (-0.45, 0.668)], 0.0055, "lamp", -0.008))
    for k in range(5):
        u0 = -0.8 + k * 0.066
        trim.append(corner.tube([(u0, 0.575 + k * 0.004), (u0 + 0.022, 0.607 + k * 0.0085)], 0.0065, "lamp", -0.017))
    for k in range(3):
        c_ = corner.hit(-0.765 + k * 0.1, 0.583 + k * 0.007, -0.03)
        trim.append(lathe([(-0.02, 0.0001), (-0.02, 0.019), (0.006, 0.0215), (0.008, 0.0195), (0.0, 0.0165), (0.004, 0.012), (0.007, 0.006), (0.008, 0.0001)], "gloss", 32, c_, "x"))
        trim.append(lathe([(0.005, 0.0195), (0.0085, 0.0215), (0.005, 0.0225), (0.002, 0.0215)], "alu", 32, c_, "x"))
    rim_ = [corner.hit(*q, 0.0005) for q in corner.rings(lamp)[0]]
    trim.append(tube(rim_ + rim_[:2], 0.0032, "dark", 8))
    # Задние фонари
    rear = View(HULL, (0.8, -0.6 * s, 0), (0.6, 0.8 * s, 0))
    light = [(-1.09, 0.742), (-1.08, 0.762), (-0.8, 0.79), (-0.5, 0.805), (-0.45, 0.775), (-0.52, 0.7), (-0.6, 0.665), (-0.76, 0.7)]
    rear.pocket(hull, light, 0.018)
    trim.append(rear.patch(light, "ruby", -0.004))
    trim.append(rear.tube([(-1.06, 0.75), (-0.8, 0.772), (-0.5, 0.788)], 0.006, "tail", 0.0))
    trim.append(rear.tube([(-0.5, 0.785), (-0.53, 0.715), (-0.6, 0.682)], 0.006, "tail", 0.0))
    trim += [rear.tube([(-0.93 + k * 0.05, 0.738 - k * 0.004), (-0.93 + k * 0.05, 0.757 + k * 0.002)], 0.006, "tail", -0.002) for k in range(7)]
    # Овальные трубы в нишах бампера
    outlet = [(s * (0.62 + 0.115 * math.cos(t)), 0.285 + 0.062 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 28, endpoint=False)]
    back.pocket(hull, outlet, 0.09)
    pipe = [back.hit(*q, 0.012) for q in back.rings(outlet)[0]]
    trim.append(tube(pipe + pipe[:2], 0.009, "alu", 10))
    trim.append(back.patch([(s * a_, b_) for a_, b_ in ((0.79, 0.35), (0.815, 0.35), (0.79, 0.44), (0.765, 0.44))], "tail", 0.003, 4))

# Диффузор, полоса между фонарями, крышка багажника
diffuser = [(-0.46, 0.35), (0.46, 0.35), (0.42, 0.245), (-0.42, 0.245)]
back.pocket(hull, diffuser, 0.04)
trim += back.comb(diffuser, 0.032, -0.012)
trim.append(back.tube([(-0.33, 0.752), (0, 0.756), (0.33, 0.752)], 0.0055, "gloss", 0.002))
back.groove(hull, [(-0.86, 0.6), (-0.8, 0.572), (-0.62, 0.553), (0, 0.548), (0.62, 0.553), (0.8, 0.572), (0.86, 0.6)], n=110)
trim += [back.patch([(u + 0.011 * math.cos(t), 0.47 + 0.011 * math.sin(t)) for t in np.linspace(0, 6.28, 16, endpoint=False)], "gloss", 0.0015, 4) for u in (-0.6, -0.22, 0.22, 0.6)]
trim.append(back.tube([(-0.72, 0.235), (0, 0.225), (0.72, 0.235)], 0.016, "gloss", 0.004))

# Арки: ниша под колесо, губа по краю; потом пороги, двери, ручки
for s in (-1, 1):
    side = View(HULL, (0, -s, 0), (1, 0, 0))
    for wx in (AXLE, -AXLE):
        lip = [side.hit(wx + 0.392 * math.cos(t), HUB_Z + 0.012 + 0.392 * math.sin(t), 0.002) for t in np.linspace(-0.36, math.pi + 0.36, 70)]
        trim.append(tube([h for h in lip if h], 0.0085, "paint", 10))
        a, b_ = sorted((s * 0.5, s * 1.3))
        boolean(hull, cyl(a, b_, 0.385, "dark", (wx, 0, HUB_Z + 0.012), segs=96, c=0.002))
    trim.append(side.tube([(0.9, 0.2), (0, 0.2), (-0.9, 0.205)], 0.02, "gloss", 0.004))
    side.groove(hull, [(0.7, 0.845), (0.735, 0.7), (0.74, 0.5), (0.7, 0.3), (0.62, 0.26), (0, 0.258), (-0.76, 0.262)], n=110)
    side.groove(hull, [(-0.2, 0.86), (-0.215, 0.6), (-0.21, 0.262)])
    side.groove(hull, [(-0.76, 0.262), (-0.85, 0.42), (-0.98, 0.6), (-1.09, 0.72), (-1.1, 0.88)])
    side.groove(hull, [(-1.45, 0.75), (-1.62, 0.75), (-1.62, 0.83), (-1.45, 0.83), (-1.45, 0.75)])
    for hx in (-0.07, -0.92):
        at = side.hit(hx, 0.775, 0.012)
        trim.append(box(at, (0.19, 0.022, 0.026), "paint", 0.009))
        trim.append(side.patch([(hx - 0.075, 0.755), (hx + 0.075, 0.755), (hx + 0.075, 0.795), (hx - 0.075, 0.795)], "dark", 0.0015, 4))
    # Стёкла: общая чёрная рамка и три окна поверх
    glass = View(CAB, (0, -s, 0), (1, 0, 0))
    glass.pocket(cabin, [(0.83, 0.88), (0.36, 1.17), (0.1, 1.226), (-0.5, 1.236), (-1.2, 1.214), (-1.62, 1.15), (-1.83, 0.99), (-1.72, 0.905), (-0.6, 0.885)], 0.0015, "gloss")
    for window in ([(0.66, 0.905), (0.3, 1.135), (0.08, 1.196), (-0.185, 1.207), (-0.185, 0.905)], [(-0.225, 0.905), (-0.225, 1.208), (-0.6, 1.211), (-0.99, 1.2), (-1.07, 0.915)], [(-1.12, 0.92), (-1.045, 1.193), (-1.3, 1.178), (-1.58, 1.12), (-1.74, 0.99), (-1.68, 0.93)]):
        glass.pocket(cabin, window, 0.09, "gloss")
        trim.append(glass.patch(window, "glass", -0.004, 18))
    trim.append(glass.tube([(0.84, 0.872), (0, 0.876), (-1.1, 0.884), (-1.74, 0.9)], 0.006, "gloss", 0.004))
    # Зеркало: корпус со стеклом сзади на короткой ножке
    v = []
    for t in np.linspace(0, math.pi, 25):
        for q in np.linspace(0, 2 * math.pi, 48, endpoint=False):
            r_ = math.sin(t) ** 0.55
            px, py, pz = -math.cos(t), r_ * sp(math.cos(q)), r_ * sp(math.sin(q))
            v.append((0.62 + 0.062 * px * (1 if px > 0 else 0.55) - 0.03 * py, s * (0.945 + 0.105 * py), 0.945 + 0.058 * pz * (1 - 0.18 * py)))
    trim.append(obj(v, [(i * 48 + k, i * 48 + (k + 1) % 48, (i + 1) * 48 + (k + 1) % 48, (i + 1) * 48 + k) for i in range(24) for k in range(48)], "gloss"))
    trim.append(tube(curve([(0.676, s * 0.885, 0.942), (0.681, s * 0.95, 0.943), (0.668, s * 1.02, 0.944), (0.64, s * 1.045, 0.945)]), 0.0035, "lamp", 8))
    trim.append(beam([(0.64, s * 0.75, 0.885), (0.63, s * 0.88, 0.912)], 0.03, 0.02, "gloss"))
    # Рейлинг на крыше
    top = View(CAB, (0, 0, -1), (0, 1, 0))
    trim.append(tube([p_ for p_ in (top.hit(s * (top_y(x_) - 0.045), x_, 0.028 if -1.68 < x_ < 0.02 else 0.004) for x_ in np.linspace(0.1, -1.76, 40)) if p_], 0.0115, "gloss", 10))
    # Стыки капота, уходящие к решётке
    above.groove(hull, [(s * 0.7, 0.9), (s * 0.728, 1.3), (s * 0.71, 1.65), (s * 0.63, 1.93), (s * 0.46, 2.085)], n=90)

# Капот впереди, лобовое и заднее стекло, спойлер, антенна
above.groove(hull, [(-0.46, 2.085), (-0.2, 2.128), (0.2, 2.128), (0.46, 2.085)], n=90)
wind, heck = View(CAB, (-1, 0, 0), (0, 1, 0)), View(CAB, (1, 0, 0), (0, 1, 0))
windshield = [(-0.67, 0.89), (-0.35, 0.882), (0.35, 0.882), (0.67, 0.89), (0.6, 1.06), (0.565, 1.14), (0.52, 1.18), (0.42, 1.203), (0.22, 1.214), (-0.22, 1.214), (-0.42, 1.203), (-0.52, 1.18), (-0.565, 1.14), (-0.6, 1.06)]
rear_glass = [(-0.585, 0.925), (0.585, 0.925), (0.47, 1.15), (-0.47, 1.15)]
for view_, outline in ((wind, windshield), (heck, rear_glass)):
    c_ = np.mean(outline, 0)
    view_.pocket(cabin, outline, 0.0015, "gloss")
    hole = [tuple(c_ + (np.array(q) - c_) * (0.95, 0.93)) for q in outline]
    view_.pocket(cabin, hole, 0.14, "gloss")
    trim.append(view_.patch(outline, "glass", 0.0012, 18))
trim.append(wind.tube([(-0.7, 0.888), (-0.35, 0.879), (0, 0.877), (0.35, 0.879), (0.7, 0.888)], 0.009, "dark", 0.003))
trim += [heck.tube([(0.02, 0.935), (0.2, 0.945), (0.36, 0.95)], 0.007, "dark", 0.012), cyl(-0.02, 0.03, 0.018, "dark", heck.hit(0.02, 0.935), "x", 20)]
trim += [wind.tube([(u, 0.89), (u + 0.24, 0.898), (u + 0.5, 0.93)], 0.0055, "dark", 0.011) for u in (-0.56, 0.02)]
wing = [(x_, y_, z_) for y_ in np.linspace(-0.53, 0.53, 25) for x_, z_ in ((-1.8, 1.252 - 0.09 * y_**2), (-2.045 + 0.13 * y_**2, 1.234 - 0.1 * y_**2), (-2.04 + 0.13 * y_**2, 1.206 - 0.1 * y_**2), (-1.8, 1.196 - 0.09 * y_**2))]
trim.append(obj(wing, [(i * 4 + k, i * 4 + (k + 1) % 4, i * 4 + 4 + (k + 1) % 4, i * 4 + 4 + k) for i in range(24) for k in range(4)] + [(0, 1, 2, 3), (96, 97, 98, 99)], "paint", 0.005))
trim.append(obj([(-1.52, -0.012, 1.24), (-1.52, 0.012, 1.24), (-1.68, 0.016, 1.235), (-1.68, -0.016, 1.235), (-1.655, 0, 1.305), (-1.675, 0, 1.305)], [(0, 1, 2, 3), (0, 1, 4), (1, 2, 5, 4), (2, 3, 5), (3, 0, 4, 5)], "gloss", 0.003))
# Салон: полость под стёклами, четыре кресла, панель и руль
boolean(hull, hollow())
boolean(hull, box((-0.17, 0, 0.72), (1.55, 1.3, 0.5), "dark", 0))


def seat(x_, y_):
    parts = [box((x_, y_, 0.56), (0.5, 0.46, 0.15), "seat", 0.05), beam([(x_ - 0.2, y_, 0.58), (x_ - 0.31, y_, 0.85), (x_ - 0.36, y_, 1.0)], 0.44, 0.13, "seat", 0.05), box((x_ - 0.385, y_, 1.08), (0.09, 0.25, 0.14), "seat", 0.035)]
    return parts + [box((x_ + 0.02, y_ + q * 0.2, 0.62), (0.44, 0.07, 0.07), "seat", 0.03) for q in (-1, 1)]


for x_, y_ in ((0.12, 0.36), (0.12, -0.36), (-0.6, 0.36), (-0.6, -0.36)):
    trim += seat(x_, y_)
trim += [box((0.64, 0, 0.83), (0.3, 1.28, 0.13), "seat", 0.045), box((0.2, 0, 0.6), (0.9, 0.17, 0.2), "gloss", 0.03), box((0.5, 0, 0.9), (0.02, 0.3, 0.1), "gloss", 0.008), box((0.66, 0.36, 0.905), (0.16, 0.34, 0.05), "seat", 0.02)]
wheel_ = [Vector((0.4 + 0.055 * math.sin(t), 0.36 + 0.175 * math.cos(t), 0.875 + 0.165 * math.sin(t))) for t in np.linspace(0, 2 * math.pi, 41)]
trim += [tube(wheel_, 0.014, "gloss", 10), box((0.4, 0.36, 0.875), (0.04, 0.12, 0.08), "gloss", 0.015), tube([wheel_[1], wheel_[21]], 0.011, "gloss", 8)]
for o in [hull, cabin, *(t for t in trim if t.data.materials[0].name in ("glass", "lens"))]:
    o.data.attributes.new("skin", "BOOLEAN", "FACE").data.foreach_set("value", [True] * len(o.data.polygons))
body = join("body", [hull, cabin, *trim], 38)
clean_shading(body)

if __name__ == "__main__" and "--" in sys.argv:
    out = sys.argv[sys.argv.index("--") + 1]
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_texcoords=False, export_draco_mesh_compression_enable=True,
                              export_draco_position_quantization=16, export_draco_normal_quantization=12)
    print("VERTS", {o.name: len(o.data.vertices) for o in bpy.data.objects})
