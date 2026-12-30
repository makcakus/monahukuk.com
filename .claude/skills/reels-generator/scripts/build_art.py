#!/usr/bin/env python3
"""Reels illüstrasyonlarını 3B modellerden üretir (resources/art/<ad>.webp).

Günlük rutin bunu ÇALIŞTIRMAZ; çıktı görselleri depoda hazır durur. Yalnız yeni bir çizim
eklemek ya da birini değiştirmek için gerekir. Modeller bu dosyada kodla kuruludur, hazır
model ya da yapay zekâ görseli kullanılmaz.

Kurulum (Python 3.13):  uv venv b3d && uv pip install -p b3d/bin/python bpy pillow
Kullanım:               b3d/bin/python build_art.py [ad ...] [--samples 160] [--size 1000] [--out DIR]
"""
import argparse, math, random, sys
from pathlib import Path

import bpy, bmesh
from mathutils import Vector, Matrix, Euler
from bpy_extras.object_utils import world_to_camera_view

SKILL = Path(__file__).resolve().parents[1]
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
pi = math.pi

# ------------------------------------------------------------------ malzeme

def rgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c) + (1,)


_m = {}


def mat(name, color, metal=0., rough=.5, bump=None, noise=None, coat=0., trans=0., emit=0., ior=1.45, wood=False, sheen=0.):
    if name in _m:
        return _m[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    I = b.inputs
    I["Base Color"].default_value = rgb(color)
    I["Metallic"].default_value = metal
    I["Roughness"].default_value = rough
    I["IOR"].default_value = ior
    I["Coat Weight"].default_value = coat
    I["Coat Roughness"].default_value = .12
    I["Transmission Weight"].default_value = trans
    I["Sheen Weight"].default_value = sheen
    if emit:
        I["Emission Color"].default_value = rgb(color)
        I["Emission Strength"].default_value = emit
    tc = nt.nodes.new("ShaderNodeTexCoord")
    if noise or wood:                       # iki tonlu renk oynaması
        c2, scale = noise if noise else (wood[0], wood[1])
        mp = nt.nodes.new("ShaderNodeMapping")
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        tx = nt.nodes.new("ShaderNodeTexNoise")
        tx.inputs["Scale"].default_value = scale
        tx.inputs["Detail"].default_value = 9
        tx.inputs["Roughness"].default_value = .62
        if wood:
            mp.inputs["Scale"].default_value = wood[2]
            tx.inputs["Distortion"].default_value = .7
        nt.links.new(mp.outputs["Vector"], tx.inputs["Vector"])
        rp = nt.nodes.new("ShaderNodeValToRGB")
        rp.color_ramp.elements[0].position = .34
        rp.color_ramp.elements[1].position = .68
        rp.color_ramp.elements[0].color = rgb(c2)
        rp.color_ramp.elements[1].color = rgb(color)
        nt.links.new(tx.outputs["Fac"] if "Fac" in tx.outputs else tx.outputs[0], rp.inputs["Fac"])
        nt.links.new(rp.outputs["Color"], I["Base Color"])
    if bump:
        scale, strength = bump
        tx = nt.nodes.new("ShaderNodeTexNoise")
        tx.inputs["Scale"].default_value = scale
        tx.inputs["Detail"].default_value = 6
        nt.links.new(tc.outputs["Object"], tx.inputs["Vector"])
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = strength
        bp.inputs["Distance"].default_value = .02
        nt.links.new(tx.outputs["Fac"] if "Fac" in tx.outputs else tx.outputs[0], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], I["Normal"])
    _m[name] = m
    return m


# Palet: markanın altını, kremi ve laciverti. Her çizim yalnız bunlardan kurulur.
def BRASS(): return mat("brass", "#D9A448", 1, .24, bump=(38, .05))
def BRASS_D(): return mat("brass_d", "#A87428", 1, .36, bump=(30, .08))
def STEEL(): return mat("steel", "#C9CED8", 1, .2)
def STONE(): return mat("stone", "#EFE6D2", 0, .72, noise=("#D8CAB0", 5), bump=(60, .22))
def STONE_D(): return mat("stone_d", "#CDBE9F", 0, .8, noise=("#B5A584", 6), bump=(60, .25))
def WALNUT(): return mat("walnut", "#7A4424", 0, .34, wood=("#3A1B0D", 3.2, (1, 7, 7)), coat=.6)
def NAVY(): return mat("navy", "#1F3F86", 0, .42, coat=.25)
def NAVY_D(): return mat("navy_d", "#142A5C", 0, .45)
def PAPER(): return mat("paper", "#F7F0DF", 0, .85, bump=(90, .06))
def INK(): return mat("ink", "#33456F", 0, .7)
def GLASS(): return mat("glass", "#FFFFFF", 0, .02, trans=1, ior=1.3)
def LEATHER(): return mat("leather", "#8A4B25", 0, .46, noise=("#6B3517", 7), bump=(70, .38), coat=.15)
def GLOW(): return mat("glow", "#FFC766", 0, .5, emit=2.6)


# ------------------------------------------------------------------ geometri

def link(me, name="o", m=None, smooth=None, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    o.location, o.rotation_euler, o.scale = loc, rot, scale
    if m:
        me.materials.append(m)
    if smooth is not None and hasattr(me, "polygons"):
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.set_sharp_from_angle(angle=math.radians(smooth))
    return o


def from_bm(bm, m, smooth=35, **k):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("m")
    bm.to_mesh(me)
    bm.free()
    return link(me, m=m, smooth=smooth, **k)


def bevel(o, w, seg=3, angle=35):
    b = o.modifiers.new("b", "BEVEL")
    b.width, b.segments, b.limit_method, b.angle_limit = w, seg, "ANGLE", math.radians(angle)
    b.harden_normals = False
    return o


def box(size, loc, m, bev=.02, rot=(0, 0, 0), seg=3):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    o = from_bm(bm, m, loc=loc, rot=rot)
    return bevel(o, bev, seg) if bev else o


def lathe(profile, m, seg=96, loc=(0, 0, 0), rot=(0, 0, 0), smooth=32, rfun=None):
    """profile: [(r, z), ...] aşağıdan yukarı. rfun(açı, z) -> yarıçap çarpanı (yiv için)."""
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        if r <= 1e-6:
            rings.append([bm.verts.new((0, 0, z))])
        else:
            rings.append([bm.verts.new((r * (rfun(2 * pi * k / seg, z) if rfun else 1) * math.cos(2 * pi * k / seg),
                                        r * (rfun(2 * pi * k / seg, z) if rfun else 1) * math.sin(2 * pi * k / seg), z))
                          for k in range(seg)])
    for a, b in zip(rings, rings[1:]):
        for k in range(seg):
            j = (k + 1) % seg
            if len(a) == 1 and len(b) == 1:
                continue
            if len(a) == 1:
                bm.faces.new((a[0], b[k], b[j]))
            elif len(b) == 1:
                bm.faces.new((a[k], a[j], b[0]))
            else:
                bm.faces.new((a[k], a[j], b[j], b[k]))
    return from_bm(bm, m, smooth=smooth, loc=loc, rot=rot)


def smooth_profile(pts, n=8):
    """Catmull-Rom ile yumuşatılmış profil."""
    out = []
    P = [pts[0]] + list(pts) + [pts[-1]]
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1:i + 3]
        for k in range(n):
            t = k / n
            out.append(tuple(.5 * (2 * p1[d] + (p2[d] - p0[d]) * t + (2 * p0[d] - 5 * p1[d] + 4 * p2[d] - p3[d]) * t * t
                                   + (3 * p1[d] - p0[d] - 3 * p2[d] + p3[d]) * t ** 3) for d in range(len(p1))))
    out.append(tuple(pts[-1]))
    return out


def tube(pts, r, m, radii=None, cyclic=False, smooth=True, res=8):
    cu = bpy.data.curves.new("c", "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = "3D", r, res, True
    p = [Vector(x) for x in (smooth_profile(pts, 10) if smooth and not cyclic else pts)]
    sp = cu.splines.new("POLY")
    sp.points.add(len(p) - 1)
    for i, v in enumerate(p):
        sp.points[i].co = (*v, 1)
        if radii:
            t = i / (len(p) - 1) * (len(radii) - 1)
            a = min(int(t), len(radii) - 2)
            sp.points[i].radius = radii[a] + (radii[a + 1] - radii[a]) * (t - a)
    sp.use_cyclic_u = cyclic
    sp.use_smooth = True
    return link(cu, m=m)


def extrude(outline, depth, m, bev=.02, loc=(0, 0, 0), rot=(0, 0, 0), holes=(), seg=3):
    """XZ düzleminde kapalı çevre, Y boyunca kalınlık (ortalı)."""
    cu = bpy.data.curves.new("x", "CURVE")
    cu.dimensions, cu.fill_mode = "2D", "BOTH"
    cu.extrude, cu.bevel_depth, cu.bevel_resolution = max(depth / 2 - bev, 0), bev, seg
    cu.offset = -bev
    for ol in (outline, *holes):
        sp = cu.splines.new("POLY")
        sp.points.add(len(ol) - 1)
        for i, (x, z) in enumerate(ol):
            sp.points[i].co = (x, z, 0, 1)
        sp.use_cyclic_u = True
    o = link(cu, m=m)
    o.matrix_world = Matrix.Translation(loc) @ Euler(rot).to_matrix().to_4x4() @ Matrix.Rotation(pi / 2, 4, "X")
    return o


def text(s, size, depth, m, loc, rot=(pi / 2, 0, 0), bev=.004):
    cu = bpy.data.curves.new("t", "FONT")
    cu.body, cu.size, cu.extrude, cu.bevel_depth = s, size, depth, bev
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    cu.font = bpy.data.fonts.load(FONT, check_existing=True)
    return link(cu, m=m, loc=loc, rot=rot)


def rrect(w, h, r, n=10, cx=0, cz=0):
    pts = []
    for sx, sz, a0 in ((1, 1, 0), (-1, 1, pi / 2), (-1, -1, pi), (1, -1, 3 * pi / 2)):
        for k in range(n + 1):
            a = a0 + k / n * pi / 2
            pts.append((cx + sx * (w / 2 - r) + r * math.cos(a), cz + sz * (h / 2 - r) + r * math.sin(a)))
    return pts


def circle(r, n=64, cx=0, cz=0):
    return [(cx + r * math.cos(2 * pi * k / n), cz + r * math.sin(2 * pi * k / n)) for k in range(n)]


def torus(R, r, m, loc, rot=(0, 0, 0), stretch=1., seg=(28, 10)):
    bm = bmesh.new()
    g = []
    for i in range(seg[0]):
        a = 2 * pi * i / seg[0]
        g.append([bm.verts.new(((R + r * math.cos(2 * pi * j / seg[1])) * math.cos(a) * stretch,
                                (R + r * math.cos(2 * pi * j / seg[1])) * math.sin(a), r * math.sin(2 * pi * j / seg[1])))
                  for j in range(seg[1])])
    for i in range(seg[0]):
        for j in range(seg[1]):
            bm.faces.new((g[i][j], g[(i + 1) % seg[0]][j], g[(i + 1) % seg[0]][(j + 1) % seg[1]], g[i][(j + 1) % seg[1]]))
    return from_bm(bm, m, smooth=80, loc=loc, rot=rot)


def chain(a, b, m, size=.034):
    a, b = Vector(a), Vector(b)
    d = b - a
    n = max(2, round(d.length / (size * 2.35)))
    q = d.to_track_quat("X", "Z")
    for i in range(n):
        o = torus(size, size * .27, m, a + d * ((i + .5) / n), stretch=1.5, seg=(18, 7))
        o.rotation_mode = "QUATERNION"
        o.rotation_quaternion = q @ Euler((pi / 2 * (i % 2) + .35, 0, 0)).to_quaternion()


def group(before, M):
    """before kümesinden sonra eklenen nesneleri M ile taşı/döndür."""
    bpy.context.view_layer.update()
    for o in bpy.data.objects:
        if o not in before:
            o.matrix_world = M @ o.matrix_world


def snap(): return set(bpy.data.objects)


# ------------------------------------------------------------------ çizimler

def terazi():
    B, D = BRASS(), BRASS_D()
    lathe([(0, 0), (.62, 0), (.64, .02), (.64, .07), (.6, .1), (.54, .11), (.52, .15), (.44, .19), (.3, .23), (.17, .28), (.12, .34),
           (.1, .4), (.13, .43), (.13, .47), (.085, .51)], B)
    lathe(smooth_profile([(.085, .5), (.1, .62), (.075, .8), (.055, 1.1), (.05, 1.5), (.055, 1.8), (.075, 1.86)]), B)
    lathe([(.0, 1.84), (.1, 1.84), (.115, 1.87), (.1, 1.9), (.07, 1.92), (.07, 2.0), (.1, 2.02), (.1, 2.06), (.06, 2.09), (.045, 2.2)], D)
    lathe(smooth_profile([(.04, 2.18), (.075, 2.24), (.085, 2.3), (.06, 2.37), (.02, 2.42), (.012, 2.5), (0, 2.54)]), B)
    for s in (-1, 1):
        tube([(0, 0, 2.06), (s * .3, 0, 2.13), (s * .7, 0, 2.1), (s * 1.02, 0, 2.02), (s * 1.16, 0, 2.05), (s * 1.17, 0, 2.13), (s * 1.09, 0, 2.15)],
             .05, B, radii=[1.25, 1.1, .85, .7, .62, .5, .35])
        tube([(s * .06, 0, 1.75), (s * .2, 0, 1.86), (s * .36, 0, 1.98), (s * .5, 0, 2.1)], .022, D)
        top = Vector((s * 1.08, 0, 1.99))
        torus(.045, .012, D, top + Vector((0, 0, -.01)), rot=(pi / 2, 0, 0))
        torus(.036, .01, D, top + Vector((0, 0, -.08)), rot=(pi / 2, 0, pi / 2))
        hub = top + Vector((0, 0, -.13))
        lathe([(0, -.03), (.03, -.02), (.035, 0), (.02, .03), (0, .035)], B, seg=32, loc=hub)
        zp = .98
        lathe([(0, 0), (.1, .004), (.24, .035), (.35, .09), (.42, .17), (.445, .18), (.45, .195), (.435, .205), (.405, .19), (.335, .115), (.22, .06),
               (.1, .03), (0, .026)], B, loc=(s * 1.08, 0, zp))
        for k in range(3):
            a = 2 * pi * k / 3 + pi / 2 + .28 * s
            e = Vector((s * 1.08 + .432 * math.cos(a), .432 * math.sin(a), zp + .2))
            chain(hub + Vector((0, 0, -.02)), e, B, .023)
    return dict(az=14, el=9)


def tokmak():
    W, B = WALNUT(), BRASS()
    # ses bloğu
    lathe([(0, 0), (.72, 0), (.76, .03), (.76, .1), (.72, .14), (.69, .15), (.69, .2), (.65, .24), (0, .24)], W)
    lathe([(.7, .148), (.715, .155), (.715, .192), (.7, .2)], B)
    s = snap()
    # baş (Z ekseni boyunca), sonra yatırılır
    half = [(0, .62), (.29, .62), (.335, .6), (.35, .55), (.35, .47), (.325, .43), (.3, .42), (.3, .39), (.33, .37), (.335, .3)]
    p = [(r, -z) for r, z in half] + [(.3, -.27), (.285, -.17)] + [(.285, .17), (.3, .27)] + [(r, z) for r, z in reversed(half)]
    lathe(p, W)
    lathe([(.285, -.15), (.31, -.14), (.32, -.1), (.32, .1), (.31, .14), (.285, .15)], B)
    for z in (-.405, .405):
        lathe([(.298, z - .018), (.312, z - .012), (.312, z + .012), (.298, z + .018)], B)
    h = smooth_profile([(.07, .25), (.062, .5), (.055, .8), (.06, 1.1), (.085, 1.45), (.1, 1.75), (.088, 1.95), (.06, 2.02)])
    lathe(h + [(0, 2.03)], W, rot=(-pi / 2, 0, 0))
    lathe([(.1, .28), (.105, .3), (.1, .36), (.07, .38)], B, rot=(-pi / 2, 0, 0))
    lathe([(.092, 1.9), (.1, 1.92), (.1, 1.97), (.075, 2.04), (.04, 2.07), (0, 2.08)], B, rot=(-pi / 2, 0, 0))
    M = Matrix.Translation((0, 0, .24 + .37)) @ Matrix.Rotation(math.radians(-38), 4, "Z") @ Matrix.Rotation(math.radians(-17), 4, "X") @ \
        Matrix.Rotation(pi / 2, 4, "Y")
    # baş bloğun üstüne, sap arkaya-sağa doğru yükselir
    M = Matrix.Translation((-.05, 0, .62)) @ Matrix.Rotation(math.radians(-62), 4, "Z") @ Matrix.Rotation(math.radians(16), 4, "X") @ Matrix.Rotation(pi / 2, 4, "Y")
    group(s, M)
    return dict(az=0, el=20)


def adliye():
    S, D, B = STONE(), STONE_D(), BRASS()
    for i in range(6):                                   # basamaklar
        box((3.5 - i * .1, 2.1 - i * .16, .075), (0, .1 + i * .05, .0375 + i * .075), S if i % 2 == 0 else D, .008)
    z0 = .45
    box((2.86, 1.35, .05), (0, .35, z0 + .02), S, .008)
    box((2.5, .9, 1.42), (0, .62, z0 + .72), D, .01)      # arka duvar
    # kapı ve pencereler
    box((.5, .06, 1.02), (0, .16, z0 + .53), S, .015)
    box((.4, .06, .94), (0, .135, z0 + .48), BRASS_D(), .01)
    for sx in (-1, 1):
        for k in range(3):
            box((.15, .03, .24), (sx * .095, .1, z0 + .2 + k * .29), B, .012)
    for x in (-.96, -.48, .48, .96):
        box((.24, .05, .62), (x, .165, z0 + .62), S, .012)
        box((.17, .05, .54), (x, .15, z0 + .62), GLOW(), .004)
        box((.014, .05, .54), (x, .135, z0 + .62), D, 0)
        box((.17, .05, .014), (x, .135, z0 + .66), D, 0)
    flute = lambda a, z: 1 - .055 * abs(math.sin(a * 9))
    for i in range(6):                                   # yivli sütunlar
        x = -1.22 + i * .488
        y = -.18
        box((.27, .27, .045), (x, y, z0 + .065), S, .008)
        lathe([(.0, 0), (.125, 0), (.13, .02), (.125, .04), (.11, .05), (.118, .065), (.105, .08)], S, seg=48, loc=(x, y, z0 + .085))
        lathe([(.1, .16), (.1, .5), (.094, .9), (.083, 1.34)], S, seg=108, loc=(x, y, z0), rfun=flute, smooth=20)
        lathe([(.083, 1.335), (.09, 1.35), (.085, 1.365), (.1, 1.39), (.125, 1.42), (.13, 1.435), (0, 1.436)], S, seg=48, loc=(x, y, z0))
        for sx in (-1, 1):
            lathe([(0, -.13), (.04, -.13), (.046, -.12), (.04, 0), (.046, .12), (.04, .13), (0, .13)], S, seg=28,
                  loc=(x + sx * .105, y, z0 + 1.41), rot=(pi / 2, 0, 0))
        box((.28, .28, .04), (x, y, z0 + 1.46), S, .008)
    zt = z0 + 1.48
    box((2.82, 1.3, .1), (0, .36, zt + .05), S, .006)
    box((2.86, 1.34, .1), (0, .36, zt + .15), S, .006)
    for i in range(29):
        box((.045, .04, .07), (-1.37 + i * 2.74 / 28, -.32, zt + .235), S, .003)
    box((2.8, 1.28, .08), (0, .36, zt + .24), D, 0)
    box((3.04, 1.52, .05), (0, .36, zt + .3), S, .01)
    # alınlık
    tri = [(-1.5, 0), (1.5, 0), (0, .56)]
    inn = [(-1.2, .06), (1.2, .06), (0, .505)]
    extrude(tri, .16, S, .008, loc=(0, -.31, zt + .325), holes=(inn,))
    extrude(tri, 1.3, D, .004, loc=(0, .42, zt + .325))
    for sx in (-1, 1):
        L = math.hypot(1.6, .6)
        box((L, 1.56, .05), (sx * .78, .36, zt + .325 + .315), S, .01, rot=(0, sx * math.atan2(.56, 1.5), 0))
    lathe([(0, 0), (.13, 0), (.145, .012), (.145, .03), (.12, .035), (.11, .02), (0, .02)], B, loc=(0, -.235, zt + .53), rot=(pi / 2, 0, 0))
    # madalyonda küçük terazi
    zc, yc = zt + .53, -.265
    tube([(0, yc, zc - .07), (0, yc, zc + .075)], .007, B, smooth=False)
    tube([(-.065, yc, zc + .05), (.065, yc, zc + .05)], .006, B, smooth=False)
    for sx in (-1, 1):
        tube([(sx * .065 - .025, yc, zc - .01), (sx * .065, yc, zc + .05), (sx * .065 + .025, yc, zc - .01)], .003, B, smooth=False)
        box((.056, .01, .012), (sx * .065, yc, zc - .015), B, .003)
    lathe([(0, 0), (.05, 0), (.03, .03), (.05, .07), (.03, .12), (0, .14)], B, seg=32, loc=(0, -.25, zt + .92))
    return dict(az=-20, el=9, lens=60)


def ev():
    S, D, B = STONE(), STONE_D(), BRASS()
    roof = mat("roof", "#2B4C92", 0, .5, noise=("#1C3468", 4), bump=(40, .2))
    lawn = mat("lawn", "#C9B78F", 0, .9, bump=(40, .4))
    box((3.1, 2.7, .1), (0, 0, .05), D, .03)
    box((2.0, 1.5, 1.15), (0, .1, .67), S, .01)
    gable = [(-1.0, 0), (1.0, 0), (0, .8)]
    extrude(gable, 1.5, S, .004, loc=(0, .1, 1.24))
    a = math.atan2(.8, 1.0)
    L = math.hypot(1.18, .944)
    for sx in (-1, 1):                                   # kiremit sıraları
        n = 11
        for i in range(n):
            t = (i + .5) / n
            x, z = sx * 1.18 * t, 2.09 - .944 * t
            box((L / n * 1.28, 1.86, .035), (x, .1, z + .02), roof, .008, rot=(0, sx * (a - .06), 0))
        box((L, .05, .1), (sx * .59, -.84, 2.09 - .472 - .035), S, .008, rot=(0, sx * a, 0))
    tube([(0, -.85, 2.13), (0, 1.05, 2.13)], .045, roof, smooth=False)
    box((.3, .3, .8), (.56, .45, 1.98), D, .012)
    box((.37, .37, .07), (.56, .45, 2.4), S, .012)
    lathe([(0, 0), (.07, 0), (.08, .1), (.06, .1), (.055, .02), (0, .02)], BRASS_D(), seg=32, loc=(.56, .45, 2.43))

    def window(x, z, w, h):
        box((w + .1, .06, h + .1), (x, -.66, z), S, .012)
        box((w, .05, h), (x, -.675, z), GLOW(), .003)
        box((.022, .05, h), (x, -.69, z), S, .003)
        box((w, .05, .022), (x, -.69, z), S, .003)
        box((w + .17, .12, .04), (x, -.69, z - h / 2 - .06), D, .008)
    window(.52, .74, .46, .5)
    window(-.62, .74, .36, .5)
    lathe([(0, 0), (.17, 0), (.17, .05), (0, .05)], S, loc=(0, -.63, 1.58), rot=(pi / 2, 0, 0))
    lathe([(0, 0), (.125, 0), (.125, .06), (0, .06)], GLOW(), loc=(0, -.63, 1.58), rot=(pi / 2, 0, 0))
    box((.02, .02, .25), (0, -.69, 1.58), S, 0); box((.25, .02, .02), (0, -.69, 1.58), S, 0)
    # kapı
    box((.44, .07, .86), (-.08, -.665, .54), S, .012)
    box((.34, .06, .8), (-.08, -.685, .51), WALNUT(), .01)
    for z in (.32, .69):
        box((.22, .02, .25), (-.08, -.715, z), WALNUT(), .014)
    lathe([(0, 0), (.022, .005), (.026, .02), (.014, .04), (0, .042)], B, seg=24, loc=(.05, -.715, .5), rot=(pi / 2, 0, 0))
    box((.62, .3, .06), (-.08, -.82, .13), D, .012); box((.8, .46, .04), (-.08, -.88, .11), S, .012)
    box((.66, .34, .045), (-.08, -.83, 1.04), roof, .012, rot=(.16, 0, 0))
    random.seed(4)
    hedge = mat("hedge", "#B98B3C", 0, .8, noise=("#7E5A20", 9), bump=(22, 1))
    for x, y, r in ((.4, -.86, .16), (.68, -.88, .19), (.95, -.83, .17), (-.55, -.86, .16), (-.82, -.84, .2)):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=5, radius=r)
        for v in bm.verts:
            v.co *= 1 + .1 * math.sin(v.co.x * 60 + x * 9) * math.sin(v.co.y * 55) * math.sin(v.co.z * 58)
        from_bm(bm, hedge, smooth=80, loc=(x, y, .1 + r * .75))
    return dict(az=-27, el=13, lens=60)


def para():
    B = BRASS()
    F = mat("coinfield", "#8A5A1C", 1, .5, bump=(80, .12))

    def coin(M):
        s = snap()
        reed = lambda a, z: 1 + (.008 if math.sin(a * 60) > 0 else 0)
        lathe([(0, 0), (.4, 0), (.41, .012), (.485, .012), (.495, .02), (.5, .03), (.5, .08), (.495, .09), (.485, .098), (.41, .098), (.4, .086), (0, .086)],
              B, seg=240, rfun=lambda a, z: reed(a, z) if .02 < z < .09 else 1, smooth=25)
        for z in (.086,):
            lathe([(0, z), (.365, z), (.365, z + .003), (0, z + .003)], F)
            text("₺", .6, .012, B, (0, .01, z + .014), rot=(0, 0, 0), bev=.007)
            torus(.375, .011, B, (0, 0, z + .002), seg=(80, 8))
        group(s, M)
    random.seed(11)
    for cx, cy, n in ((-.62, .2, 6), (.46, .42, 10), (.1, -.62, 3)):
        for i in range(n):
            coin(Matrix.Translation((cx + random.uniform(-.022, .022), cy + random.uniform(-.022, .022), i * .1)) @
                 Matrix.Rotation(random.uniform(-.25, .25), 4, "Z"))
    # yaslanmış iki para
    coin(Matrix.Translation((.93, -.52, .47)) @ Matrix.Rotation(math.radians(14), 4, "Z") @ Matrix.Rotation(math.radians(74), 4, "X") @ Matrix.Translation((0, 0, -.05)))
    coin(Matrix.Translation((-.98, -.78, .0)) @ Matrix.Rotation(.05, 4, "Z"))
    return dict(az=-8, el=27)


def kalkan():
    B, N = BRASS(), NAVY()

    def outline(k):
        top = [(-1.0, .98), (-.55, 1.03), (-.22, 1.12), (0, 1.24), (.22, 1.12), (.55, 1.03), (1.0, .98)]
        right = [(1.0, .98), (1.0, .4), (.94, -.1), (.76, -.56), (.45, -.94), (0, -1.26)]
        R = smooth_profile(right, 10)
        T = smooth_profile(top, 8)
        L = [(-x, z) for x, z in reversed(R)]
        pts = T[:-1] + R[:-1] + L[:-1]
        return [(x * k, z * k) for x, z in pts]
    extrude(outline(1.0), .24, B, .06, holes=(outline(.86),), seg=6)
    extrude(outline(.9), .12, N, .01, loc=(0, .03, 0))
    # bombeli mine zemin
    bm = bmesh.new()
    o = outline(.87)
    rings = []
    for j in range(13):
        t = j / 12
        rings.append([bm.verts.new((x * (1 - t), -.03 - .15 * (1 - (1 - t) ** 2), z * (1 - t))) for x, z in o] if j < 12 else [bm.verts.new((0, -.18, 0))])
    for a, b in zip(rings, rings[1:]):
        for k in range(len(a)):
            j = (k + 1) % len(a)
            bm.faces.new((a[k], a[j], b[0])) if len(b) == 1 else bm.faces.new((a[k], a[j], b[j], b[k]))
    from_bm(bm, N, smooth=80)
    ol = outline(.8)
    tube([(x, -.075, z) for x, z in ol], .016, B, cyclic=True)
    for x, z in ((-.9, .88), (.9, .88), (0, 1.13), (0, -1.13), (-.86, .12), (.86, .12)):
        lathe([(0, 0), (.045, 0), (.042, .02), (.025, .036), (0, .04)], B, seg=32, loc=(x * 1.02, -.115, z * 1.0), rot=(pi / 2, 0, 0))
    # onay işareti
    ck = [(-.47, .02), (-.33, .16), (-.1, -.09), (.36, .46), (.5, .33), (-.09, -.38)]
    extrude(ck, .16, B, .028, loc=(0, -.21, 0), seg=5)
    return dict(az=-24, el=6)


def kilit():
    B, D = BRASS(), BRASS_D()
    extrude(rrect(1.5, 1.24, .2, 12), .56, B, .07, seg=6, loc=(0, 0, 0))
    extrude(rrect(1.26, 1.0, .12, 12), .02, D, .006, loc=(0, -.285, 0), holes=(rrect(1.2, .94, .1, 12),))
    for x in (-.56, .56):
        for z in (-.43, .43):
            lathe([(0, 0), (.04, 0), (.036, .018), (0, .026)], D, seg=24, loc=(x, -.283, z), rot=(pi / 2, 0, 0))
    S = STEEL()
    arc = [(-.45, .1, .5), (-.45, .1, .98)] + [(-.45 * math.cos(t), .1, .98 + .46 * math.sin(t)) for t in [k * pi / 24 for k in range(1, 24)]] + [(.45, .1, .98), (.45, .1, .5)]
    tube([(x, 0, z) for x, _, z in arc], .1, S, smooth=False, res=12)
    for x in (-.45, .45):
        lathe([(.1, .6), (.15, .61), (.155, .64), (.14, .67), (.1, .675)], D, loc=(x, 0, 0))
    # anahtar deliği
    lathe([(0, 0), (.23, 0), (.235, .015), (.21, .03), (0, .03)], D, loc=(0, -.27, .02), rot=(pi / 2, 0, 0))
    dark = mat("dark", "#05070F", 0, .9)
    lathe([(0, 0), (.075, 0), (.075, .012), (0, .012)], dark, loc=(0, -.297, .07), rot=(pi / 2, 0, 0))
    extrude([(-.035, .06), (.035, .06), (.06, -.13), (-.06, -.13)], .012, dark, .001, loc=(0, -.303, .02))
    # anahtar
    s = snap()
    torus(.2, .042, B, (0, 0, .0), rot=(pi / 2, 0, 0), seg=(60, 16))
    lathe([(0, .2), (.06, .21), (.065, .25), (.045, .28), (.045, .32), (.06, .33), (.06, .36), (.036, .38), (.036, 1.1), (.045, 1.11), (.03, 1.14), (0, 1.145)], B, seg=40)
    for z, w in ((.92, .22), (1.03, .17)):
        box((w, .045, .075), (w / 2 + .02, 0, z), B, .01)
    group(s, Matrix.Translation((.72, -.62, -.42)) @ Matrix.Rotation(math.radians(-28), 4, "Z") @ Matrix.Rotation(math.radians(-68), 4, "Y"))
    return dict(az=-22, el=12)


def kumsaati():
    B, W, G = BRASS(), WALNUT(), GLASS()
    for z, f in ((0, 1), (2.42, -1)):
        lathe([(0, z), (.72, z), (.76, z + f * .03), (.76, z + f * .09), (.7, z + f * .13), (.62, z + f * .15), (.6, z + f * .19), (0, z + f * .19)][::f], W)
        lathe([(.755, z + f * .045), (.772, z + f * .05), (.772, z + f * .07), (.755, z + f * .075)][::f], B)
        lathe([(0, z + f * .18), (.44, z + f * .18), (.46, z + f * .2), (.44, z + f * .25), (.4, z + f * .26), (0, z + f * .26)][::f], B)
    for k in range(4):
        a = pi / 4 + k * pi / 2 + .22
        x, y = .59 * math.cos(a), .59 * math.sin(a)
        prof = [(.05, .19), (.05, .24), (.028, .28), (.034, .45), (.05, .62), (.03, .8), (.026, 1.0), (.045, 1.12), (.058, 1.21)]
        lathe(smooth_profile(prof + [(r, 2.42 - z) for r, z in reversed(prof[:-1])], 6), B, seg=36, loc=(x, y, 0))
    gl = [(.36, .25), (.44, .36), (.47, .52), (.43, .72), (.31, .92), (.15, 1.08), (.06, 1.17), (.045, 1.21)]
    outer = smooth_profile(gl + [(r, 2.42 - z) for r, z in reversed(gl[:-1])], 8)
    inner = [(max(r - .02, .022), z) for r, z in outer]
    lathe(outer + inner[::-1] + [outer[0]], G, smooth=80, seg=128)
    torus(.066, .02, B, (0, 0, 1.21), seg=(48, 12))
    sand = mat("sand", "#EBB95A", 0, .85, noise=("#C88F33", 60), bump=(160, .7))
    r_at = lambda z: min(inner[:len(inner)], key=lambda p: abs(p[1] - z))[0] - .006
    low = [(0, .262)] + [(r_at(z), z) for z in [.262 + i * .02 for i in range(16)]] + [(.33, .62), (.2, .74), (.08, .845), (0, .87)]
    lathe(low, sand, smooth=80)
    zs = [1.24 + i * .02 for i in range(24)]
    lathe([(.018, 1.22)] + [(r_at(z), z) for z in zs] + [(.24, 1.67), (.1, 1.61), (0, 1.585)], sand, smooth=80)
    tube([(0, 0, 1.24), (0, 0, .86)], .011, sand, smooth=False)
    return dict(az=0, el=9)


def telefon():
    s0 = snap()
    N = mat("phone", "#3B4F7C", .8, .3)
    extrude(rrect(1.12, 2.3, .19, 14), .13, N, .035, seg=6)
    extrude(rrect(1.12, 2.3, .19, 14), .05, BRASS(), .012, holes=(rrect(1.1, 2.28, .18, 14),))
    scr = mat("screen", "#0F2358", 0, .5, emit=.5)
    extrude(rrect(1.03, 2.21, .15, 14), .008, scr, .001, loc=(0, -.066, 0))
    extrude(rrect(.3, .07, .034, 10), .006, mat("dark", "#05070F", 0, .4), .001, loc=(0, -.071, .99))
    y = -.085
    cream = mat("ui_c", "#F5F1E6", 0, .6, emit=.35)
    gold = mat("ui_g", "#D9A448", 0, .5, emit=.35)
    navy = mat("ui_n", "#29478F", 0, .5, emit=.3)
    inkc = mat("ui_i", "#5C6C93", 0, .6)

    def bubble(cx, cz, w, h, m, side, rows, lm):
        extrude(rrect(w, h, .075, 10, cx, cz), .035, m, .01, loc=(0, y, 0))
        x = cx + side * (w / 2 - .05)
        extrude([(x - side * .13, cz - h / 2 + .03), (x + side * .03, cz - h / 2 + .06), (x + side * .035, cz - h / 2 - .055)], .033, m, .006, loc=(0, y, 0))
        for i, f in enumerate(rows):
            zz = cz + (len(rows) - 1) * .055 - i * .11
            extrude(rrect((w - .16) * f, .038, .018, 6, cx - (w - .16) * (1 - f) / 2, zz), .008, lm, .001, loc=(0, y - .02, 0))
    bubble(-.1, .66, .7, .36, cream, -1, (1, .9, .55), inkc)
    bubble(.12, .2, .66, .25, gold, 1, (1, .6), cream)
    bubble(-.1, -.28, .7, .36, cream, -1, (.95, 1, .4), inkc)
    bubble(.22, -.7, .46, .16, gold, 1, (1,), cream)
    extrude(rrect(.86, .13, .064, 10, 0, -.96), .012, navy, .002, loc=(0, y + .008, 0))
    lathe([(0, 0), (.045, 0), (.045, .015), (0, .015)], gold, seg=32, loc=(.35, y, -.96), rot=(pi / 2, 0, 0))
    for z, h in ((.55, .16), (.3, .28), (-.02, .28)):
        box((.03, .06, h), (-.565, 0, z + .1), BRASS(), .012)
    box((.03, .06, .36), (.565, 0, .3), BRASS(), .012)
    group(s0, Matrix.Rotation(math.radians(13), 4, "Y"))
    return dict(az=-17, el=8)


def belge():
    P, I, B = PAPER(), INK(), BRASS()

    def sheet(M, body):
        s = snap()
        bm = bmesh.new()
        nx, nz = 24, 40
        w, h = 1.5, 2.1
        def yy(u, v):                                     # sağ alt köşesi hafif kıvrık
            d = max(0, (u - .5) + (.45 - v))
            return -.42 * d * d - .02 * math.sin(v * 5)
        g = [[bm.verts.new(((i / nx - .5) * w, yy(i / nx, j / nz), (j / nz - .5) * h)) for i in range(nx + 1)] for j in range(nz + 1)]
        for j in range(nz):
            for i in range(nx):
                bm.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]))
        o = from_bm(bm, P, smooth=80)
        so = o.modifiers.new("s", "SOLIDIFY"); so.thickness = .012
        def strip(x0, x1, z, t, m):
            bm = bmesh.new()
            n = 16
            rows = []
            for i in range(n + 1):
                x = x0 + (x1 - x0) * i / n
                rows.append([bm.verts.new((x, yy(x / w + .5, (z + k) / h + .5) - .0165, z + k)) for k in (-t / 2, t / 2)])
            for a, b in zip(rows, rows[1:]):
                bm.faces.new((a[0], b[0], b[1], a[1]))
            from_bm(bm, m, smooth=80)
        if body:
            strip(-.36, .36, .82, .07, I)
            strip(-.2, .2, .7, .03, B)
            random.seed(3)
            z = .52
            for p in range(3):
                for k in range(4 if p < 2 else 3):
                    strip(-.58, (.58 if k < (3 if p < 2 else 2) else random.uniform(-.1, .3)), z, .026, I)
                    z -= .085
                z -= .06
            sig = [(x + .52, z) for x, z in ((-.55, -.74), (-.48, -.62), (-.45, -.8), (-.38, -.66), (-.33, -.77), (-.24, -.68), (-.2, -.77), (-.1, -.7), (.02, -.73))]
            tube([(x, yy(x / w + .5, z / h + .5) - .018, z) for x, z in sig], .009, NAVY())
            strip(-.06, .62, -.84, .008, I)
        group(s, M)
    sheet(Matrix.Translation((.16, .1, .05)) @ Matrix.Rotation(math.radians(9), 4, "Y"), False)
    sheet(Matrix.Translation((.08, .05, .02)) @ Matrix.Rotation(math.radians(4), 4, "Y"), False)
    sheet(Matrix.Rotation(math.radians(-2), 4, "Y"), True)
    # altın mühür ve kurdele
    s = snap()
    N = NAVY()
    for a in (-.3, .28):
        extrude([(-.09, 0), (.09, 0), (.09, -.52), (0, -.44), (-.09, -.52)], .02, N, .004, loc=(0, .02, 0), rot=(0, a, 0))
    wave = lambda a, z: 1 + .035 * math.cos(a * 24)
    lathe([(0, 0), (.25, 0), (.26, .012), (.25, .03), (.2, .036), (.19, .028), (0, .028)], B, seg=192, rot=(pi / 2, 0, 0), rfun=wave, smooth=30)
    lathe([(.15, .026), (.16, .036), (.17, .036), (.18, .026)], BRASS_D(), rot=(pi / 2, 0, 0))
    st = [((.105 if k % 2 == 0 else .045) * math.sin(k * pi / 5), (.105 if k % 2 == 0 else .045) * math.cos(k * pi / 5)) for k in range(10)]
    extrude(st, .03, B, .006, loc=(0, -.035, 0))
    group(s, Matrix.Translation((-.42, -.08, -.66)))
    # dolma kalem
    s = snap()
    lathe([(0, 0), (.055, .01), (.062, .05), (.064, .5), (.066, .8)], NAVY(), seg=48)
    lathe([(.066, .8), (.074, .81), (.074, .86), (.066, .87)], B, seg=48)
    lathe([(.066, .87), (.066, 1.12), (.05, 1.3), (.046, 1.34)], NAVY(), seg=48)
    lathe([(.046, 1.34), (.05, 1.35), (.05, 1.38), (.04, 1.39)], B, seg=48)
    lathe([(.04, 1.39), (.036, 1.45), (.014, 1.6), (.003, 1.66), (0, 1.665)], B, seg=48)
    lathe([(0, -.012), (.045, -.008), (.05, .01), (.05, .03)], B, seg=48)
    group(s, Matrix.Translation((.55, -.215, -.72)) @ Matrix.Rotation(math.radians(38), 4, "Y") @ Matrix.Rotation(math.radians(24), 4, "X") @ Matrix.Translation((0, 0, 1.665)) @ Matrix.Rotation(pi, 4, "X"))
    return dict(az=-20, el=9)


def kisi():
    """Kimlik kartı: gümüş çipli, kabartma portreli."""
    P, B, N, I = PAPER(), BRASS(), NAVY(), INK()
    face = mat("card", "#F3EAD6", 0, .38, coat=.5)
    extrude(rrect(2.6, 1.66, .13, 12), .07, face, .015)
    extrude(rrect(2.62, 1.68, .14, 12), .035, B, .008, holes=(rrect(2.58, 1.64, .12, 12),))
    band = [(-1.29, .83 - .13)] + [(-1.3 + .13 - .13 * math.cos(t), .7 + .13 * math.sin(t)) for t in [k * pi / 20 for k in range(11)]] + \
           [(1.17 + .13 * math.sin(t), .7 + .13 * math.cos(t)) for t in [k * pi / 20 for k in range(11)]] + [(1.3, .47), (-1.3, .47)]
    extrude(band[1:], .012, N, .002, loc=(0, -.038, 0))
    lathe([(0, 0), (.09, 0), (.09, .012), (0, .012)], B, loc=(-1.08, -.043, .65), rot=(pi / 2, 0, 0))
    extrude(rrect(.8, .045, .02, 6, -.5, .69), .008, face, .001, loc=(0, -.047, 0))
    extrude(rrect(.5, .03, .014, 6, -.65, .6), .008, B, .001, loc=(0, -.047, 0))
    # fotoğraf alanı ve kabartma portre
    extrude(rrect(.82, 1.02, .06, 10, -.75, -.2), .014, B, .004, loc=(0, -.038, 0))
    extrude(rrect(.76, .96, .045, 10, -.75, -.2), .012, NAVY_D(), .002, loc=(0, -.043, 0))
    cx, y = -.75, -.055
    G = mat("relief", "#E0AE55", .75, .34)
    sh = smooth_profile([(-.335, -.67), (-.33, -.56), (-.27, -.46), (-.12, -.4), (0, -.39), (.12, -.4), (.27, -.46), (.33, -.56), (.335, -.67)], 8)
    extrude([(cx + x, z) for x, z in sh], .1, G, .045, loc=(0, y - .015, 0), seg=8)
    extrude([(cx - .075, -.2), (cx + .075, -.2), (cx + .1, -.44), (cx - .1, -.44)], .09, G, .035, loc=(0, y - .01, 0), seg=6)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=40, radius=1)
    for v in bm.verts:                                    # çeneye doğru daralan baş
        k = 1 - .2 * max(0, -v.co.z)
        v.co = Vector((v.co.x * .172 * k, v.co.y * .11, v.co.z * .225))
    from_bm(bm, G, smooth=80, loc=(cx, y - .01, -.1))
    # bilgi satırları
    for i, (w1, w2) in enumerate(((.34, 1.0), (.42, .82), (.3, .92))):
        z = .24 - i * .26
        extrude(rrect(w1, .035, .016, 6, -.18 + w1 / 2, z), .008, B, .001, loc=(0, -.038, 0))
        extrude(rrect(w2, .062, .028, 6, -.18 + w2 / 2, z - .085), .008, I, .001, loc=(0, -.038, 0))
    # çip
    extrude(rrect(.34, .27, .05, 8, 1.0, -.55), .02, mat("chip", "#D9A448", .4, .4), .006, loc=(0, -.038, 0))
    for dz in (-.045, .045):
        box((.34, .006, .008), (1.0, -.05, -.55 + dz), BRASS_D(), 0)
    for dx in (-.07, .07):
        box((.008, .006, .26), (1.0 + dx, -.05, -.55), BRASS_D(), 0)
    extrude(rrect(.7, .05, .022, 6, .17, -.63), .008, I, .001, loc=(0, -.038, 0))
    s = snap()                                            # arkada ikinci kart
    extrude(rrect(2.6, 1.66, .13, 12), .07, N, .015)
    extrude(rrect(2.62, 1.68, .14, 12), .035, B, .008, holes=(rrect(2.58, 1.64, .12, 12),))
    group(s, Matrix.Translation((.16, .28, .2)) @ Matrix.Rotation(math.radians(-9), 4, "Y"))
    return dict(az=-24, el=10)


def canta():
    L, B = LEATHER(), BRASS()
    dk = mat("leather_d", "#5F3015", 0, .5, bump=(70, .35))
    extrude(rrect(2.5, 1.66, .2, 12), .72, L, .09, seg=6)
    extrude(rrect(2.53, 1.69, .21, 12), .05, dk, .02, loc=(0, -.3, 0), holes=(rrect(2.42, 1.58, .17, 12),))
    extrude(rrect(2.53, 1.69, .21, 12), .05, dk, .02, loc=(0, .3, 0), holes=(rrect(2.42, 1.58, .17, 12),))
    # kapak
    fl = [(-1.25, .84), (1.25, .84), (1.25, .12), (1.17, -.02), (1.02, -.08), (-1.02, -.08), (-1.17, -.02), (-1.25, .12)]
    extrude(fl, .06, L, .025, loc=(0, -.385, 0), seg=5)
    box((2.5, .76, .06), (0, -.03, .85), L, .028)
    st = mat("stitch", "#E9C98C", 0, .8)
    def stitches(p, y):
        P = [Vector((x, y, z)) for x, z in p]
        for a, b in zip(P, P[1:]):
            n = max(1, round((b - a).length / .062))
            for i in range(n):
                q0, q1 = a.lerp(b, (i + .2) / n), a.lerp(b, (i + .8) / n)
                tube([q0, q1], .008, st, smooth=False, res=2)
    stitches([(-1.18, .78), (-1.18, .13), (-1.12, .04), (-1.0, -.01), (1.0, -.01), (1.12, .04), (1.18, .13), (1.18, .78)], -.418)
    stitches([(-1.1, -.12), (-1.13, -.58), (-1.02, -.71), (1.02, -.71), (1.13, -.58), (1.1, -.12)], -.363)
    for x in (-.68, .68):                                 # kayış ve toka
        extrude([(x - .11, .84), (x + .11, .84), (x + .11, -.36), (x + .06, -.45), (x - .06, -.45), (x - .11, -.36)], .04, dk, .015, loc=(0, -.435, 0))
        stitches([(x - .075, .8), (x - .075, -.34)], -.457); stitches([(x + .075, .8), (x + .075, -.34)], -.457)
        extrude(rrect(.34, .27, .05, 8, x, -.12), .05, B, .02, loc=(0, -.47, 0), holes=(rrect(.22, .15, .025, 8, x, -.12),), seg=5)
        tube([(x, -.49, -.03), (x, -.5, -.21)], .017, B, smooth=False)
        lathe([(0, 0), (.028, 0), (.024, .014), (0, .02)], B, seg=24, loc=(x, -.455, -.32), rot=(pi / 2, 0, 0))
    tube([(-.46, 0, .87), (-.46, 0, 1.04), (-.36, 0, 1.17), (0, 0, 1.21), (.36, 0, 1.17), (.46, 0, 1.04), (.46, 0, .87)], .062, dk, radii=[.7, .8, 1, 1.12, 1, .8, .7])
    for x in (-.46, .46):
        torus(.09, .024, B, (x, 0, .94), rot=(0, pi / 2, 0)); box((.2, .2, .05), (x, 0, .885), B, .018)
    return dict(az=-27, el=13)


def araba():
    """Alt bölme yüzeyiyle kurulmuş sedan."""
    paint = mat("paint", "#E3B45C", .55, .26, coat=1)
    gl = mat("carglass", "#0C1838", 0, .05, coat=1)
    dark = mat("rubber", "#0E1220", 0, .7)
    dk = mat("trim", "#121A30", .2, .4)
    # x: boy, istasyon: (x, taban, bel yüksekliği, yarı genişlik)
    st = [(-2.12, .42, .66, .62), (-2.06, .30, .80, .76), (-1.8, .25, .90, .85), (-1.3, .24, .94, .89), (-.7, .24, .93, .90), (0, .24, .91, .90),
          (.6, .24, .89, .90), (1.1, .24, .85, .89), (1.6, .25, .77, .85), (1.98, .28, .66, .76), (2.12, .38, .55, .62)]
    bm = bmesh.new()
    rings = []
    for x, zb, zt, w in st:
        h = zt - zb
        half = [(.0, zb), (w * .72, zb), (w * .97, zb + h * .16), (w, zb + h * .5), (w * .965, zb + h * .82), (w * .86, zt - .005), (w * .45, zt + .025), (0, zt + .032)]
        ring = [(y, z) for y, z in half] + [(-y, z) for y, z in half[-2:0:-1]]
        rings.append([bm.verts.new((x, y, z)) for y, z in ring])
    n = len(rings[0])
    for a, b in zip(rings, rings[1:]):
        for k in range(n):
            bm.faces.new((a[k], b[k], b[(k + 1) % n], a[(k + 1) % n]))
    bm.faces.new(rings[0]); bm.faces.new(rings[-1][::-1])
    body = from_bm(bm, paint, smooth=80)
    s = body.modifiers.new("s", "SUBSURF"); s.levels = s.render_levels = 4
    # çamurluk oyukları
    for x in (-1.32, 1.3):
        for sy in (-1, 1):
            c = lathe([(0, -.3), (.43, -.3), (.43, .3), (0, .3)], dark, seg=72, loc=(x, sy * .82, .36), rot=(pi / 2, 0, 0))
            c.hide_render = True
            bo = body.modifiers.new("b", "BOOLEAN"); bo.object, bo.operation, bo.solver = c, "DIFFERENCE", "EXACT"
    # kabin: tek gövde; cam ve boya aynı yüzeyin farklı bölgeleri, direkler aradaki şeritler
    zb = .845
    sec = [(-1.62, .0), (-1.5, .13), (-1.12, .8), (-1.0, .92), (-.88, .97), (-.43, 1.04), (-.35, 1.04), (.08, .99), (.2, .94), (.28, .87), (.98, .13), (1.12, .0)]
    glass_top, glass_side = {1, 9}, {3, 4, 6, 7, 8, 9}
    bm = bmesh.new()
    rr = []
    for x, f in sec:
        z, w0, w1 = zb + .53 * f, .835, .835 - .235 * f
        lp = lambda t: (w0 + (w1 - w0) * t, zb - .04 + (z - zb + .02) * t)
        half = [lp(0), lp(.16), lp(.84), lp(1), (w1 * .95, z + .008), (w1 * .4, z + .034)]
        rr.append([bm.verts.new((x, -y, zz)) for y, zz in half] + [bm.verts.new((x, y, zz)) for y, zz in reversed(half)])
    for i, (a, b) in enumerate(zip(rr, rr[1:])):
        for k in range(11):
            fc = bm.faces.new((a[k], b[k], b[k + 1], a[k + 1]))
            fc.material_index = 1 if (4 <= k <= 6 and i in glass_top) or (k in (1, 9) and i in glass_side) else 0
    o = from_bm(bm, paint, smooth=80)
    o.data.materials.append(gl)
    q = o.modifiers.new("s", "SUBSURF"); q.levels = q.render_levels = 4
    # tekerlekler
    for x in (-1.32, 1.3):
        for sy in (-1, 1):
            s0 = snap()
            lathe([(.24, -.11), (.33, -.12), (.365, -.09), (.37, 0), (.365, .09), (.33, .12), (.24, .11)], dark, seg=96)
            lathe([(.24, .1), (.262, .115), (.25, .09), (.22, .05), (.06, .04), (.06, .1), (.045, .11), (0, .112)], STEEL(), seg=96)
            for k in range(10):
                a = 2 * pi * k / 10
                box((.19, .034, .03), (.15 * math.cos(a), .15 * math.sin(a), .09), STEEL(), .01, rot=(0, 0, a))
            group(s0, Matrix.Translation((x, sy * .79, .36)) @ Matrix.Rotation(sy * -pi / 2, 4, "X"))
    # farlar, ızgara, tampon, kapı çizgileri, aynalar
    lamp = mat("lamp", "#FFF1CF", 0, .1, emit=.7, coat=1)
    for sy in (-1, 1):
        o = box((.2, .3, .085), (1.93, sy * .57, .635), lamp, .04, rot=(0, .3, sy * -.5))
        box((.12, .3, .08), (-2.08, sy * .58, .7), mat("tail", "#B4502C", 0, .2, emit=.6, coat=1), .035, rot=(0, 0, sy * .3))
        box((.15, .13, .1), (.74, sy * .93, .97), paint, .045, rot=(0, 0, sy * -.2))
        box((.13, .012, .025), (-.15, sy * .905, .8), STEEL(), .01); box((.13, .012, .025), (-1.0, sy * .895, .81), STEEL(), .01)
        for x in (.72, -.32, -1.08):
            tube([(x, sy * .905, .32), (x, sy * .915, .6), (x - .015, sy * .885, .85)], .006, dk)
        tube([(1.0, sy * .9, .33), (0, sy * .915, .33), (-1.0, sy * .9, .33)], .018, STEEL())
    box((.07, .74, .13), (2.075, 0, .52), dk, .03)
    for i in range(4):
        box((.02, .7, .01), (2.115, 0, .475 + i * .03), STEEL(), .003)
    box((.05, .46, .11), (2.115, 0, .37), PAPER(), .01)
    box((.012, .4, .012), (2.142, 0, .37), INK(), 0)
    return dict(az=52, el=13, lens=70)


def saglik():
    """Stetoskop."""
    N, S, B = mat("tubing", "#EBDDC0", 0, .38, coat=.3), STEEL(), BRASS()
    tube([(-.16, 0, .2), (-.18, -.02, -.1), (-.5, -.05, -.45), (-.72, -.05, -.9), (-.35, -.05, -1.28), (.2, -.05, -1.2), (.55, -.08, -.85), (.62, -.12, -.5)], .058, N)
    tube([(-.16, 0, .15), (-.17, 0, .35)], .075, N)
    for s in (-1, 1):
        tube([(-.16 + s * .02, 0, .3), (-.16 + s * .12, 0, .52), (-.16 + s * .38, 0, .85), (-.16 + s * .46, 0, 1.2)], .052, N)
        tube([(-.16 + s * .46, 0, 1.15), (-.16 + s * .47, 0, 1.45), (-.16 + s * .4, -.05, 1.75), (-.16 + s * .27, -.12, 1.95)], .034, B)
        s0 = snap()
        lathe(smooth_profile([(0, 0), (.05, .005), (.075, .05), (.07, .11), (.035, .145), (0, .155)], 6), mat("bud", "#F3EAD6", 0, .5), seg=40, smooth=80)
        group(s0, Matrix.Translation((-.16 + s * .28, -.115, 1.93)) @ Matrix.Rotation(-s * .75, 4, "Y") @ Matrix.Rotation(.4, 4, "X"))
    s0 = snap()
    lathe([(0, -.12), (.18, -.12), (.2, -.1), (.2, -.03), (.1, 0), (.1, .03), (.34, .05), (.37, .07), (.37, .13), (.345, .15), (.31, .15), (.3, .135), (0, .135)], B)
    lathe([(0, .134), (.3, .134), (.3, .142), (0, .142)], PAPER())
    torus(.32, .016, S, (0, 0, .148), seg=(80, 10))
    group(s0, Matrix.Translation((.66, -.2, -.28)) @ Matrix.Rotation(math.radians(76), 4, "X") @ Matrix.Rotation(.0, 4, "Y"))
    tube([(.62, -.12, -.52), (.63, -.13, -.42)], .07, B, smooth=False)
    return dict(az=-14, el=8)


def tren():
    """Banliyö / metro treni, kameraya doğru gelir."""
    C, N, B, S = mat("train", "#F1E8D4", 0, .32, coat=.5), NAVY(), BRASS(), STEEL()
    dk = mat("trim", "#121A30", .2, .4)
    wn = mat("trainglass", "#0C1838", 0, .08, coat=1)
    zc, L = 1.12, 5.0
    extrude(rrect(1.36, 1.5, .26, 12), L, C, .1, loc=(0, 0, zc), seg=6)
    extrude(rrect(1.375, .2, .02, 6), L - .22, N, .008, loc=(0, 0, zc - .42))
    extrude(rrect(1.38, .035, .01, 6), L - .22, B, .004, loc=(0, 0, zc - .29))
    y = -L / 2
    extrude(rrect(1.13, .74, .16, 12), .05, dk, .02, loc=(0, y - .005, zc + .25))
    extrude(rrect(1.03, .64, .12, 12), .05, wn, .015, loc=(0, y - .02, zc + .25))
    box((.02, .03, .62), (0, y - .045, zc + .25), dk, 0)
    extrude(rrect(.62, .1, .03, 8), .03, GLOW(), .004, loc=(0, y - .05, zc + .48))
    extrude(rrect(1.12, .2, .06, 10), .04, N, .012, loc=(0, y - .005, zc - .42))
    extrude(rrect(1.12, .03, .012, 6), .04, B, .004, loc=(0, y - .01, zc - .28))
    lamp = mat("lamp", "#FFF1CF", 0, .1, emit=1.6, coat=1)
    for x in (-.42, .42):
        extrude(rrect(.24, .12, .05, 10), .05, S, .012, loc=(x, y - .015, zc - .42))
        extrude(rrect(.19, .075, .035, 10), .05, lamp, .01, loc=(x, y - .03, zc - .42))
    box((1.1, .3, .16), (0, y + .12, .3), dk, .05); box((.24, .24, .1), (0, y - .06, .33), S, .03)
    for sx in (-1, 1):                                   # yan pencereler ve kapılar
        for i in range(7):
            yy = -L / 2 + .62 + i * .63
            if i in (1, 4):
                for d in (-.115, .115):
                    box((.04, .215, 1.05), (sx * .677, yy + d, zc - .03), N, .012)
                    box((.05, .13, .42), (sx * .68, yy + d, zc + .2), GLOW(), .012)
            else:
                box((.03, .54, .47), (sx * .68, yy, zc + .22), dk, .03)
                box((.04, .47, .4), (sx * .682, yy, zc + .22), GLOW(), .025)
                box((.045, .02, .4), (sx * .685, yy, zc + .22), dk, 0)
        for yy in (-1.7, -1.05, 1.1, 1.75):               # tekerlekler
            lathe([(0, 0), (.21, 0), (.21, .05), (.16, .07), (.06, .05), (.05, .09), (0, .09)], S, seg=48, loc=(sx * .5, yy, .26), rot=(0, sx * pi / 2, 0))
        box((.1, 1.0, .12), (sx * .6, -1.38, .3), dk, .03); box((.1, 1.0, .12), (sx * .6, 1.42, .3), dk, .03)
        box((.07, L + .7, .09), (sx * .48, -.1, .02), S, .012)   # ray
    for i in range(12):
        box((1.62, .2, .07), (0, -L / 2 - .25 + i * .5, -.06), WALNUT(), .015)
    for yy in (-1.2, .2, 1.4):
        box((.8, .8, .13), (0, yy, zc + .79), STONE_D(), .04)
    return dict(az=-36, el=13, lens=48)


def drone():
    C, N, B, S = mat("shell", "#F1E8D4", 0, .3, coat=.5), NAVY(), BRASS(), STEEL()
    dk = mat("trim", "#121A30", .2, .4)
    b = box((.78, 1.15, .27), (0, 0, 0), C, .125, seg=8)
    box((.5, .8, .1), (0, .06, .13), N, .045, seg=6)
    box((.3, .03, .03), (0, -.2, .185), B, .01)
    box((.5, .06, .1), (0, -.555, .02), dk, .025)
    blade = mat("blade", "#8FA3D4", .1, .35)
    for k, (sx, sy) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
        e = Vector((sx * 1.12, sy * .92, .1))
        tube([(sx * .26, sy * .36, .0), (sx * .7, sy * .66, .05), tuple(e)], .075, C, radii=[1.25, .95, .85])
        lathe([(0, -.14), (.1, -.14), (.125, -.11), (.125, .07), (.11, .09), (0, .09)], dk, seg=48, loc=e)
        lathe([(.126, -.05), (.132, -.04), (.132, 0), (.126, .01)], B, seg=48, loc=e)
        lathe([(0, .09), (.05, .09), (.05, .15), (.03, .175), (0, .18)], B, seg=32, loc=e)
        a0 = (.5, 1.25, 2.3, .95)[k]
        for h in (0, pi):                                # burulmuş pervane kanadı
            bm = bmesh.new()
            rows = []
            for i in range(19):
                t = i / 18
                c = .035 + .085 * math.sin(pi * min(1, t * 1.15 + .08)) ** .8 if t < .97 else .03
                tw = .5 - .38 * t
                r = .03 + .72 * t
                rows.append([bm.verts.new((r, u * c * math.cos(tw), u * c * math.sin(tw) + .012 * (1 - u * u))) for u in (-1, -.5, 0, .5, 1)])
            for p, q in zip(rows, rows[1:]):
                for j in range(4):
                    bm.faces.new((p[j], q[j], q[j + 1], p[j + 1]))
            o = from_bm(bm, blade, smooth=80, loc=e + Vector((0, 0, .13)), rot=(0, 0, a0 + h))
            q = o.modifiers.new("s", "SOLIDIFY"); q.thickness = .014
        tube([tuple(e + Vector((0, 0, -.1))), tuple(e + Vector((sx * .03, 0, -.45)))], .035, dk, radii=[1, .7])
        box((.09, .02, .03), tuple(e + Vector((0, -.125 if sy < 0 else .125, -.09))), mat("led", "#FFC766", 0, .4, emit=5), .008)
    # yalpa düzeneği ve kamera
    box((.2, .1, .14), (0, -.44, -.17), S, .03)
    for x in (-.17, .17):
        box((.035, .13, .24), (x, -.52, -.29), S, .015)
    box((.36, .035, .05), (0, -.46, -.2), S, .012)
    box((.27, .27, .23), (0, -.55, -.32), dk, .06, seg=5)
    lathe([(.0, 0), (.095, 0), (.1, .02), (.1, .06), (.08, .07), (.075, .045), (0, .045)], B, seg=64, loc=(0, -.68, -.32), rot=(pi / 2, 0, 0))
    lathe([(0, .046), (.03, .06), (.0, .066)], mat("lens", "#16307A", 0, .05, coat=1), seg=48, loc=(0, -.68, -.32), rot=(pi / 2, 0, 0))
    lathe([(0, .046), (.07, .046), (.055, .058), (.03, .064), (0, .066)], mat("lens", "#16307A", 0, .05, coat=1), seg=48, loc=(0, -.68, -.32), rot=(pi / 2, 0, 0))
    group(set(), Matrix.Rotation(math.radians(-7), 4, "Y"))
    return dict(az=-24, el=22, lens=60)


ART = dict(adliye=adliye, terazi=terazi, tokmak=tokmak, belge=belge, kumsaati=kumsaati, ev=ev, para=para, kalkan=kalkan,
           kilit=kilit, araba=araba, telefon=telefon, kisi=kisi, canta=canta, saglik=saglik, tren=tren, drone=drone)


# ------------------------------------------------------------------ sahne ve render

def studio(center, R):
    """Ürün çekimi ışığı: solda büyük sıcak ana ışık, sağda soğuk kenar ışığı, üstte şerit."""
    def area(loc, size, power, color, sy=None):
        l = bpy.data.lights.new("a", "AREA")
        l.energy, l.size, l.color = power * R * R, size * R, rgb(color)[:3]
        if sy:
            l.shape, l.size_y = "RECTANGLE", sy * R
        o = bpy.data.objects.new("a", l)
        bpy.context.collection.objects.link(o)
        o.location = center + Vector(loc) * R
        o.rotation_euler = (center - o.location).to_track_quat("-Z", "Y").to_euler()
    area((-2.6, -2.9, 2.6), 2.2, 150, "#FFE9C8")
    area((3.0, -.6, 1.2), .9, 95, "#BCD0FF", 3)
    area((.4, 2.8, 2.6), 2.4, 120, "#FFD79A", .8)
    area((.8, -3.4, -.9), 2.4, 48, "#FFF3DC")
    w = bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    tc, sep, rp = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeSeparateXYZ"), nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], rp.inputs["Fac"])
    e = rp.color_ramp.elements
    e[0].position, e[0].color = 0, rgb("#0A1430")
    e[1].position, e[1].color = .9, rgb("#8A94B4")
    nt.links.new(rp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = .8


def bounds():
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o in bpy.data.objects:
        if o.type in {"MESH", "CURVE", "FONT"} and not o.hide_render:
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            step = max(1, len(me.vertices) // 400)
            pts += [ev.matrix_world @ v.co for v in list(me.vertices)[::step]]
            ev.to_mesh_clear()
    return pts


def render(name, size, samples, out):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _m.clear()
    view = ART[name]()
    bpy.context.view_layer.update()
    pts = bounds()
    lo, hi = (Vector(f(p[i] for p in pts) for i in range(3)) for f in (min, max))
    c, R = (lo + hi) / 2, (hi - lo).length / 2
    studio(c, R)
    sc = bpy.context.scene
    cam = bpy.data.cameras.new("c")
    cam.lens = view.get("lens", 75)
    co = bpy.data.objects.new("c", cam)
    bpy.context.collection.objects.link(co)
    sc.camera = co
    az, el = math.radians(view["az"]), math.radians(view["el"])
    d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    sc.render.resolution_x = sc.render.resolution_y = size
    dist, aim = R * 5, c.copy()
    for _ in range(12):                                  # kadraja oturt
        co.location = aim + d * dist
        co.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        uv = [world_to_camera_view(sc, co, p) for p in pts]
        x0, x1, y0, y1 = min(u.x for u in uv), max(u.x for u in uv), min(u.y for u in uv), max(u.y for u in uv)
        W = dist * 36 / cam.lens
        q = co.rotation_euler.to_matrix()
        aim += q @ Vector((((x0 + x1) / 2 - .5) * W, ((y0 + y1) / 2 - .5) * W, 0))
        dist *= max(x1 - x0, y1 - y0) / .95
    r = sc.render
    r.engine, r.film_transparent = "CYCLES", True
    r.image_settings.file_format, r.image_settings.color_mode, r.image_settings.color_depth = "PNG", "RGBA", "8"
    sc.cycles.samples, sc.cycles.use_denoising = samples, True
    sc.cycles.max_bounces, sc.cycles.transmission_bounces = 10, 10
    sc.cycles.film_transparent_glass = True
    sc.view_settings.view_transform = "AgX"
    for look in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try:
            sc.view_settings.look = look
            break
        except TypeError:
            pass
    sc.view_settings.exposure = view.get("exp", .25)
    png = out / f"{name}.png"
    r.filepath = str(png)
    bpy.ops.render.render(write_still=True)
    from PIL import Image
    im = Image.open(png)
    im = im.crop(im.getchannel("A").getbbox())
    im.save(out / f"{name}.webp", quality=90, method=6)
    png.unlink()
    print(f"{name}: {im.size}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*", default=[])
    ap.add_argument("--samples", type=int, default=160)
    ap.add_argument("--size", type=int, default=1000)
    ap.add_argument("--out", type=Path, default=SKILL / "resources/art")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    bad = [n for n in a.names if n not in ART]
    if bad:
        sys.exit(f"Bilinmeyen çizim: {bad}. Seçenekler: {', '.join(ART)}")
    for n in a.names or ART:
        render(n, a.size, a.samples, a.out)
