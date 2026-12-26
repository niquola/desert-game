# Desert house after a comic spread. ARGS: {glb: true} builds plain materials for the 3D viewer.
import bpy, bmesh, math, random
from math import sin, cos, pi, radians as rad
from mathutils import Vector as V, Matrix as Mx, noise
GLB = bool(ARGS.get('glb')) if isinstance(ARGS, dict) else False
random.seed(4)
CAST = bool(ARGS.get('cast')) if isinstance(ARGS, dict) else False   # leave out the figures replaced by Meshy models, report their places
SPOTS = []
MOVED = {'redhead': (14.3, -1.9, 0, 0.05), 'stripes': (13.4, -3.35, 0, 1.95), 'bluebald': (15.6, -3.2, 0, -1.78), 'worm': (14.45, -2.95, 0.45, 0.3)}   # the trio stands closer than in the picture
def hero(name, p, face, h):
    if name in MOVED: *q, face = MOVED[name]; p = V(q)
    if CAST: SPOTS.append([name, round(p.x, 3), round(p.y, 3), round(p.z, 3), round(face, 3), h])
    return CAST
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
S = bpy.context.scene; R = S.render
R.engine = 'BLENDER_EEVEE'; S.eevee.taa_render_samples = 16
R.resolution_x, R.resolution_y, R.fps = 1280, 928, 24
S.frame_start, S.frame_end = 1, 240
S.view_settings.view_transform = 'Standard'
S.world = bpy.data.worlds.new('w'); S.world.use_nodes = True
S.world.node_tree.nodes['Background'].inputs[0].default_value = (0, 0, 0, 1)

# --- the picture's camera: the near corner of the house is the origin, long wall along +X, short wall along +Y
F, EYE, HOR = 1480, 3.5, 665
RT, FW = V((.58, -.815, 0)), V((.815, .58, 0))
CAM = -17 * FW + 2 * RT + V((0, 0, EYE))
def A(px, py, depth): return CAM + FW * depth + RT * ((px - 800) / F * depth) + V((0, 0, -(py - HOR) / F * depth))
def G(px, py): return A(px, py, EYE * F / (py - HOR))          # a point on the ground under a pixel of the picture
def facing(v): return math.atan2(v.x, -v.y)                     # local front is -Y

def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c) + (1,)
mats = {}
def mat(c, shade=None, top=None, crack=0, dots=0, unlit=False):
    key = (c, shade, top, crack, dots, unlit)
    if key in mats: return mats[key]
    m = mats[key] = bpy.data.materials.new('c' + c[1:]); m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    lit = lin(c); sh = lin(shade) if shade else (lit[0] * .42, lit[1] * .5, lit[2] * .78, 1)
    m.diffuse_color = lit
    def node(t, **k):
        n = N.new(t)
        for a, v in k.items(): setattr(n, a, v)
        return n
    def math_(op, a, b):
        n = node('ShaderNodeMath', operation=op)
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)): n.inputs[i].default_value = v
            else: L.new(v, n.inputs[i])
        return n.outputs[0]
    def mix(f, a, b):
        n = node('ShaderNodeMix', data_type='RGBA'); L.new(f, n.inputs[0])
        for i, v in ((6, a), (7, b)):
            if isinstance(v, tuple): n.inputs[i].default_value = v
            else: L.new(v, n.inputs[i])
        return n.outputs[2]
    ink = None
    if crack or dots:
        P = node('ShaderNodeTexCoord').outputs['Object']
        nz = node('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 1.7; L.new(P, nz.inputs['Vector'])
        if crack:
            wob = node('ShaderNodeTexNoise'); wob.inputs['Scale'].default_value = 4; L.new(P, wob.inputs['Vector'])
            add = node('ShaderNodeVectorMath', operation='MULTIPLY_ADD'); L.new(wob.outputs['Color'], add.inputs[0]); add.inputs[1].default_value = (.35,) * 3; L.new(P, add.inputs[2])
            vo = node('ShaderNodeTexVoronoi', feature='DISTANCE_TO_EDGE'); vo.inputs['Scale'].default_value = crack; L.new(add.outputs[0], vo.inputs['Vector'])
            ink = math_('MULTIPLY', math_('LESS_THAN', vo.outputs['Distance'], .0075 * crack), math_('GREATER_THAN', nz.outputs[0], .49))
        if dots:
            v2 = node('ShaderNodeTexVoronoi'); v2.inputs['Scale'].default_value = dots; L.new(P, v2.inputs['Vector'])
            d = math_('MULTIPLY', math_('LESS_THAN', v2.outputs['Distance'], .017 * dots), math_('GREATER_THAN', nz.outputs[0], .45))
            ink = math_('MAXIMUM', ink, d) if ink else d
    INK = (.012, .01, .03, 1)
    if GLB:
        p = N['Principled BSDF']; p.inputs['Base Color'].default_value = lit; p.inputs['Roughness'].default_value = 1; p.inputs['Specular IOR Level'].default_value = 0
        if ink: L.new(mix(ink, lit, INK), p.inputs['Base Color'])
        return m
    if unlit: col = lit
    else:
        s = node('ShaderNodeShaderToRGB'); L.new(node('ShaderNodeBsdfDiffuse').outputs[0], s.inputs[0])
        if top:
            sep = node('ShaderNodeSeparateXYZ'); L.new(node('ShaderNodeNewGeometry').outputs['Position'], sep.inputs[0])
            sh = mix(math_('MULTIPLY', math_('MAXIMUM', math_('SUBTRACT', sep.outputs[2], 2.5), 0), .18), sh, lin(top))
        col = mix(math_('GREATER_THAN', s.outputs[0], .1), sh, lit)
    if ink: col = mix(ink, col, INK)
    e = node('ShaderNodeEmission')
    if isinstance(col, tuple): e.inputs[0].default_value = col
    else: L.new(col, e.inputs[0])
    L.new(e.outputs[0], N['Material Output'].inputs[0])
    return m
INKM = mat('#15101f', unlit=True).copy(); INKM.name = 'ink'
INKM.use_backface_culling = True; INKM.use_backface_culling_shadow = True

INKM_EYE = mat('#15101f', unlit=True)
# --- geometry helpers
def finish(me, m, line=1, smooth=True, vox=0, rough=0, thick=0, parent=None, name='o', soft=2):
    o = bpy.data.objects.new(name, me); S.collection.objects.link(o)
    me.materials.append(m); me.materials.append(INKM)
    if vox:
        r = o.modifiers.new('v', 'REMESH'); r.mode = 'VOXEL'; r.voxel_size = vox * (1.5 if GLB else 1); r.use_smooth_shade = True
        if soft: k = o.modifiers.new('s', 'SMOOTH'); k.iterations = soft
    elif smooth: me.shade_smooth()
    if rough:
        t = bpy.data.textures.new('n', 'CLOUDS'); t.noise_scale = .45
        d = o.modifiers.new('d', 'DISPLACE'); d.texture = t; d.strength = rough; d.texture_coords = 'GLOBAL'
    if thick: t = o.modifiers.new('t', 'SOLIDIFY'); t.thickness = thick; t.offset = 0
    if line:
        ref = V(me.vertices[0].co) if not parent else parent.location
        dist = (ref - CAM).length
        h = o.modifiers.new('ink', 'SOLIDIFY'); h.thickness = .0013 * dist * line; h.offset = 1; h.use_flip_normals = True; h.use_rim = False; h.material_offset = 1
    if parent: o.parent = parent
    return o
def mesh(verts, faces):
    me = bpy.data.meshes.new('m'); me.from_pydata([tuple(v) for v in verts], [], faces); me.update()
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free(); return me
def segs_mesh(segs, M=Mx()):
    """Each segment is (p, q, r1, r2): the hull of two balls."""
    vs, fs = [], []
    for p, q, r1, r2 in segs:
        bm = bmesh.new()
        for c, r in ((p, r1), (q, r2)):
            bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r, matrix=Mx.Translation(V(c)))
        for f in list(bm.faces): bm.faces.remove(f)
        for e in list(bm.edges): bm.edges.remove(e)
        g = bmesh.ops.convex_hull(bm, input=bm.verts)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
        bm.verts.index_update(); n = len(vs)
        vs += [M @ v.co for v in bm.verts]; fs += [[n + v.index for v in f.verts] for f in bm.faces]; bm.free()
    return mesh(vs, fs)
def blob(segs, c, M=Mx(), vox=.035, line=1, parent=None, **k):
    m = c if not isinstance(c, str) else mat(c)
    return finish(segs_mesh(segs, M), m, line, vox=vox if len(segs) > 1 else 0, parent=parent, **k)
def box_v(x0, x1, y0, y1, z0, z1): return [V((x, y, z)) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
BF = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
def box(b, c, M=Mx(), line=1, **k):
    return finish(mesh([M @ v for v in box_v(*b)], BF), mat(c) if isinstance(c, str) else c, line, smooth=False, **k)
def beam(a, b, r, c='#a58a86', r2=None, line=1): return blob([(a, b, r, r2 or r)], c, line=line)
def sheet(a, b, c, d, n, m, cols, sag=0, wave=0, unlit=True):
    """Cloth between four corners a-b-c-d; cols(i, j) gives the colour of a patch."""
    by = {}
    def pt(i, j):
        u, w = i / n, j / m
        p = (a * (1 - u) + b * u) * (1 - w) + (d * (1 - u) + c * u) * w
        return p + V((0, 0, -sag * 4 * u * (1 - u) * (.3 + w * (1 - w) * 2.8) + wave * sin(i * 1.9) * cos(j * 2.3)))
    for i in range(n):
        for j in range(m): by.setdefault(cols(i, j), []).append((i, j))
    for col, cells in by.items():
        vs, fs = [], []
        for i, j in cells:
            k = len(vs); vs += [pt(i, j), pt(i + 1, j), pt(i + 1, j + 1), pt(i, j + 1)]; fs.append((k, k + 1, k + 2, k + 3))
        me = mesh(vs, fs); bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.001); bm.to_mesh(me); bm.free(); finish(me, mat(col, unlit=unlit), 0, smooth=False)
def hem(a, b, sag=0, n=10):
    q = [a.lerp(b, i / n) - V((0, 0, sag * 4 * i / n * (1 - i / n))) for i in range(n + 1)]
    for i in range(n): beam(q[i], q[i + 1], .012, INKM_EYE, line=0)
def place(p, face=0, h=1.8): return Mx.Translation(p) @ Mx.Rotation(face, 4, 'Z') @ Mx.Scale(h / 1.8, 4)

# --- people and animals
def person(p, face=0, h=1.8, top='#7fc6cf', legs='#8b8fb5', skin='#e8b49a', robe=None, hat=None, hatc='#efe6cf', hair=None, arms='down', sit=False):
    M = place(p, face, h)
    if robe: blob([((0, 0, .14), (0, 0, 1.3), .27, .17)], robe, M)
    elif sit: blob([((s * .1, 0, .92), (s * .27, -.22, .75), .1, .09) for s in (-1, 1)] + [((s * .27, -.22, .75), (s * .3, -.12, .3), .09, .06) for s in (-1, 1)], legs, M)
    else: blob([((s * .1, 0, .88), (s * .13, 0, .1), .1, .065) for s in (-1, 1)] + [((s * .13, 0, .06), (s * .14, -.17, .05), .06, .055) for s in (-1, 1)], legs, M)
    hands = {'down': [(-.3, -.05, .85), (.3, -.05, .85)], 'front': [(-.14, -.42, 1.1), (.14, -.42, 1.1)], 'up': [(-.32, -.3, 1.5), (.28, -.1, .9)], 'hips': [(-.13, -.17, 1.0), (.13, -.17, 1.0)]}[arms]
    t = [((0, 0, .95), (0, 0, 1.36), .155, .175)]
    for s, H in zip((-1, 1), hands):
        e = V((s * .33, -.02 if arms == 'down' else -.08, 1.12)); t += [((s * .2, 0, 1.38), tuple(e), .075, .06), (tuple(e), H, .06, .05)]
        blob([(H, H, .055, .055)], skin, M, line=.7)
    blob(t, robe or top, M)
    blob([((0, 0, 1.45), (0, -.01, 1.55), .055, .055), ((0, -.02, 1.63), (0, -.01, 1.7), .1, .115)], skin, M)
    for s in (-1, 1): blob([((s * .042, -.118, 1.69), (s * .042, -.118, 1.7), .013, .013)], INKM_EYE, M, line=0)
    if hair: blob([((0, .03, 1.74), (0, .05, 1.68), .125, .125), ((-.1, .05, 1.65), (-.15, .02, 1.25), .06, .05), ((.1, .05, 1.65), (.15, .02, 1.25), .06, .05)], hair, M)
    if hat == 'wide':
        blob([((0, 0, 1.78), (0, 0, 1.88), .125, .09)], hatc, M)
        blob([((0, 0, 0), (0, 0, .01), .3, .3)], hatc, M @ Mx.Translation((0, 0, 1.77)) @ Mx.Diagonal((1, 1, .1, 1)))
    if hat == 'cone': blob([((0, .01, 1.74), (0, .05, 2.12), .14, .03)], hatc, M)
    if hat == 'cap': blob([((0, .01, 1.76), (0, .02, 1.82), .125, .08), ((0, -.1, 1.74), (0, -.18, 1.73), .06, .04)], hatc, M)
def horse(p, face, c, h=1.8, mane='#6a5a72'):
    M = place(p, face, h)
    blob([((0, -.5, 1.15), (0, .5, 1.17), .27, .28), ((0, -.62, 1.25), (0, -1.02, 1.75), .19, .12), ((0, -1.03, 1.78), (0, -1.38, 1.5), .115, .07)]
         + [((s * .15, y, 1.0), (s * .16, y + .03, .5), .11, .06) for s in (-1, 1) for y in (-.52, .55)]
         + [((s * .16, y + .03, .5), (s * .16, y, .06), .055, .07) for s in (-1, 1) for y in (-.52, .55)]
         + [((s * .06, -1.0, 1.88), (s * .07, -.99, 2.0), .03, .015) for s in (-1, 1)], c, M)
    blob([((0, .76, 1.25), (0, .95, .6), .06, .08)], mane, M)
    blob([((0, -.52, 1.5), (0, -.88, 1.92), .05, .05)], mane, M)
def saddle(p, face, c, h=1.8): blob([((-.12, -.02, 1.3), (.12, -.02, 1.3), .22, .22)], c, place(p, face, h))
def agave(p, r=.4, c='#5fb9b4'):
    vs, fs = [], []
    for i in range(16):
        a = i * 2.4; el = rad(25 + 55 * (i / 16)); d = V((cos(a) * cos(el), sin(a) * cos(el), sin(el))); s = V((-sin(a), cos(a), 0)) * r * .1
        k = len(vs); vs += [p + s * .6, p - s * .6, p + d * r * .55 + s, p + d * r * .55 - s, p + d * r, p + d * r * .5 + V((0, 0, -.12 * r))]
        fs += [(k, k + 1, k + 3, k + 2), (k + 2, k + 3, k + 4), (k, k + 2, k + 5), (k + 1, k + 5, k + 3), (k + 2, k + 4, k + 5), (k + 3, k + 5, k + 4), (k, k + 5, k + 1)]
    finish(mesh(vs, fs), mat(c), .6, smooth=False)
def bush(p, r, c='#3f9d5b'): blob([(p + V((random.uniform(-r, r), random.uniform(-r, r), r * .3)),) * 2 + (r * .5, r * .5) for _ in range(7)], mat(c, crack=5), vox=.05, rough=.12)
STONE = mat('#f2dfe0', '#8fa6cf', crack=2.2, dots=4)
def stone(a, b, w, h, m=None, z=0, rough=.16):
    """A rough wall or block along a-b."""
    d = (b - a); L_ = d.length; M = Mx.Translation(V((a.x, a.y, z))) @ Mx.Rotation(math.atan2(d.y, d.x), 4, 'Z')
    finish(mesh([M @ v for v in box_v(0, L_, -w / 2, w / 2, -.1, h)], BF), m or STONE, vox=.07, rough=rough)

# --- the house
WALL = mat('#f8dfd2', '#a9b3d3', '#3f8fc4', crack=1.45, dots=3.2)
def joined(boxes):
    vs, fs = [], []
    for b in boxes: n = len(vs); vs += box_v(*b); fs += [tuple(n + i for i in f) for f in BF]
    return mesh(vs, fs)
house = bpy.data.objects.new('house', joined([(0, 3.6, 0, 4.55, -.2, 8.2)])); S.collection.objects.link(house)
def cut(o, b):
    c = bpy.data.objects.new('cut', joined([b])); S.collection.objects.link(c)
    m = o.modifiers.new('b', 'BOOLEAN'); m.operation = 'DIFFERENCE'; m.solver = 'EXACT'; m.object = c
    return c
rear = bpy.data.objects.new('rear', joined([(3.5, 8.1, .02, 4.5, -.2, 7.65)])); S.collection.objects.link(rear)
cs = [cut(house, b) for b in ((-1, 3.0, .4, 3.95, 4.65, 6.8), (-1, .75, -1, 1, 4.65, 6.8), (.4, 3.2, .4, 4.15, 7.2, 9),
      (-1, 1.9, 1.4, 3.2, .95, 2.95), (1.57, 2.9, -1, .75, .85, 3.2), (2.5, 4.5, 1.2, 2.2, 5.2, 6.2))]
cs += [cut(rear, b) for b in ((4.16, 5.75, -1, 1.1, -1, 3.2), (6.8, 7.35, -1, .45, 1.9, 3.2), (3.62, 4.5, -1, .6, 5, 6.6))]
dg = bpy.context.evaluated_depsgraph_get()
for o in (house, rear):
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); me.materials.clear()
    finish(me, WALL, vox=.08, rough=.13, name='wall', soft=1)
for o in cs + [house, rear]: bpy.data.objects.remove(o)
finish(joined([(.05, 1.6, 4.5, 5.3, -.2, 5.5)]), WALL, vox=.08, rough=.2)                      # buttress
WOOD, WOOD2 = '#b99a8f', '#8f7f92'
# loggia: lintel, diagonal beam, post, blinds, lamp
beam(V((-.18, -.25, 6.86)), V((-.12, 4.6, 6.8)), .1, WOOD); beam(V((-.15, -.2, 6.85)), V((1.1, -.16, 6.8)), .08, WOOD)
beam(V((-.05, .1, 6.8)), V((.62, .02, 5.35)), .13, '#d0a48e'); box((.02, .22, 3.6, 3.8, 4.6, 6.8), WOOD)
for i in range(9): box((-.02, .02, 2.2 + .02 * i, 3.55, 6.7 - i * .1, 6.74 - i * .1), '#d8c3bd', line=.6)
blob([((0, 0, 0), (0, 0, .16), .3, .06)], '#d9b37c', Mx.Translation((1.0, 1.5, 6.3))); beam(V((1, 1.5, 6.4)), V((1, 1.5, 6.9)), .012, WOOD2, line=.5)
def lp(x, y): return V((x, y, 3.75))
WEST = facing(-FW)
if not hero('woman', lp(.55, 2.35), WEST, 1.85): person(lp(.55, 2.35), WEST, 1.85, top='#35bcc4', robe='#35bcc4', hair='#f29bb0', skin='#fbe3d8', arms='front')
if not hero('boy', lp(.6, 3.15), WEST, 1.45): person(lp(.6, 3.15), WEST, 1.45, top='#e59a90', skin='#f2c0a4', hair='#d98f3e')
if not hero('violet', lp(.9, 1.35), WEST + 1, 1.65): person(lp(.9, 1.35), WEST + 1, 1.65, top='#b45fa8', robe='#b45fa8', hair='#5a4a8a')
for i in range(5): blob([(V((.15 + .07 * (i % 2), 4.62 + i * .1, 5.75)),) * 2 + (.09, .09)], '#f08f86', line=.6)
# terrace: poles, patchwork canopy, curtain, banners, rail
E0, E1, E2, E3 = V((-.7, -.7, 10.15)), V((5.1, -.6, 10.25)), V((5.0, 4.9, 10.0)), V((-.7, 5.3, 9.55))
rnd = random.Random(3)
sheet(E0, E1, E2, E3, 9, 8, lambda i, j: rnd.choice(['#fbeec2', '#fff6d8', '#f6dca0', '#e9b04a', '#fbeec2']), sag=.3, wave=.05)
for x, y in ((.2, .2), (3.4, .2), (.2, 2.3), (.2, 4.3), (3.4, 4.3), (4.6, .3)): beam(V((x, y, 7.4)), V((x, y, 10.1 - y * .1)), .07, WOOD2)
for a, c in ((E0, E1), (E3, E2), (E0, E3), (E1, E2), ((E0 + E3) / 2, (E1 + E2) / 2)): d = (c - a).normalized() * .3; beam(a - d - V((0, 0, .1)), c + d - V((0, 0, .1)), .06, WOOD2)
for k in range(5): beam(V((.1, 2.45 + k * .12, 9.75)), V((.1, 2.6 + k * .06, 8.2)), .07, '#9a94cf', .05)
for y in (3.3, 4.25):
    box((-.12, -.08, y, y + .85, 8.0, 9.45), '#f3e3c4')
    blob([((0, 0, 0), (0, 0, .001), .3, .3)], '#ffffff', Mx.Translation((-.14, y + .42, 8.8)) @ Mx.Diagonal((.06, 1, 1, 1)))
    blob([((0, 0, 0), (0, .001, 0), .2, .2)], '#2f7fae', Mx.Translation((-.16, y + .42, 8.68)) @ Mx.Diagonal((.06, 1.2, .5, 1)))
if not hero('terrace-man', V((1.0, 1.35, 7.15)), WEST, 1.85): person(V((1.0, 1.35, 7.15)), WEST, 1.85, top='#4cc4bd', arms='up')
for i in range(10): beam(V((3.65 + i * .15, .1, 7.6)), V((3.65 + i * .15, .1, 8.15)), .025, WOOD2, line=.6)
beam(V((3.55, .1, 8.15)), V((5.1, .1, 8.15)), .035, WOOD2)
for i, (x, h) in enumerate(((6.0, 1.5), (6.5, 1.8))):
    if not hero(('roof-hood', 'roof-hood2')[i], V((x, .7, 6.75)), 0, h): person(V((x, .7, 6.75)), 0, h, robe='#f0a62c', hat='cone', hatc='#f0a62c')
# long wall: lintels, shutters, bricks, bay window, curtain in the door
for x0, x1, z in ((1.4, 3.1, 3.22), (4.0, 5.95, 3.22), (6.7, 7.45, 3.22), (3.5, 4.65, 6.62)): box((x0, x1, -.14, .3, z, z + .13), WOOD)
for i in range(16): box((1.62, 2.1, .3, .36, .95 + i * .14, 1.05 + i * .14), '#cbb0a6', line=.5)
box((1.6, 2.85, .7, .74, .9, 3.2), '#4b4a78'); box((4.2, 5.7, 1.0, 1.05, 0, 3.2), '#4a6fa5'); box((3.65, 4.45, .5, .55, 5.05, 6.55), '#6a5f8a')
for i in range(5): beam(V((4.3 + i * .11, .55, 3.1)), V((4.25 + i * .07, .6, .1)), .075, ('#3d8fc0', '#4fb7c4')[i % 2], line=.6)
for x in (1.2, 1.6, 1.95, 2.4, 2.8, 4.2, 4.7, 5.3, 5.7):
    s = random.uniform(.11, .2); blob([((-.1, 0, 0), (.1, 0, 0), s, s * .9)], '#d9a48f', Mx.Translation((x, .02, 3.62 + random.uniform(-.08, .12))) @ Mx.Diagonal((1, .45, .8, 1)))
blob([((-.15, 0, 0), (.15, 0, 0), .2, .17)], '#e0ab95', Mx.Translation((1.9, .0, 4.35)) @ Mx.Diagonal((1, .4, .8, 1)))
box((7.35, 8.15, -.65, .1, 4.75, 5.4), '#f3cdb8'); box((7.42, 8.08, -.58, .1, 5.4, 6.75), '#544a78'); box((7.2, 8.3, -.95, .15, 6.8, 6.9), '#e9b04a')
for i in range(5): box((7.38 + i * .17, 7.43 + i * .17, -.66, -.6, 5.4, 6.8), WOOD, line=.6); box((7.36, 7.41, -.6 + i * .15, -.55 + i * .15, 5.4, 6.8), WOOD, line=.6)
beam(V((7.7, 0, 4.0)), V((7.7, -.55, 4.72)), .05, WOOD)
if not hero('khaki', V((4.75, -.15, 0)), facing(CAM - V((4.75, 0, 3.5))), 1.95): person(V((4.75, -.15, 0)), facing(CAM - V((4.75, 0, 3.5))), 1.95, top='#cdb891', legs='#efe0c0', skin='#c99474', hat='cap', hatc='#e5d6b0', arms='hips')
# garage with a car
box((8.05, 8.33, -.75, -.65, 0, 4.0), '#d8bfae')
for i in range(3): box((12.0 + i * .32, 12.28 + i * .32, -.75, -.65, 0, 3.8), '#d8bfae')
for i in range(15): box((8.05 + i * .32, 8.33 + i * .32, -.75, -.65, 3.1, 4.05 - i * .012), '#d8bfae')
box((8.1, 12.95, 3.9, 4, 0, 3.8), '#6d6a9c'); box((12.85, 12.95, -.7, 4, 0, 3.8), '#c9ab9c'); box((8.1, 8.2, .1, 4, 0, 3.8), '#8b80ab')
finish(mesh([V(p) for p in ((7.9, -1.3, 4.05), (13.4, -1.3, 3.85), (13.4, 4.2, 4.15), (7.9, 4.2, 4.35))], [(0, 1, 2, 3)]), mat('#c9a08c'), smooth=False, thick=.14)
for x in (8.4, 12): box((x - .1, x + .1, -.82, -.7, 0, 3.15), '#5b7fb8')
CAR = hero('car', V((10.35, 1.7, 0)), -pi / 2, 1.6)
if not CAR: blob([((9.6, .3, .75), (11.2, .3, .75), .5, .5), ((9.9, .4, 1.35), (10.9, .4, 1.35), .42, .42)], '#c9808a', vox=.06)
for x in () if CAR else (9.6, 11.4): blob([((x, -.2, .4), (x, -.05, .4), .36, .36)], '#3a3550'); blob([((x, -.22, .95), (x, -.22, 1.0), .11, .11)], '#e8413c')
bpy.ops.mesh.primitive_torus_add(location=(11.5, -.55, 2.4), rotation=(pi / 2, 0, 0), major_radius=.42, minor_radius=.1)
t = bpy.context.object; tm = t.data.copy(); tm.transform(t.matrix_world); bpy.data.objects.remove(t); tm.materials.clear(); finish(tm, mat('#cfc9dd'))
box((9.1, 10.6, .3, .7, 2.3, 2.38), WOOD); 
for i, c in enumerate(('#e8413c', '#48b0a8', '#f3e9d8', '#4f6fb0')): box((9.2 + i * .33, 9.45 + i * .33, .35, .6, 2.4, 2.75), c)

# --- the stall
T = G(440, 965); FACE = Mx.Translation(T) @ Mx.Rotation(math.atan2(RT.y, RT.x) + .15, 4, 'Z')
box((-1.05, 1.0, -.45, .55, .78, .92), '#cf9f82', FACE)
for x in (-.95, .9): 
    for y in (-.38, .45): box((x - .06, x + .06, y - .06, y + .06, 0, .8), WOOD, FACE)
for x, y, h in ((-.05, -.1, 1), (.36, -.18, .92)):
    K = FACE @ Mx.Translation((x, y, .92)) @ Mx.Scale(h, 4)
    box((-.15, .15, -.15, .15, 0, .22), '#f7a03c', K); box((-.12, .12, -.12, .12, .22, .52), '#ee5a34', K); box((-.16, .16, -.16, .16, .52, .57), '#fbe9d0', K); box((-.07, .07, -.07, .07, .57, .7), '#5a4a6a', K)
    blob([((0, 0, .7), (0, 0, .82), .09, .015)], '#ee5a34', K)
for i in range(16): blob([((0, 0, 0), (0, 0, .001), .075, .075)], '#c3cbdf', FACE @ Mx.Translation((.55 + (i % 4) * .11, -.35 + (i // 4) * .17, .97)), line=.6)
box((-.38, .38, -.3, .3, 0, .72), '#ecd3ae', Mx.Translation(G(530, 972)) @ Mx.Rotation(-.5, 4, 'Z'))
if not hero('seller', FACE @ V((.3, 1.05, .1)), WEST, 1.85): person(FACE @ V((.3, 1.05, .1)), WEST, 1.85, top='#2fae83', skin='#d99a72', arms='up')
def corner(px, py, d): return A(px, py, d)
W0, W1, W2, W3 = corner(268, 702, 15.6), corner(545, 708, 14.9), corner(600, 640, 17.0), corner(350, 645, 19.2)
sheet(W0, W1, W2, W3, 10, 6, lambda i, j: '#fff3e6' if j < 2 and i > 4 else '#aeb2cc', sag=.22, wave=.03)
hem(W0, W1, .066); hem(W3, W2, .066); hem(W0, W3); hem(W1, W2)
beam(W0 + V((.1, .1, -.05)), G(365, 900), .045, WOOD); beam(W1 + V((.05, .1, -.05)), G(575, 940) , .045, WOOD)
box((1.7, 1.75, 1.4, 3.2, .95, 2.95), '#4a3f6b')
for z in (1.5, 2.0, 2.5):
    box((1.3, 1.7, 1.4, 3.2, z, z + .05), WOOD)
    for i in range(8): blob([((1.4, 1.55 + i * .2, z + .13), (1.4, 1.55 + i * .2, z + .2), .07, .06)], ('#e2587a', '#48b0a8', '#f3e9d8', '#e9a03a')[(i + int(z * 2)) % 4], line=.5)
PINK = place(G(372, 985), 0, 2.15)
if not hero('pink', G(372, 985), 0, 2.15): blob([((0, 0, .27), (0, 0, 1.5), .27, .28), ((-.2, -.12, 1.15), (.25, -.2, 1.0), .1, .08)], mat('#f3ab98', '#c98fa8'), PINK, vox=.04)
if not CAST: blob([((0, 0, 1.72), (.05, 0, 1.95), .09, .05), ((.05, 0, 1.95), (.12, 0, 2.25), .045, .015)], '#e8d23c', PINK, vox=.02); blob([((-.05, -.24, 1.72), (-.16, -.28, 1.35), .04, .02)], '#63b64c', PINK)

# --- riders and the crowd on the left
RIGHT, LEFT = facing(RT), facing(-RT)
p = G(130, 915); hero('horseman', p, LEFT + .5, 1.75)
if not hero('horse', p, LEFT + .5, 1.8): horse(p, LEFT + .5, '#f6c3b8'); saddle(p, LEFT + .5, '#6f8a5f'); person(p + V((0, 0, .52)), LEFT + .5, 1.75, top='#e3c79a', legs='#8a8f5a', hat='wide', sit=True, skin='#b97f5c', arms='front')
if not hero('cowboy', G(72, 897), RIGHT + .3, 1.85): person(G(72, 897), RIGHT + .3, 1.85, top='#7b4a4a', robe='#7b4a4a', hat='wide', arms='front')
p = G(300, 850)
if not hero('horse2', p, LEFT + .9, 1.8): horse(p, LEFT + .9, '#4f8aa8', mane='#e8dccb'); saddle(p, LEFT + .9, '#d9a04a')
if not hero('horse3', G(255, 832), LEFT + 2.6, 1.9): horse(G(255, 832), LEFT + 2.6, '#f6f1f2', 1.9)
if not hero('purple', G(238, 935), RIGHT, 1.75): person(G(238, 935), RIGHT, 1.75, robe='#8a5fc0', hat='cone', hatc='#9db7dd', arms='front')
if not hero('hooded', G(205, 920), RIGHT + .7, 1.75): person(G(205, 920), RIGHT + .7, 1.75, top='#3f9f7c', legs='#8a7f3a', hat='cone', hatc='#a88a72', arms='front')
person(G(118, 880), 0, 1.7, top='#6f9fd0', legs='#5f7fb0')
for q in (G(205, 722), G(232, 715)): person(q, 0, 1.9, robe='#f0a7a4', hat='cone', hatc='#f0a7a4')
B = G(308, 922); blob([((0, 0, .06), (0, 0, .75), .24, .24)], '#d98f86', Mx.Translation(B)); blob([((0, 0, .3), (0, 0, .4), .25, .25)], '#f2c1b2', Mx.Translation(B), line=.5)
LB = G(103, 862); lm = mat('#fbd3b0', '#d9a08e', crack=1.5, dots=3)
stone(LB, LB - RT * 9, 4, 4.6, lm, rough=0); beam(LB + RT * .2 + V((0, 0, 4.6)), LB - RT * 9 + V((0, 0, 4.6)), .14, WOOD)
beam(G(128, 720), G(128, 720) + V((0, 0, 9.5)), .1, '#d9a48f', .06); beam(LB - RT * .6 + V((0, 0, 4)), LB - RT * .6 + V((0, 0, 6.7)), .07, WOOD)

# --- in front of the house
WHITE = mat('#ffffff', '#c4e6f2')
M = place(G(722, 1012), RIGHT - .2, 1.8)
if not hero('beast', G(722, 1012), RIGHT - .2, 1.8): blob([((0, -.32, .86), (0, .35, .84), .23, .24), ((0, -.42, .95), (0, -.78, 1.08), .19, .13), ((0, -.78, 1.08), (0, -1.0, .88), .12, .05)] + [((s * .12, y, .8), (s * .12, y + .04, .42), .13, .08) for s in (-1, 1) for y in (-.4, .42)]
     + [((s * .12, y + .04, .42), (s * .12, y, .06), .075, .065) for s in (-1, 1) for y in (-.4, .42)] + [((0, .55, .9), (0, .72, .45), .05, .035), ((0, .72, .45), (0, .92, .35), .035, .03)], WHITE, M, vox=.03, soft=5)
M = place(G(800, 1050), RIGHT, 1.7)
if not hero('beast-lying', G(800, 1050), RIGHT, 1.0): blob([((0, -.15, .2), (0, .3, .16), .19, .15), ((0, -.2, .25), (0, -.18, .62), .15, .09), ((0, -.18, .62), (0, -.27, .78), .09, .06), ((.1, -.2, .12), (.35, -.6, .05), .08, .04), ((-.1, -.2, .12), (-.35, -.5, .05), .08, .04), ((.08, .3, .1), (.3, .75, .05), .09, .04), ((-.08, .3, .1), (-.25, .8, .05), .09, .04)], WHITE, M, vox=.03, soft=5)
Q = Mx.Translation(G(925, 970)); blob([((0, 0, .1), (0, 0, .4), .17, .12)], '#79cf4e', Q); blob([((.12, 0, .4), (.25, 0, .3), .025, .025), ((.25, 0, .3), (.15, 0, .12), .025, .025)], '#4da23c', Q, vox=.015)
def runner(p, c, h):
    M = place(p, RIGHT, h); blob([((0, -.3, .45), (0, .3, .45), .12, .1), ((0, -.35, .5), (0, -.6, .6), .1, .06), ((0, .3, .5), (0, .75, .6), .04, .02)] + [((s * .06, -.3, .4), (s * .06, -.65, .15), .05, .03) for s in (-1, 1)] + [((s * .06, .3, .4), (s * .06, .65, .12), .06, .03) for s in (-1, 1)], c, M, vox=.03)
if not hero('runner', G(1000, 1025), RIGHT, .5): runner(G(1000, 1025), '#3f7fb5', 1.2)
if not hero('runner2', G(1085, 1035), RIGHT, .3): runner(G(1085, 1035), '#f59bb0', .75)
K = Mx.Translation(G(950, 903)) @ Mx.Rotation(math.atan2(RT.y, RT.x), 4, 'Z')
box((-.55, .55, -.35, .35, .25, .98), '#f6ecf4', K); box((-.57, .57, -.37, .37, .25, .36), '#3fa9b0', K, line=.6); box((-.16, .16, .1, .15, .98, 1.45), '#4f7f8a', K); box((-.11, .11, .08, .1, 1.04, 1.39), '#d8cbe8', K, line=.5)
box((-.35, .35, -.25, .25, 0, .42), '#dcb79a', Mx.Translation(G(803, 950)))
for i in range(4): beam(G(800 + i * 6, 940), V((3.45 + i * .12, -.05, 2.1)), .035, '#e9dccf', line=.6)
p = G(1025, 935); f = facing(FW) - .3
if not hero('traveller', p, f, 2.05): person(p, f, 2.05, robe='#ddd6bf', hat='wide', skin='#c99474', arms='down')
if not CAST: M = place(p, f, 2.05); box((-.2, .2, .14, .4, .98, 1.42), '#ef7f34', M); box((-.22, .22, .16, .36, 1.42, 1.56), '#e8413c', M); beam(M @ V((-.42, -.25, 0)), M @ V((-.3, -.05, .95)), .025, WOOD)
if not hero('redhead', G(1232, 850), facing(RT), 1.95): person(G(1232, 850), facing(RT), 1.95, top='#69c5e8', legs='#8f9fd0', arms='front')
if not hero('stripes', G(1262, 866), facing(FW), 1.95): person(G(1262, 866), facing(FW), 1.95, top='#f4b0b4', legs='#f0b79a', arms='front')
if not hero('bluebald', G(1345, 838), LEFT, 1.95): person(G(1345, 838), LEFT, 1.95, top='#3f8fc4', legs='#3fa9c0', arms='front', hair=None)
q = [A(x, y, 26.5) for x, y in ((1283, 775), (1290, 800), (1308, 800), (1316, 770), (1308, 735))]
low = min(v.z for v in q) - .12
if not hero('worm', V((sum(v.x for v in q) / 5, sum(v.y for v in q) / 5, low)), facing(FW), max(v.z for v in q) + .15 - low): blob([(q[i], q[i + 1], .11 + .02 * i, .13 + .02 * i) for i in range(4)], '#f2cf3e', vox=.05)

# --- ruins, plants, stones
a = G(1480, 918); stone(a, G(1560, 918), .8, 2.95)
bpy.ops.object.text_add(); t = bpy.context.object; t.data.body = '2'; t.data.size = 1.1; t.data.extrude = .02
tm = bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(t)
tm.transform(Mx.Translation(a + RT * .28 - FW * .5 + V((0, 0, 1.75))) @ Mx.Rotation(math.atan2(RT.y, RT.x), 4, 'Z') @ Mx.Rotation(pi / 2, 4, 'X')); tm.materials.clear(); finish(tm, mat('#8f8fb8'), .7, smooth=False)
stone(G(1195, 1030), G(1285, 1030), .6, 1.45); stone(G(1290, 1010), G(1342, 1010), .5, 1.65)
stone(G(1270, 1085), G(1510, 1060), .4, .75); stone(G(1515, 1062), G(1350, 1170), .4, .6, mat('#f3c3b8', '#c98fa0', crack=2.4, dots=4))
stone(G(1130, 778), G(1290, 770), .7, 1.1); stone(G(1340, 790), G(1468, 790), .7, 1.2); stone(G(1565, 820), G(1700, 850), .7, 1.4)
beam(G(1520, 1078), G(1520, 1078) + V((0, 0, 1.2)), .17, '#cf9f82', .16)
r = G(1326, 1078); top = r + V((0, 0, 1.45)); beam(r, top, .04, '#a9c08a', .025, line=.7)
for i in range(6):
    a = i * 1.05; e = top + V((cos(a) * .4, sin(a) * .4, .25 + .1 * (i % 2))); beam(top - V((0, 0, .1 * i)), e, .018, '#a9c08a', line=.6); blob([(e, e + V((.05, 0, .08)), .05, .03)], '#7fb56a', line=.5)
for i in range(11): q = G(1140 + (i % 6) * 28 + 10 * (i // 6), 1120 + 26 * (i // 6)); beam(q, q + V((0, 0, .3)), .05, '#e6dfee', .012, line=.6)
for x, y, s, c in ((1450, 1030, .4, '#5fb9b4'), (1250, 1066, .3, '#4fb0a8'), (865, 1120, .38, '#5fb9b4'), (1045, 1158, .4, '#5fb9b4'), (565, 1158, .3, '#5fb9b4'), (1300, 1095, .34, '#43a56f'), (1360, 1092, .34, '#43a56f'), (1500, 1125, .3, '#4fb0a8'), (1140, 835, .55, '#5fb9b4'), (1072, 890, .3, '#5fb9b4'), (1465, 915, .4, '#5fb9b4'), (1155, 700, 1.5, '#7cc5bb'), (1590, 735, 2, '#5fb9b4'), (500, 975, .16, '#5fb9b4')): agave(G(x, y), s, c)
bush(G(680, 1150), .42)
for i in range(130):
    x, y = random.uniform(-150, 1750), 690 + 460 * random.random() ** .8; q = G(x, y)
    if -1 < q.x < 13.5 and -1 < q.y < 6: continue
    s = random.uniform(.025, .08) * (1 + (q - CAM).length / 40); blob([(q, q + V((s, 0, 0)), s, s * .8)], random.choice(['#f7e6e6', '#e6b8b8', '#b9c0dc']), line=.7)
for i in range(60): q = G(random.uniform(1000, 1900) if i % 2 else random.uniform(-300, 330), random.uniform(676, 700)); agave(q, random.uniform(.7, 1.3), random.choice(['#7cc5bb', '#d99aa0', '#8fb5c0']))
# --- ground, hills, sky
if GLB: blob([((0, 0, 0), (0, 0, .001), 27, 27)], '#f4d8dc', Mx.Translation((2, 0, -.06)) @ Mx.Diagonal((1, 1, .003, 1)), line=0)
else:
    n = 96; g = finish(mesh([(cos(i * 2 * pi / n) * 420, sin(i * 2 * pi / n) * 420, 0) for i in range(n)], [tuple(range(n))]), mat('#f6dade', '#7f88bd', dots=2.4), 0, smooth=False, name='Ground')
    for i in range(70):
        a = i / 70 * 2 * pi; d = random.uniform(240, 300); c = V((cos(a) * d, sin(a) * d, 0))
        blob([((0, 0, 0), (0, 0, .01), 1, 1)], ('#8a86c4', '#c79ac0', '#6f7fbe')[i % 3], Mx.Translation(c) @ Mx.Rotation(a + pi / 2, 4, 'Z') @ Mx.Diagonal((random.uniform(20, 38), 9, random.uniform(2.2, 5), 1)), line=.6)
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=32, radius=500, matrix=Mx()); me = bpy.data.meshes.new('sky'); bm.to_mesh(me); bm.free()
    sm = bpy.data.materials.new('sky'); sm.use_nodes = True; N, L = sm.node_tree.nodes, sm.node_tree.links
    ge = N.new('ShaderNodeNewGeometry'); sp = N.new('ShaderNodeSeparateXYZ'); L.new(ge.outputs['Position'], sp.inputs[0]); mr = N.new('ShaderNodeMapRange'); mr.inputs[2].default_value = 260; L.new(sp.outputs[2], mr.inputs[0])
    cr = N.new('ShaderNodeValToRGB'); L.new(mr.outputs[0], cr.inputs[0]); cr.color_ramp.elements[0].color = lin('#c9f1f1'); cr.color_ramp.elements[1].color = lin('#5fcdea'); el = cr.color_ramp.elements.new(.35); el.color = lin('#8fe3ef')
    em = N.new('ShaderNodeEmission'); L.new(cr.outputs[0], em.inputs[0]); L.new(em.outputs[0], N['Material Output'].inputs[0]); me.materials.append(sm); me.shade_smooth()
    sky = bpy.data.objects.new('Sky', me); S.collection.objects.link(sky); sky.visible_shadow = False
    CL = mat('#ffffff', '#f1ecfa')
    def cloud(px, py, d, balls): 
        o = blob([(A(px + x, py + y, d),) * 2 + (r * d / F, r * d / F) for x, y, r in balls], CL, vox=.8 * d / 150, soft=3, line=.8); o.visible_shadow = False
    cloud(1490, 520, 150, [(-60, 10, 42), (-20, -30, 60), (10, -75, 48), (45, -20, 70), (95, -45, 55), (120, 10, 60), (60, 30, 45), (-95, 40, 26), (-140, 52, 18), (170, 20, 60), (0, 30, 40), (220, 40, 45)])
    cloud(-500, 500, 170, [(0, 0, 60), (60, -30, 70), (130, 0, 60), (190, 20, 35)]); cloud(2300, 480, 170, [(0, 0, 70), (70, -50, 80), (150, 0, 70), (-70, 20, 40)])
    for x, y, w, h in ((1430, 590, 200, 7), (1400, 632, 210, 6), (1110, 612, 55, 7), (2050, 600, 230, 8)):
        o = blob([((0, 0, 0), (0, 0, .01), 1, 1)], mat('#f3d3e6', '#e3bfe0'), Mx.Translation(A(x, y, 160)) @ Mx.Rotation(math.atan2(RT.y, RT.x), 4, 'Z') @ Mx.Diagonal((w * 160 / F, 3, h * 160 / F, 1)), line=.6); o.visible_shadow = False
# --- the white bird with a rider, and the kite
bird = bpy.data.objects.new('bird', None); S.collection.objects.link(bird); bird.location = A(1085, 262, 25); bird.rotation_euler.z = facing(-RT * .62 - FW * .78)
blob([((0, -1.0, 0), (0, .3, .05), .55, .5), ((0, .3, .05), (0, 1.2, .1), .48, .2), ((0, -1.1, .05), (0, -1.65, .1), .42, .22), ((0, 1.2, .1), (-.35, 2.4, .15), .18, .1), ((0, 1.2, .1), (.35, 2.4, .15), .18, .1)], WHITE, vox=.07, soft=6, parent=bird)
for s in (-1, 1):
    w = bpy.data.objects.new('wing', None); S.collection.objects.link(w); w.parent = bird; w.location = (s * .35, -.3, .3)
    vs, fs, n = [], [], 12
    for i in range(9):
        u = i / 8; c = V((s * 3.3 * u, .55 * u * u * 2 - .25 * sin(u * pi), .75 * sin(u * 1.9))); ch = .75 * (1 - u ** 2.2) + .05
        for k in range(n): a = k * 2 * pi / n; vs.append(c + V((0, cos(a) * ch, sin(a) * (.13 * (1 - u) + .03))))
    for i in range(8): fs += [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for k in range(n)]
    o = finish(mesh(vs, fs + [tuple(range(n)), tuple(range(8 * n, 9 * n))]), WHITE, 0, parent=w); h = o.modifiers.new('ink', 'SOLIDIFY'); h.thickness = .033; h.offset = 1; h.use_flip_normals = True; h.use_rim = False; h.material_offset = 1
    for f in range(1, 242, 8): w.rotation_euler.y = -s * (.08 + .26 * sin((f - 1) / 48 * 2 * pi)); w.keyframe_insert('rotation_euler', frame=f)
rest = set(S.objects); person(V((0, -.3, -.2)), 0, 1.7, top='#a07a5a', legs='#7a6a5a', hat='cone', hatc='#e6d9c2', sit=True, arms='front', skin='#c99474')
for o in set(S.objects) - rest: o.parent = bird
for f in range(1, 242, 8): bird.location.z = A(1085, 262, 25).z + .15 * sin((f - 1) / 48 * 2 * pi - 1); bird.keyframe_insert('location', index=2, frame=f)
k = A(311, 465, 21); blob([(k, k + V((0, 0, .02)), .24, .22)], '#e8879a'); blob([(k + V((0, 0, .2)), k + V((0, 0, .42)), .1, .03)], '#b45fa8'); blob([(k - V((0, 0, .2)), k - V((0, 0, .38)), .1, .03)], '#b45fa8')
beam(k, A(200, 565, 21), .02, '#8f7f92', line=.6); beam(k + V((0, 0, -.08)), A(214, 562, 21), .02, '#8f7f92', line=.6)

# --- light and camera
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); S.collection.objects.link(sun); sun.data.energy = 4; sun.data.angle = 0
sun.rotation_euler = (-RT + .15 * FW + V((0, 0, -.85))).to_track_quat('-Z', 'Y').to_euler()
pivot = bpy.data.objects.new('orbit', None); S.collection.objects.link(pivot); pivot.location = (3, .5, 0)
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); S.collection.objects.link(cam); S.camera = cam
cam.parent = pivot; cam.data.sensor_width = 36; cam.data.lens = F / 1600 * 36; cam.data.shift_y = (HOR - 579.5) / 1600; cam.data.clip_end = 1500
base = CAM - V(pivot.location); q0 = FW.to_track_quat('-Z', 'Y').to_euler()
for f in range(1, 241, 3):
    u = max(0, min(1, (f - 16) / 218)); u = u * u * (3 - 2 * u)
    pivot.rotation_euler.z = rad(46) * u; pivot.keyframe_insert('rotation_euler', index=2, frame=f)
    cam.location = base + V((0, 0, 2.6 * u)); cam.keyframe_insert('location', frame=f)
    cam.rotation_euler = (q0.x - rad(6) * u, q0.y, q0.z); cam.keyframe_insert('rotation_euler', frame=f)
if GLB:  # apply the shape modifiers (remesh drops UV maps); the ink hull stays a modifier
    todo = [o for o in S.objects if o.type == 'MESH' and any(m.name != 'ink' for m in o.modifiers)]
    for o in todo:
        for m in o.modifiers:
            if m.name == 'ink': m.show_viewport = False
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    new = [(o, bpy.data.meshes.new_from_object(o.evaluated_get(dg))) for o in todo]
    for o, me in new:
        for m in list(o.modifiers):
            if m.name != 'ink': o.modifiers.remove(m)
            else: m.show_viewport = True
        o.data = me
    for o in list(S.objects):
        if o.type != 'MESH': continue
        if not o.parent and min((V((v.co.x - 2, v.co.y, 0)).length for v in o.data.vertices), default=0) > 25: bpy.data.objects.remove(o); continue
        h = o.modifiers.get('ink'); m = o.data.materials[0]
        # cracked surfaces get baked: their hull must be a separate object, or it bakes black over the colour
        if h and m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].is_linked:
            t = h.thickness; o.modifiers.remove(h); me = o.data.copy(); ns = [v.normal.copy() for v in me.vertices]
            for v, nv in zip(me.vertices, ns): v.co += nv * t
            me.flip_normals(); me.materials.clear(); me.materials.append(INKM)
            me.polygons.foreach_set('material_index', [0] * len(me.polygons))
            k = bpy.data.objects.new('hull', me); S.collection.objects.link(k); k.matrix_world = o.matrix_world
            o.data.materials.pop(index=1)
result({'objects': len(S.objects), 'spots': SPOTS})
