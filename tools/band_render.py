# SPDX-License-Identifier: Apache-2.0
"""The picture of the band that every page uses: a small 3D model, measured on photos of a real Galaxy Fit3.

    blender -b --factory-startup -P tools/band_render.py -- out.png [pixels per mm] [samples]

Millimetres. The case is 28.8 x 42.9; the picture is VIEW wide and TALL high with the case in the middle, on a transparent background.
The screen is left black, the site lays a screenshot over it (SCREEN, as parts of the case)."""
import math
import sys

import bpy

W, H, R = 28.8, 42.9, 6.1
VIEW, TALL, STRAP = 32.0, 240.0, 97.5
SCREEN = dict(left=.1115, top=.077, width=.777, height=.819)
out, scale, samples = (sys.argv[sys.argv.index("--") + 1:] + ["20", "96"][len(sys.argv) - sys.argv.index("--") - 2:])[:3]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def ring(inset, z, n=28):
    """a rounded rectangle, `inset` mm inside the outline of the case"""
    w, h, r = W / 2 - inset, H / 2 - inset, max(R - inset, .4)
    pts = []
    for cx, cy, a0 in ((w - r, h - r, 0), (r - w, h - r, 90), (r - w, r - h, 180), (w - r, r - h, 270)):
        # corners of a real case are not plain arcs, the curve starts earlier and is softer
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            c, s, p = math.cos(a), math.sin(a), 2 / 2.12
            pts.append((cx + r * math.copysign(abs(c) ** p, c), cy + r * math.copysign(abs(s) ** p, s), z))
    return pts


def loft(name, rings, mat, cap=(False, False), smooth=True):
    n, verts = len(rings[0]), [p for r in rings for p in r]
    faces = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(len(rings) - 1) for i in range(n)]
    if cap[0]:
        faces.append(tuple(range(n))[::-1])
    if cap[1]:
        faces.append(tuple(range((len(rings) - 1) * n, len(rings) * n)))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.materials.append(mat)
    me.polygons.foreach_set("use_smooth", [smooth] * len(faces))
    me.validate()
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    return ob


def material(name, color, metallic, rough, **more):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF") or m.node_tree.nodes.new("ShaderNodeBsdfPrincipled")
    o = next((x for x in m.node_tree.nodes if x.type == "OUTPUT_MATERIAL"), None) or m.node_tree.nodes.new("ShaderNodeOutputMaterial")
    m.node_tree.links.new(b.outputs[0], o.inputs[0])
    for k, v in {"Base Color": (*color, 1), "Metallic": metallic, "Roughness": rough, **more}.items():
        b.inputs[k].default_value = v
    return m


satin = material("satin", (.036, .034, .040), .15, .44)
edge = material("edge", (.17, .165, .185), .35, .34)
glass = material("glass", (.0015, .0015, .002), 0, .10, IOR=1.52)
rubber = material("rubber", (.027, .032, .035), 0, .66)

# the case: a rounded side, a thin bright line where the metal is cut, a lip, then the glass that curves down to it
side = [(3.2, -8.2), (1.3, -7.6), (.45, -6.4), (.08, -5), (0, -3.8), (.03, -2.7), (.12, -1.9), (.26, -1.15), (.44, -.66), (.62, -.36), (.75, -.22)]
loft("side", [ring(i, z) for i, z in side], satin, cap=(True, False))
loft("cut", [ring(i, z) for i, z in ((.75, -.22), (.90, -.10))], edge)
loft("lip", [ring(i, z) for i, z in ((.90, -.10), (.97, -.5))], satin)
g = []
for k in range(23):
    t = k / 22 * math.pi / 2
    g.append((.97 + 3.4 * (1 - math.cos(t)), -.44 + 1.45 * math.sin(t)))
loft("glass", [ring(i, z) for i, z in g], glass, cap=(False, True))

# the button on the right
by, bl = H / 2 - .488 * H, .205 * H / 2
btn = []
for x, k in ((W / 2 - .6, 1), (W / 2 + .30, 1), (W / 2 + .46, .97), (W / 2 + .52, .90)):
    btn.append([(x, by + (bl - 1.1) * (1 if a < 180 else -1) + 1.1 * k * math.sin(math.radians(a)), -3.6 + 1.1 * k * math.cos(math.radians(a))) for a in list(range(0, 181, 12)) + list(range(180, 360, 12))])
loft("button", btn, satin, cap=(True, True))


def strap(up):
    """a soft strip: as wide as the case allows at the joint, narrower further on, falling away from the viewer, with a round tip"""
    rings, steps = [], 240
    for k in range(steps + 1):
        s = -1.5 + (STRAP + 1.5) * k / steps
        u = min(max(s / 19, 0), 1)
        hw = 10.85 - 2.3 * math.sin(u * math.pi / 2)
        end = STRAP - s
        if end < 6:
            hw -= 6 - math.sqrt(max(36 - (6 - end) ** 2, 0))
        hw = max(hw, .05)
        z = -2.55 - .5 * (max(s, 0) - 11 * (1 - math.exp(-max(s, 0) / 11)))
        t, e, row = 1.2, min(1.05, hw), []
        for a in range(0, 360, 10):
            c, sn = math.cos(math.radians(a)), math.sin(math.radians(a))
            x = math.copysign(hw - e, c) + e * c if abs(c) > 1e-6 else 0
            crown = .22 * (1 - (x / max(hw, .1)) ** 2)
            row.append((x, (H / 2 + s) * up, z + t * sn + (crown if sn > 0 else 0)))
        rings.append(row if up > 0 else row[::-1])
    loft("strap", rings, rubber, cap=(True, True))


strap(1)
strap(-1)


def lamp(x, y, z, w, h, power, tint=(1, 1, 1)):
    d = bpy.data.lights.new("lamp", "AREA")
    d.shape, d.size, d.size_y, d.energy, d.color = "RECTANGLE", w, h, power, tint
    o = bpy.data.objects.new("lamp", d)
    o.location = (x, y, z)
    o.rotation_euler = (-o.location).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(o)


lamp(165, 26, 84, 62, 120, 250000, (1, .985, .96))        # the window on the right: the long soft reflection in the glass
lamp(-180, 18, 58, 26, 100, 90000, (.95, .97, 1))         # a thin one on the left
lamp(-20, 200, 70, 150, 30, 60000)                        # from above: the top edge and the strap
lamp(0, -210, 60, 120, 24, 24000)                         # a little from below
wd = bpy.data.worlds.new("w")
sc.world = wd
wd.use_nodes = True
bg = next((n for n in wd.node_tree.nodes if n.type == "BACKGROUND"), None) or wd.node_tree.nodes.new("ShaderNodeBackground")
wo = next((n for n in wd.node_tree.nodes if n.type == "OUTPUT_WORLD"), None) or wd.node_tree.nodes.new("ShaderNodeOutputWorld")
wd.node_tree.links.new(bg.outputs[0], wo.inputs[0])
bg.inputs[0].default_value, bg.inputs[1].default_value = (.93, .96, 1, 1), .8
wd.cycles_visibility.glossy = False                         # the flat glass stays black

cam = bpy.data.cameras.new("cam")
cam.type, cam.ortho_scale, cam.clip_end = "ORTHO", TALL, 1000
co = bpy.data.objects.new("cam", cam)
co.location = (0, 0, 300)
sc.collection.objects.link(co)
sc.camera = co
sc.render.engine = "CYCLES"
sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = "CPU", int(samples), True
sc.cycles.max_bounces = 5
sc.render.threads_mode, sc.render.threads = "FIXED", 6
sc.render.film_transparent = True
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = round(VIEW * float(scale)), round(TALL * float(scale)), 100
sc.view_settings.view_transform = "Standard"
sc.render.image_settings.file_format, sc.render.image_settings.color_mode = "PNG", "RGBA"
sc.render.filepath = out
bpy.ops.render.render(write_still=True)
