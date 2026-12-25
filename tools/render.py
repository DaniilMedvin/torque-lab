# Рендеры для страницы: blender --background --python tools/render.py -- <папка> <hero|parts|polish|car|stage|test> [выборки] [детали или кадры]
import math
import os
import sys

out, what, *rest = sys.argv[sys.argv.index("--") + 1:]
sys.argv = sys.argv[: sys.argv.index("--")]
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "car.py")).read())
SAMPLES = int(rest[0]) if rest else 64
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples, scene.cycles.use_denoising = SAMPLES, True
scene.view_settings.view_transform = "AgX"
scene.world = bpy.data.worlds.new("w")
scene.world.use_nodes = True
scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.006, 0.006, 0.007, 1)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
scene.collection.objects.link(cam)
scene.camera = cam


def area(loc, target, size, power, color=(1, 1, 1)):
    l = bpy.data.objects.new("l", bpy.data.lights.new("l", "AREA"))
    l.data.shape, l.data.size, l.data.size_y, l.data.energy, l.data.color = "RECTANGLE", *size, power, color
    l.location = loc
    l.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(l)


def look(loc, target, lens, w, h):
    cam.location, cam.data.lens = loc, lens
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene.render.resolution_x, scene.render.resolution_y = w, h


def shot(name):
    scene.render.filepath = os.path.join(out, name + ".png")
    bpy.ops.render.render(write_still=True)


wheel = [tire, rim, disc, caliper, hub, suspension]


def place(names):
    copies = []
    for o in wheel:
        for x_ in (AXLE, -AXLE):
            for s in (-1, 1):
                if o in names:
                    c = o.copy()
                    c.location, c.rotation_euler = (x_, s * TRACK, HUB_Z), (0, 0, 0 if s > 0 else math.pi)
                    scene.collection.objects.link(c)
                    copies.append(c)
        o.hide_render = True
    return copies


def worn(m):
    """Металл в тормозной пыли и мелких царапинах"""
    nodes, links = m.node_tree.nodes, m.node_tree.links
    bsdf = nodes["Principled BSDF"]
    noise, ramp, bump, coord, mapping = (nodes.new(f"ShaderNode{k}") for k in ("TexNoise", "ValToRGB", "Bump", "TexCoord", "Mapping"))
    mapping.inputs["Scale"].default_value = (40, 40, 40)
    mapping.inputs["Rotation"].default_value = (0, 0.7, 0)
    noise.inputs["Scale"].default_value = 3
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.35, 0.7
    ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (0.3, 0.3, 0.3, 1), (0.14, 0.135, 0.13, 1)
    links.new(coord.outputs["Object"], mapping.inputs["Vector"])
    links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
    links.new(noise.outputs[0], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(noise.outputs[0], bump.inputs["Height"])
    bump.inputs["Strength"].default_value = 0.25
    bump.inputs["Distance"].default_value = 0.002
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value, bsdf.inputs["Metallic"].default_value = 0.62, 0.75


if what in ("hero", "test", "car"):
    floor = box((0, 0, -0.05), (400, 400, 0.1), "dark", 0)
    floor.active_material = mats["dark"].copy()
    floor.active_material.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.28
    area((0, 0, 3.4), (0, 0, 0), (4.6, 0.5), 150)
    area((-1, 4.5, 1.6), (0, 0, 0.5), (5, 0.35), 110)
    area((4.5, -3, 1.4), (0.8, 0, 0.5), (0.4, 2.4), 90)
    area((-4.5, -2.5, 1.2), (-0.5, 0, 0.5), (0.3, 2.0), 90, (1, 0.35, 0.1))
if what == "test":
    copies = place(wheel)
    for n, (loc, tgt) in {"t1": ((4.6, -4.4, 1.7), (0, 0, 0.5)), "t2": ((-4.8, -4.2, 1.7), (0, 0, 0.5)), "t3": ((7, 0, 1.0), (0, 0, 0.6)), "t6": ((-7, 0, 1.2), (0, 0, 0.6)), "t7": ((0, -7, 0.9), (0, 0, 0.6))}.items():
        look(loc, tgt, 45, 760, 430)
        shot(n)
    if "full" not in rest:
        sys.exit()
    body.hide_render = True
    look((3.9, -3.9, 2.1), (0, 0, 0.35), 42, 760, 430)
    shot("t4")
    look((2.6, -2.6, 0.75), (1.3, -0.75, 0.36), 60, 760, 430)
    shot("t5")
if what == "hero":
    place(wheel)
    body.hide_render = True
    look((4.3, -4.5, 1.25), (0.25, 0.1, 0.52), 46, 2000, 1125)
    shot("hero")
if what in ("parts", "stage"):
    # предметная съёмка: тёмная студия, софтбоксы с мягким краем, глянцевый стол
    def add(m, kind, **inputs):
        n = m.node_tree.nodes.new("ShaderNode" + kind)
        for k, v in inputs.items():
            n.inputs[k.replace("_", " ")].default_value = v
        return n

    lit = bpy.data.collections.new("lit")  # боковой свет падает только на деталь, иначе стол отражает лампы

    def softbox(loc, target, w, h, power, color=(1, 1, 1), table_too=False, seen=False):
        m = bpy.data.materials.new("box")
        m.use_nodes = True
        t, link = m.node_tree, m.node_tree.links.new
        uv, sep, glow = add(m, "TexCoord"), add(m, "SeparateXYZ"), add(m, "Emission", Color=(*color, 1))
        link(uv.outputs["Generated"], sep.inputs[0])
        last = None
        for axis in "XY":  # яркость спадает к краям
            a_, b_ = add(m, "Math"), add(m, "MapRange", From_Max=0.5, From_Min=0.12)
            a_.operation, a_.inputs[1].default_value = "PINGPONG", 0.5
            b_.interpolation_type = "SMOOTHSTEP"
            b_.inputs["From Min"].default_value, b_.inputs["From Max"].default_value = 0.0, 0.34
            link(sep.outputs[axis], a_.inputs[0])
            link(a_.outputs[0], b_.inputs["Value"])
            if last:
                mul = add(m, "Math")
                mul.operation = "MULTIPLY"
                link(last.outputs[0], mul.inputs[0])
                link(b_.outputs[0], mul.inputs[1])
                gain = add(m, "Math")
                gain.operation, gain.inputs[1].default_value = "MULTIPLY", power
                link(mul.outputs[0], gain.inputs[0])
                link(gain.outputs[0], glow.inputs["Strength"])
            last = b_
        link(glow.outputs[0], next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL").inputs[0])
        me = bpy.data.meshes.new("box")
        me.from_pydata([(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)], [], [(0, 1, 2, 3)])
        me.materials.append(m)
        o = bpy.data.objects.new("box", me)
        o.location, o.rotation_euler = loc, (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        o.visible_camera = seen
        if not table_too:
            o.light_linking.receiver_collection = lit
        scene.collection.objects.link(o)
        return o

    def bump(m, source, strength, distance, mix=None):
        b_ = add(m, "Bump", Strength=strength, Distance=distance)
        link = m.node_tree.links.new
        link(source.outputs[0], b_.inputs["Height"])
        link(b_.outputs["Normal"], m.node_tree.nodes["Principled BSDF"].inputs["Normal"])

    def grain(m, scale, detail=3):
        n = add(m, "TexNoise", Scale=scale, Detail=detail)
        m.node_tree.links.new(add(m, "TexCoord").outputs["Object"], n.inputs["Vector"])
        return n

    def rough(m, source, lo, hi):
        r_ = add(m, "MapRange", To_Min=lo, To_Max=hi)
        r_.inputs["From Min"].default_value, r_.inputs["From Max"].default_value = 0.3, 0.7
        m.node_tree.links.new(source.outputs[0], r_.inputs["Value"])
        m.node_tree.links.new(r_.outputs[0], m.node_tree.nodes["Principled BSDF"].inputs["Roughness"])

    def turned(m):
        """Следы проточки: шум зависит только от расстояния до оси"""
        link, sep, xz, length = m.node_tree.links.new, add(m, "SeparateXYZ"), add(m, "CombineXYZ"), add(m, "VectorMath")
        link(add(m, "TexCoord").outputs["Object"], sep.inputs[0])
        link(sep.outputs["X"], xz.inputs["X"])
        link(sep.outputs["Z"], xz.inputs["Y"])
        length.operation = "LENGTH"
        link(xz.outputs[0], length.inputs[0])
        n = add(m, "TexNoise", Scale=700, Detail=2)
        n.noise_dimensions = "1D"
        link(length.outputs["Value"], n.inputs["W"])
        return n

    look_of = {n: m.node_tree.nodes["Principled BSDF"].inputs for n, m in mats.items()}
    look_of["steel"]["Base Color"].default_value = (0.5, 0.51, 0.53, 1)
    look_of["alu"]["Base Color"].default_value = (0.72, 0.73, 0.76, 1)
    n = grain(mats["alu"], 900, 1)
    rough(mats["alu"], n, 0.13, 0.17)
    look_of["dark"]["Base Color"].default_value = (0.012, 0.0125, 0.014, 1)
    n = grain(mats["dark"], 420)
    rough(mats["dark"], n, 0.36, 0.5)
    bump(mats["dark"], n, 0.25, 0.0006)
    look_of["rubber"]["Base Color"].default_value = (0.0075, 0.0075, 0.008, 1)
    n = grain(mats["rubber"], 520, 5)
    rough(mats["rubber"], n, 0.42, 0.62)
    bump(mats["rubber"], n, 0.3, 0.0005)
    look_of["accent"]["Base Color"].default_value = (0.86, 0.075, 0.006, 1)
    look_of["accent"]["Roughness"].default_value, look_of["accent"]["Coat Weight"].default_value, look_of["accent"]["Coat Roughness"].default_value = 0.42, 1, 0.07
    n = grain(mats["accent"], 330, 2)
    bump(mats["accent"], n, 0.12, 0.0004)
    cast, lathe_ = mats["steel"].copy(), mats["steel"]
    n = turned(lathe_)
    rough(lathe_, n, 0.17, 0.36)
    bump(lathe_, n, 0.22, 0.0003)
    n = grain(cast, 600, 2)
    rough(cast, n, 0.24, 0.32)
    n = grain(mats["frame"], 260, 3)
    rough(mats["frame"], n, 0.26, 0.38)
    bump(mats["frame"], n, 0.1, 0.0005)
    look_of["frame"]["Coat Weight"].default_value, look_of["frame"]["Coat Roughness"].default_value = 0.35, 0.18
    n = grain(mats["cast"], 210, 5)
    rough(mats["cast"], n, 0.4, 0.62)
    bump(mats["cast"], n, 0.45, 0.0012)
    for part in (suspension, caliper, rim):
        for k, m in enumerate(part.data.materials):
            if m == lathe_:
                part.data.materials[k] = cast

    table = box((0, 0, 0), (40, 40, 0.02), "dark", 0)
    top_ = table.active_material = bpy.data.materials.new("table")
    top_.use_nodes = True
    b = top_.node_tree.nodes["Principled BSDF"].inputs
    b["Base Color"].default_value, b["Roughness"].default_value = (0.012, 0.013, 0.015, 1), 0.2
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.004, 0.0043, 0.005, 1)
    scene.view_settings.look, scene.view_settings.exposure = "AgX - Medium High Contrast", 0.4
    chassis.hide_render = body.hide_render = True
if what == "parts":
    for o in wheel:
        if len(rest) > 1 and o.name not in rest[1:]:
            continue
        for q in wheel:
            q.hide_render = q is not o
        for q in list(lit.objects):
            lit.objects.unlink(q)
        lit.objects.link(o)
        if o is caliper:
            o.rotation_euler.y = A - math.pi / 2
        bpy.context.view_layer.update()
        co = [o.matrix_world @ v.co for v in o.data.vertices]
        pts = [Vector(f(c[k] for c in co) for k in range(3)) for f in (min, max)]
        mid = (pts[0] + pts[1]) / 2
        size = max((c - mid).length for c in co)
        table.location.z = pts[0].z - 0.01
        d = Vector({"suspension": (0.9, 0.6, 0.2), "caliper": (0.42, 1.0, 0.42)}.get(o.name, (0.62, 1.0, 0.16))).normalized()
        side_ = Vector((0, 0, 1)).cross(d).normalized()
        at = lambda f, r_, u: mid + (d * f + side_ * r_ + Vector((0, 0, u))) * size
        boxes = [softbox(at(-0.6, 0.2, 3.4), mid, 5.0 * size, 2.6 * size, 6, table_too=True), softbox(at(0.6, -3.4, 1.0), mid, 1.5 * size, 4.6 * size, 9), softbox(at(-1.6, 3.2, 1.0), mid, 0.9 * size, 4.4 * size, 13, (1, 0.93, 0.86)),
                 softbox(mid + Vector((-d.x * 1.1, d.y, 0.32)) * 4 * size, mid, 4.6 * size, 3.6 * size, {"tire": 4.5, "rim": 2.6, "suspension": 2.6}.get(o.name, 1.8)), softbox(Vector((*(mid - d * 6 * size).xy, pts[0].z + 2.3 * size)), Vector((*mid.xy, pts[0].z + 2.3 * size)), 10 * size, 4.6 * size, 0.06, table_too=True, seen=True), softbox(at(-3.0, -1.6, 3.6), mid, 1.0 * size, 3.4 * size, 9, (0.8, 0.88, 1))]
        look(mid + d * size * {"suspension": 5.7, "caliper": 6.4}.get(o.name, 7.3), mid - Vector((0, 0, 0.06 * size)), 82, 1200, 900)
        if SAMPLES < 40:
            scene.render.resolution_percentage = 50
        shot(o.name)
        for q in boxes:
            bpy.data.objects.remove(q)
if what == "stage":
    # кадры для телефона вместо живой сцены: имена совпадают с src/components/Frames.tsx
    ORDER = ["suspension", "hub", "disc", "caliper", "rim", "tire"]
    COLORS_ = {"graphite": "33383d", "silver": "b4b9be", "orange": "ff4a12", "green": "0d4a36", "sand": "b79c74"}
    FINISH = {"gloss": (0.24, 1, 0.45), "satin": (0.4, 0.15, 0.6), "matte": (0.72, 0, 0.3)}
    VIEWS = {"car": ((0.16, 0, 0.5), (0.72, -0.72, 0.2), 10.7), "wheel": ((1.27, -0.72, 0.42), (0.5, -0.88, 0.17), 2.8), "polish": ((AXLE, -TRACK, HUB_Z), (0.2, -0.98, 0.05), 2.5)}
    only = rest[1:]
    for n, power in (("lamp", 5), ("tail", 1.6)):
        look_of[n]["Emission Color"].default_value, look_of[n]["Emission Strength"].default_value = (*COLORS[n], 1), power
    chassis.data.materials[next(k for k, m in enumerate(chassis.data.materials) if m == lathe_)] = cast
    copies = place(wheel)
    chassis.hide_render = False
    scene.render.use_persistent_data = True
    table.location.z = -0.012
    for o in (chassis, body, *copies):
        lit.objects.link(o)
    rig = []

    def view(name):
        """Камера и свет вокруг всей машины: на крупных планах он тот же"""
        while rig:
            bpy.data.objects.remove(rig.pop())
        target, d, far = VIEWS[name]
        d, mid, size = Vector(d).normalized(), Vector((0, 0, 0.6)), 2.2
        side_ = Vector((0, 0, 1)).cross(d).normalized()
        at = lambda f, r_, u: mid + (d * f + side_ * r_ + Vector((0, 0, u))) * size
        rig.extend([softbox(at(-0.4, 0, 2.6), mid, 5.0 * size, 2.0 * size, 5, table_too=True), softbox(at(0.8, -3.2, 0.9), mid, 1.5 * size, 3.6 * size, 8), softbox(at(-1.2, 3.2, 1.0), mid, 1.0 * size, 3.6 * size, 11, (1, 0.93, 0.86)),
                    softbox(mid + Vector((-d.x * 1.1, d.y, 0.34)) * 3.6 * size, mid, 5.0 * size, 2.8 * size, {"car": 1.6, "wheel": 3.8, "polish": 4}[name]), softbox((7.5, -1.2, 1.7), (2, 0, 0.5), 5, 2.6, 4),
                    softbox(Vector((*(mid - d * 5 * size).xy, 1.9 * size)), Vector((*mid.xy, 1.9 * size)), 10 * size, 3.8 * size, 0.05, table_too=True, seen=True)])
        look(Vector(target) + d * far, Vector(target), 82 if name != "polish" else 78, 1000, 800)
        if SAMPLES < 40:
            scene.render.resolution_percentage = 50

    def dress(level):
        body.hide_render = level < 7
        for c in copies:
            c.hide_render = ORDER.index(c.data.name) >= level

    wants = lambda n: not only or n in only
    for level in range(7):
        name = f"b{level}"
        if wants(name):
            view("wheel" if level else "car")
            dress(level)
            shot(name)
        if level and wants("m-" + ORDER[level - 1]):  # маска виновной детали
            view("wheel")
            dress(level)
            bpy.data.objects.remove(rig.pop())
            for o in (chassis, table, *copies):
                o.is_holdout = o in (chassis, table) or o.data.name != ORDER[level - 1]
            keep, scene.cycles.samples, scene.render.film_transparent = scene.cycles.samples, 12, True
            shot("m-" + ORDER[level - 1])
            scene.cycles.samples, scene.render.film_transparent = keep, False
            for o in (chassis, table, *copies):
                o.is_holdout = False
    slot = next(k for k, m in enumerate(rim.data.materials) if m == mats["alu"])
    for name in ("p-shine", "p-dull"):
        if wants(name):
            view("polish")
            dress(6)
            if name == "p-dull":
                rim.data.materials[slot] = mats["alu"].copy()
                worn(rim.data.materials[slot])
            shot(name)
            rim.data.materials[slot] = mats["alu"]
    lin = lambda h: tuple((lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)(int(h[k:k + 2], 16) / 255) for k in (0, 2, 4))
    for color, hex_ in COLORS_.items():
        for finish, (rough_, coat, metal) in FINISH.items():
            if wants(f"f-{color}-{finish}"):
                p_ = mats["paint"].node_tree.nodes["Principled BSDF"].inputs
                p_["Base Color"].default_value = (*lin(hex_), 1)
                for key, v in (("Roughness", rough_), ("Coat Weight", coat), ("Metallic", metal), ("Coat Roughness", 0.05)):
                    p_[key].default_value = v
                view("car")
                dress(7)
                shot(f"f-{color}-{finish}")
if what == "car":
    place(wheel)
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1)
    paint = mats["paint"].node_tree.nodes["Principled BSDF"]
    paint.inputs["Base Color"].default_value, paint.inputs["Roughness"].default_value = (0.9, 0.09, 0.01, 1), 0.28
    paint.inputs["Coat Weight"].default_value = 1
    look((5.3, -4.6, 1.3), (0.05, 0, 0.5), 50, 1500, 1000)
    shot("car")
if what == "polish":
    # один и тот же диск до и после: матовый с царапинами и зеркальный
    chassis.hide_render = body.hide_render = hub.hide_render = suspension.hide_render = True
    area((0.5, 1.6, 1.0), (0, 0, 0), (1.4, 0.25), 26)
    area((-1.2, 1.2, 0.1), (0, 0, 0), (0.25, 1.6), 22)
    area((1.0, 1.5, -0.7), (0, 0, 0), (0.9, 0.12), 12, (1, 0.4, 0.15))
    look((0.42, 1.55, 0.2), (0.02, 0.05, 0), 62, 1500, 1000)
    m = rim.data.materials["alu"]
    shot("after")
    worn(m)
    shot("before")
