# Desert house after a comic spread. ARGS: {glb: true} builds plain materials for the 3D viewer.
import bpy, bmesh, math, random
from math import sin, cos, pi, radians as rad
from mathutils import Vector as V, Matrix as Mx, noise
GLB = bool(ARGS.get('glb')) if isinstance(ARGS, dict) else False
random.seed(4)
CAST = bool(ARGS.get('cast')) if isinstance(ARGS, dict) else False   # leave out the figures replaced by Meshy models, report their places
SPOTS = []
MOVED = {'redhead': (14.3, -1.9, 0, 0.05), 'stripes': (13.4, -3.35, 0, 1.95), 'bluebald': (15.6, -3.2, 0, -1.78), 'worm': (14.45, -2.95, 0, 0.3)}   # the trio stands closer than in the picture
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
      (-1, 1.9, 1.4, 3.2, .95, 2.95), (1.57, 2.9, -1, .75, .85, 3.2), (.5, 3.0, .4, 3.95, 3.75, 6.8), (2.9, 4.5, 1.2, 2.2, 3.6, 5.95), (3.0, 3.8, 1.7, 2.7, 7.6, 9))]
cs += [cut(rear, b) for b in ((3.9, 7.7, .5, 4.1, -1, 7.3), (5.6, 7.7, 3.1, 4.1, 7, 9), (3.3, 4.0, 1.2, 2.2, 3.6, 5.95), (3.3, 3.8, 1.7, 2.7, 7.6, 9), (5.4, 6.5, -1, .6, 4.9, 6.4), (4.16, 5.75, -1, .7, -1, 3.2), (6.8, 7.35, -1, .6, 1.9, 3.2), (3.62, 4.5, -1, .6, 5, 6.6))]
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
def lp(x, y): return V((x + .4, y, 3.75))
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
box((1.6, 2.85, .7, .74, .9, 3.2), '#4b4a78')
for i in range(5): beam(V((4.24 + i * .05, .3 + .06 * (i % 2), 3.1)), V((4.22 + i * .03, .32 + .06 * (i % 2), .12)), .05, ('#3d8fc0', '#4fb7c4')[i % 2], line=.6)
for x in (1.2, 1.6, 1.95, 2.4, 2.8, 4.2, 4.7, 5.3, 5.7):
    s = random.uniform(.11, .2); blob([((-.1, 0, 0), (.1, 0, 0), s, s * .9)], '#d9a48f', Mx.Translation((x, .02, 3.62 + random.uniform(-.08, .12))) @ Mx.Diagonal((1, .45, .8, 1)))
blob([((-.15, 0, 0), (.15, 0, 0), .2, .17)], '#e0ab95', Mx.Translation((1.9, .0, 4.35)) @ Mx.Diagonal((1, .4, .8, 1)))
box((7.35, 8.15, -.65, .1, 4.75, 5.4), '#f3cdb8'); box((7.42, 8.08, -.58, .1, 5.4, 6.75), '#544a78'); box((7.2, 8.3, -.95, .15, 6.8, 6.9), '#e9b04a')
for i in range(5): box((7.38 + i * .17, 7.43 + i * .17, -.66, -.6, 5.4, 6.8), WOOD, line=.6); box((7.36, 7.41, -.6 + i * .15, -.55 + i * .15, 5.4, 6.8), WOOD, line=.6)
beam(V((7.7, 0, 4.0)), V((7.7, -.55, 4.72)), .05, WOOD)
if not hero('khaki', V((3.85, -.55, 0)), facing(CAM - V((3.85, 0, 3.5))), 1.95): person(V((3.85, -.55, 0)), facing(CAM - V((3.85, 0, 3.5))), 1.95, top='#cdb891', legs='#efe0c0', skin='#c99474', hat='cap', hatc='#e5d6b0', arms='hips')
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

# --- details of the house: masonry, windows, loggia, roof, garage, goods. Own random, so the desert around stays the same
DR = random.Random(11)
def many(bs, c, M=Mx(), line=.6):
    me = joined(bs); me.transform(M); return finish(me, mat(c), line, smooth=False)
def lathe(p, prof, c, line=.6, n=14, M=None):
    """A pot, jar, plate: prof is a list of (radius, height)."""
    vs = [V((cos(k * 2 * pi / n) * r, sin(k * 2 * pi / n) * r, z)) for r, z in prof for k in range(n)]
    fs = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(len(prof) - 1) for k in range(n)]
    me = mesh(vs, fs + [tuple(range(n))[::-1], tuple(range((len(prof) - 1) * n, len(prof) * n))])
    me.transform(Mx.Translation(p) @ (M or Mx())); return finish(me, mat(c), line, smooth=False)
def sign(text, M, size, c):
    bpy.ops.object.text_add(); t = bpy.context.object; t.data.body = text; t.data.size = size; t.data.extrude = .006; t.data.align_x = 'CENTER'; t.data.resolution_u = 2
    me = bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(t)
    me.transform(M @ Mx.Rotation(pi / 2, 4, 'X')); me.materials.clear(); finish(me, mat(c), 0, smooth=False)
def masonry(o, u, n, w, h, holes, count, seed):
    """Flat stones on a wall: o its corner, u along, n outwards; holes are (u0, u1, z0, z1) to keep free. Edge stones first, then groups."""
    r = random.Random(seed); put, by = [], {}
    def free(a, z, sw, sh):
        if a - sw < .02 or a + sw > w - .02 or z - sh < .05 or z + sh > h: return False
        if any(a + sw > p and a - sw < q and z + sh > s and z - sh < t for p, q, s, t in holes): return False
        return all(abs(a - p) > sw + q + .03 or abs(z - s) > sh + t + .03 for p, s, q, t in put)
    spots = [(r.uniform(0, w), r.uniform(0, h)) for _ in range(9)]
    for i in range(count * 9):
        if len(put) >= count: break
        if i < 60: sw = r.uniform(.17, .3); a = sw + .03 if i % 2 else w - sw - .03; z = r.uniform(.1, h)
        else: s = r.choice(spots); a, z, sw = r.gauss(s[0], .8), r.gauss(s[1], .6), r.uniform(.09, .27)
        sh = min(sw * r.uniform(.5, .85), .17)
        if not free(a, z, sw, sh): continue
        put.append((a, z, sw, sh)); vs, k = by.setdefault(r.choice(('#f1d2c1', '#fbe9de', '#e8c2b0', '#f1d2c1', '#d9ad9f')), ([], []))
        m = 9; b = len(vs); q = [(math.copysign(abs(cos(j * 2 * pi / m)) ** .6, cos(j * 2 * pi / m)) * r.uniform(.86, 1), math.copysign(abs(sin(j * 2 * pi / m)) ** .6, sin(j * 2 * pi / m)) * r.uniform(.86, 1)) for j in range(m)]
        for d, e in ((-.08, 1), (.07, 1), (.1, .8)): vs += [o + u * (a + x * sw * e) + V((0, 0, z + y * sh * e)) + n * d for x, y in q]
        for t in (0, 1): k += [(b + t * m + j, b + t * m + (j + 1) % m, b + (t + 1) * m + (j + 1) % m, b + (t + 1) * m + j) for j in range(m)]
        k += [tuple(b + 2 * m + j for j in range(m)), tuple(b + j for j in range(m))[::-1]]
    for c, (vs, k) in by.items(): finish(mesh(vs, k), mat(c), .6, smooth=False)
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
masonry(V((0, 0, 0)), X, -Y, 3.55, 8.0, [(1.35, 3.15, .7, 3.95), (0, .85, 4.5, 7.05), (1.6, 2.2, 4.1, 4.6)], 62, 1)
masonry(V((3.6, .02, 0)), X, -Y, 4.45, 7.5, [(.4, 2.4, 0, 3.95), (3.05, 3.9, 1.7, 3.45), (-.2, 1.15, 4.8, 6.85), (3.5, 4.5, 3.9, 7), (-.3, .4, 0, 2.3), (1.65, 3.05, 4.7, 6.65)], 66, 2)
masonry(V((0, 4.55, 0)), -Y, -X, 4.5, 8.0, [(1.25, 3.25, .8, 3.1), (.5, 4.6, 4.5, 7.1)], 60, 3)
masonry(V((8.1, 4.5, 0)), -X, Y, 4.5, 7.5, [(1.1, 2.6, .8, 3.0), (2.4, 3.7, 4.6, 6.5), (.4, 1.4, 4.6, 6.5)], 66, 4)
masonry(V((3.5, 4.55, 0)), -X, Y, 1.85, 8.0, [], 26, 5)
# windows in the back wall: dark pane, frame, sill, open louvred shutters
def louvre(x0, x1, y0, y1, z0, z1, c, edge):
    many([(x0, x1, y0, y1, z0 + i * .1, z0 + i * .1 + .06) for i in range(int((z1 - z0) / .1))], c, line=.45)
    many([(x0 - .02, x1 + .02, y0 - .01, y1 + .01, z, z + .07) for z in (z0 - .05, z1)], edge)
for x0, x1, z0, z1, c in ((5.6, 6.8, 1.0, 2.75, '#6fb3c4'), (4.6, 5.5, 4.85, 6.3, '#6fb3c4'), (6.85, 7.5, 4.85, 6.3, '#d98f7f')):
    box((x0, x1, 4.4, 4.6, z0, z1), '#4b4a78'); many([(x0 - .08, x1 + .08, 4.5, 4.72, z1, z1 + .14), (x0 - .1, x1 + .1, 4.5, 4.78, z0 - .12, z0)], WOOD, line=.8)
    many([((x0 + x1) / 2 - .025, (x0 + x1) / 2 + .025, 4.58, 4.64, z0, z1), (x0, x1, 4.58, 4.64, (z0 + z1) / 2, (z0 + z1) / 2 + .05)], '#f3e3d2')
    for a, b in ((x0 - .52, x0 - .08), (x1 + .08, x1 + .52)): louvre(a, b, 4.62, 4.68, z0, z1 - .05, c, '#e7f0ee')
# the big ground window: frame, sill, shelves with books behind the slats, shutters outside
many([(1.55, 1.62, .1, .2, .9, 3.2), (2.85, 2.92, .1, .2, .9, 3.2), (2.15, 2.21, .24, .32, .9, 3.2)], WOOD2); box((1.42, 3.05, -.2, .25, .78, .88), '#e8c2b0', line=.8)
many([(2.2, 2.88, .45, .7, z, z + .04) for z in (1.3, 1.85, 2.4)], WOOD)
for i in range(21): x = 2.24 + (i % 7) * .09; z = (1.34, 1.89, 2.44)[i // 7]; box((x, x + .07, .48, .66, z, z + DR.uniform(.22, .36)), DR.choice(('#e2587a', '#48b0a8', '#f3e9d8', '#e9a03a', '#7f79c9')), line=.4)
lathe(V((2.5, -.02, .88)), [(.09, 0), (.13, .1), (.1, .2)], '#d9775f'); agave(V((2.5, -.02, 1.08)), .24, '#4fb07a')
# upstairs window: lattice; the small window: frame and sill
beams = []
for i in range(5): beams += [((3.68 + i * .17, .42, 5.1), (min(3.68 + i * .17 + .7, 4.45), .42, 5.1 + (min(3.68 + i * .17 + .7, 4.45) - 3.68 - i * .17) * 1.8), .016, .016), ((4.42 - i * .17, .42, 5.1), (max(4.42 - i * .17 - .7, 3.68), .42, 5.1 + (4.42 - i * .17 - max(4.42 - i * .17 - .7, 3.68)) * 1.8), .016, .016)]
for a, b, r1, r2 in beams: beam(V(a), V(b), r1, '#d0896f', line=.3)
many([(3.5, 4.62, -.16, .12, 4.88, 5.0), (3.6, 3.68, .3, .42, 5, 6.62), (4.44, 4.52, .3, .42, 5, 6.62)], WOOD); many([(6.68, 7.47, -.16, .1, 1.8, 1.9)], WOOD); many([(7.05, 7.1, .24, .3, 1.9, 3.2), (6.8, 7.36, .24, .3, 2.5, 2.55)], '#f3e3d2')
many([(5.3, 6.6, -.16, .12, 6.4, 6.53), (5.3, 6.6, -.16, .12, 4.78, 4.9), (5.4, 5.48, .1, .2, 4.9, 6.4), (6.42, 6.5, .1, .2, 4.9, 6.4), (5.92, 5.98, .12, .18, 4.9, 6.4)], WOOD, line=.8)
# bay window: cornice, braces, diamond, lattice
many([(7.28, 8.22, -.72, .1, 4.68, 4.78), (7.28, 8.22, -.72, .1, 5.36, 5.46), (7.28, 8.22, -.74, .1, 6.7, 6.8)], WOOD, line=.8)
finish(mesh([V((7.75 + a, y, 5.07 + b)) for y in (-.70, -.64) for a, b in ((-.16, 0), (0, -.2), (.16, 0), (0, .2))], [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]), mat('#8fb9b0'), .6, smooth=False)
for x in (7.42, 8.08): beam(V((x, -.62, 6.35)), V((x, -.92, 6.78)), .025, WOOD, line=.6)
many([(7.24 + i * .13, 7.33 + i * .13, -.98, .12, 6.9, 6.95) for i in range(8)], '#f0bd5f', line=.45)
# door: frame, threshold, step
many([(4.1, 4.2, -.1, .16, 0, 3.2), (5.7, 5.8, -.1, .16, 0, 3.2)], '#7fa6c9'); box((4.05, 5.85, -.4, .3, -.05, .07), '#e2bfb0'); box((4.3, 5.4, -.95, -.38, 0, .025), '#a764a8', line=.5); many([(4.38, 5.32, -.9 + i * .16, -.84 + i * .16, .02, .032) for i in range(4)], '#f0bd5f', line=0)
lathe(V((7.45, -.35, 0)), [(.14, 0), (.24, .22), (.2, .42), (.1, .52), (.13, .6)], '#d9775f', .8); lathe(V((7.8, -.25, 0)), [(.1, 0), (.16, .14), (.13, .28), (.08, .34)], '#7fb9b4', .7)
beam(V((3.9, -.02, 2.75)), V((3.9, -.34, 2.85)), .02, WOOD2, line=.5); lathe(V((3.9, -.34, 2.45)), [(.05, 0), (.1, .06), (.1, .24), (.03, .36)], '#f0bd5f')
# loggia: mirror, picture, coats, flowers, plates, jars, cushions on the ledge, blind cords
many([(2.9, 3.02, 2.75, 3.25, 5.2, 5.95)], '#e8879a', line=.8); box((2.87, 2.92, 2.83, 3.17, 5.28, 5.87), '#f7d9e2', line=.4); box((2.92, 3.02, .62, .86, 6.2, 6.5), '#fff3e6', line=.5)
for i, c in enumerate(('#5f6fc0', '#b45fa8', '#6f9f6a')): y = 1.05 - i * .2; blob([((2.88, y, 5.95), (2.84, y, 5.1), .06, .13)], c, line=.6)
for y in (3.35, 3.7): lathe(V((.35, y, 4.66)), [(.12, 0), (.17, .12), (.14, .24)], '#d9a48f')
for i in range(9): a = i * 2.4; p = V((.35, 3.35 + .35 * (i % 2), 4.9)); e = p + V((cos(a) * .17, sin(a) * .17, .28 + .05 * (i % 3))); beam(p, e, .012, '#5fa05a', line=.3); blob([(e, e + V((0, 0, .02)), .06, .06)], ('#f08f86', '#f7c66a', '#f29bb0')[i % 3], line=.5)
for y, c in ((1.75, '#e9a03a'), (2.0, '#48b0a8'), (2.85, '#e2587a')): lathe(V((.3, y, 4.66)), [(.07, 0), (.11, .08), (.12, .1)], c, .5)
for y in (2.35, 2.9, 3.4): beam(V((-.06, y, 6.7)), V((-.06, y, 5.85)), .01, WOOD2, line=.3)
many([(-.1, .04, .5 + i * .42, .82 + i * .42, 6.92, 7.06) for i in range(9)], '#c79f90', line=.6)
# terrace: carpet, low table, cushions, tea, jars, rope on the poles, ladder down to the rear roof
box((1.4, 2.9, 1.7, 3.6, 7.2, 7.23), '#b4506a', line=.5); many([(1.4, 2.9, y, y + .1, 7.22, 7.24) for y in (1.8, 2.2, 3.0, 3.4)], '#f0bd5f', line=0)
lathe(V((2.1, 2.65, 7.23)), [(.12, 0), (.12, .3), (.42, .32), (.42, .38)], '#c98f6a'); lathe(V((2.1, 2.65, 7.61)), [(.06, 0), (.1, .08), (.03, .18)], '#48b0a8', .5); lathe(V((2.35, 2.55, 7.61)), [(.035, 0), (.045, .07)], '#fff3e6', .4)
for x, y, c in ((1.55, 2.2, '#e9a03a'), (2.7, 2.9, '#7f79c9'), (2.0, 3.35, '#48b0a8')): blob([((x - .1, y, 7.32), (x + .1, y, 7.32), .13, .13)], c, line=.6)
for x, y, s in ((.75, 3.75, 1), (1.1, 3.9, .7), (2.95, .7, .9)): lathe(V((x, y, 7.2)), [(.12 * s, 0), (.22 * s, .22 * s), (.18 * s, .48 * s), (.09 * s, .58 * s), (.12 * s, .66 * s)], '#d9775f')
for x, y in ((.2, .2), (3.4, .2), (.2, 2.3), (.2, 4.3), (3.4, 4.3), (4.6, .3)): z = 9.88 - y * .1; blob([((x, y, z), (x, y, z + .13), .095, .095)], '#e6d3b5', line=.5)
# rear roof: water tank, hatch, pots, washing line, aerial
lathe(V((4.6, 3.6, 7.55)), [(.55, 0), (.55, .95), (.45, 1.1), (.12, 1.16)], '#8fb9c9', .8, 18); many([(4.1, 5.1, 3.1, 4.1, 7.5, 7.62)], WOOD); lathe(V((4.6, 3.6, 7.95)), [(.565, 0), (.565, .06)], '#5f8fa8', .3, 18)
L0, L1 = V((4.4, 1.7, 9.1)), V((7.7, 1.9, 9.1))
for q in (L0, L1): beam(V((q.x, q.y, 7.5)), q + Z * .1, .04, WOOD2, line=.7)
beam(L0, L1, .009, WOOD2, line=.3)
for i, c in enumerate(('#fff6d8', '#e8879a', '#8fdcec', '#f0bd5f', '#b7a6dc')):
    a = L0.lerp(L1, .1 + i * .17); b = L0.lerp(L1, .1 + i * .17 + .13); h = .55 + .2 * (i % 3); s = Y * .05 * (1 if i % 2 else -1)
    finish(mesh([a, b, b - Z * h + s, a - Z * h - s], [(0, 1, 2, 3)]), mat(c), .4, smooth=False, thick=.02)
beam(V((7.9, 4.3, 7.5)), V((7.9, 4.3, 10.2)), .025, '#8f7f92', line=.6)
for i in range(4): beam(V((7.55 + i * .06, 4.3, 9.4 + i * .22)), V((8.25 - i * .06, 4.3, 9.4 + i * .22)), .014, '#8f7f92', line=.4)
for x, y, c in ((4.0, .5, '#d9775f'), (5.0, .45, '#7fb9b4')): lathe(V((x, y, 7.55)), [(.13, 0), (.2, .24), (.17, .34)], c); agave(V((x, y, 7.88)), .34, '#4fb07a')
# garage: wall tops under the roof, planks, rafters, shelves, bench, tools, cabinet, lamp
finish(mesh([V(p) for p in ((8.1, 3.9, 3.7), (12.95, 3.9, 3.7), (12.95, 4.0, 3.7), (8.1, 4.0, 3.7), (8.1, 3.9, 4.27), (12.95, 3.9, 4.09), (12.95, 4.0, 4.09), (8.1, 4.0, 4.27))], BF), mat('#6d6a9c'), 0, smooth=False)
finish(mesh([V(p) for p in ((12.85, -.7, 3.7), (12.95, -.7, 3.7), (12.95, 4.0, 3.7), (12.85, 4.0, 3.7), (12.85, -.7, 3.82), (12.95, -.7, 3.82), (12.95, 4.0, 4.09), (12.85, 4.0, 4.09))], BF), mat('#c9ab9c'), 0, smooth=False)
many([(12.95, 13.0, -.72 + i * .39, -.36 + i * .39, 0, 3.78 + i * .02) for i in range(12)], '#d8bfae'); many([(8.12 + i * .4, 8.49 + i * .4, 4.0, 4.05, 0, 4.12 - i * .012) for i in range(12)], '#d8bfae')
many([(8.35 + i * .85, 8.5 + i * .85, -1.2, -.6, 3.78 - i * .03, 3.93 - i * .03) for i in range(6)], WOOD2, line=.7); many([(8.4, 12.1, -.84, -.62, 3.12, 3.27)], '#5b7fb8')
many([(8.0 + i * .55, 8.02 + i * .55, -1.32, 4.2, 4.12 - i * .02, 4.16 - i * .02) for i in range(0)] or [(12.96, 13.06, -.76, -.6, 0, 3.75)], WOOD)
many([(8.35, 12.3, 3.5, 3.9, z, z + .06) for z in (1.75, 2.35, 2.95)] + [(x, x + .06, 3.5, 3.9, 0, 3.4) for x in (8.35, 10.3, 12.24)], WOOD)
x = 8.5; row = 0
while row < 3:
    w = DR.uniform(.16, .34); h = DR.uniform(.2, .42); z = (1.81, 2.41, 3.01)[row]; c = DR.choice(('#e8413c', '#48b0a8', '#f3e9d8', '#e9a03a', '#8fdcec', '#b7a6dc', '#79cf4e'))
    if DR.random() < .5: lathe(V((x + w / 2, 3.7, z)), [(w * .45, 0), (w * .45, h * .75), (w * .2, h * .85), (w * .2, h)], c, .5, 10)
    else: box((x, x + w, 3.55, 3.85, z, z + h), c, line=.5)
    x += w + DR.uniform(.05, .16)
    if x > 11.95: x = 8.5; row += 1
many([(8.22, 8.95, .2, 2.7, .86, .95)] + [(a, a + .08, b, b + .08, 0, .86) for a in (8.25, 8.84) for b in (.25, 2.57)], WOOD, line=.8); many([(8.24, 8.9, .3, 2.6, .3, .36)], WOOD)
many([(8.35, 8.75, .5, .95, .95, 1.32)], '#cfc9dd'); lathe(V((8.76, .72, 1.14)), [(.12, 0), (.1, .03)], '#e8413c', .4, 12, Mx.Rotation(pi / 2, 4, 'Y')); beam(V((8.5, .55, 1.32)), V((8.45, .3, 1.8)), .01, '#8f7f92', line=.3)
many([(8.4, 8.8, 1.5, 1.95, .95, 1.17)], '#e8413c', line=.7); many([(8.56, 8.64, 1.55, 1.9, 1.17, 1.24)], '#3a3550'); lathe(V((8.6, 2.3, .95)), [(.1, 0), (.1, .22), (.03, .3), (.03, .36)], '#79cf4e', .5)
box((8.2, 8.24, .3, 2.7, 1.55, 3.0), '#e9d3a8')
for y, kind in ((.55, 'hammer'), (.95, 'wrench'), (1.35, 'saw'), (1.9, 'hammer'), (2.3, 'wrench')):
    beam(V((8.28, y, 1.85)), V((8.28, y, 2.5)), .025, {'hammer': '#c98f6a', 'wrench': '#b9c0dc', 'saw': '#c98f6a'}[kind], line=.5)
    if kind == 'hammer': box((8.24, 8.34, y - .14, y + .14, 2.48, 2.6), '#6a6f8f', line=.5)
    elif kind == 'wrench': many([(8.25, 8.31, y - .09, y - .03, 2.48, 2.65), (8.25, 8.31, y + .03, y + .09, 2.48, 2.65), (8.25, 8.31, y - .09, y + .09, 2.44, 2.52)], '#b9c0dc', line=.5)
    else: box((8.26, 8.3, y - .05, y + .16, 2.0, 2.85), '#cfd6ea', line=.5)
box((12.15, 12.84, .1, 1.5, 0, 1.25), '#4f7fc4', line=.8); many([(12.1, 12.16, .18 + j * .68, .74 + j * .68, .12 + i * .38, .42 + i * .38) for i in range(3) for j in range(2)], '#7fb0e0', line=.5); many([(12.07, 12.11, .4 + j * .68, .52 + j * .68, .25 + i * .38, .29 + i * .38) for i in range(3) for j in range(2)], '#f0bd5f', line=.3)
lathe(V((12.5, .5, 1.25)), [(.13, 0), (.13, .3), (.05, .36)], '#e8413c', .5); lathe(V((12.5, 1.05, 1.25)), [(.1, 0), (.12, .24)], '#8fdcec', .5)
def tyre(x, y, z, M=Mx()): lathe(V((x, y, z)), [(.2, 0), (.38, 0), (.42, .06), (.42, .18), (.38, .24), (.2, .24), (.2, .02)], '#4a4564', .7, 16, M)
for i in range(3): tyre(12.4, 2.5 + .05 * (i % 2), .25 * i)
tyre(13.12, 1.2, .43, Mx.Rotation(rad(82), 4, 'Y')); beam(V((11.5, -.55, 2.82)), V((11.5, -.55, 3.2)), .015, '#e6d3b5', line=.4)
beam(V((10.2, .6, 4.0)), V((10.2, .6, 3.5)), .012, '#3a3550', line=.3); lathe(V((10.2, .6, 3.3)), [(.28, 0), (.1, .16), (.05, .22)], '#79b48f', .6); blob([((10.2, .6, 3.3), (10.2, .6, 3.27), .07, .07)], '#fff6d8', line=.4)
for q in (V((13.35, 2.2, 0)), V((13.35, 2.75, 0))): beam(q, V((13.03, q.y, 3.5)), .035, '#e9b04a', line=.6)
for i in range(9): z = .35 + i * .35; beam(V((13.35 - .32 * z / 3.5, 2.2, z)), V((13.35 - .32 * z / 3.5, 2.75, z)), .024, '#e9b04a', line=.5)
lathe(V((13.4, .1, 0)), [(.28, 0), (.3, .3), (.28, .32), (.3, .6), (.28, .85)], '#d9775f', .8, 16)
# goods of the stall: bowls, fruit, jugs, lamps, rolled carpets, open carton, sign
def onto(x, y, z=.92): return FACE @ V((x, y, z))
lathe(onto(-.78, -.18), [(.1, 0), (.2, .12), (.19, .12)], '#48b0a8', .5)
for i in range(7): a = i * 1.05; blob([(onto(-.78 + (cos(a) * .1 if i else 0), -.18 + (sin(a) * .1 if i else 0), 1.09 if i else 1.16),) * 2 + (.062, .062)], '#f7a03c', line=.4)
lathe(onto(-.42, .22), [(.08, 0), (.13, .14), (.05, .28), (.08, .34)], '#7f79c9', .5); lathe(onto(-.8, .3), [(.07, 0), (.12, .1), (.04, .24), (.07, .3)], '#e2587a', .5); lathe(onto(.75, .38), [(.08, 0), (.08, .2), (.02, .3)], '#79cf4e', .5)
for i in range(5): blob([(onto(-.6 + i * .1, .0 + .05 * (i % 2), .96),) * 2 + (.04, .04)], ('#e8413c', '#79cf4e')[i % 2], line=.35)
for i, c in enumerate(('#b4506a', '#5f6fc0', '#e9a03a', '#48b0a8')): beam(onto(-.75 + (i % 2) * .1, -.25 + i * .19, .13), onto(.7, -.25 + i * .19, .13), .1, c, line=.6); lathe(onto(.72, -.25 + i * .19, .13), [(.06, 0), (.06, .02)], '#fff3e6', .3, 10, FACE.to_3x3().to_4x4() @ Mx.Rotation(pi / 2, 4, 'Y'))
many([(-.98, .93, -.47, -.45, .6, .78)], '#e2587a', FACE); many([(-.95 + i * .24, -.85 + i * .24, -.485, -.465, .63, .74) for i in range(8)], '#f0bd5f', FACE, line=.3)
CM = Mx.Translation(G(530, 972)) @ Mx.Rotation(-.5, 4, 'Z')
for s in (-1, 1): box((-.38, .38, 0, .25, 0, .02), '#ecd3ae', CM @ Mx.Translation((0, s * .3, .72)) @ Mx.Rotation(s * rad(35), 4, 'X') @ Mx.Rotation(0 if s > 0 else pi, 4, 'Z'), line=.6)
for i in range(8): blob([(CM @ V((-.26 + (i % 4) * .17, -.13 + (i // 4) * .24, .74)),) * 2 + (.09, .09)], '#e79a6a', line=.45)
sign('FRAGILE', CM @ Mx.Translation((0, -.305, .3)), .15, '#d9573c')
for i in range(6):
    p = W0.lerp(W1, .08 + i * .165) - Z * (.08 + .03 * (i % 2)); beam(p, p - Z * .16, .008, '#3a3550', line=.2)
    lathe(p - Z * .4, [(.03, 0), (.1, .08), (.1, .16), (.03, .24)], ('#f7a03c', '#e2587a', '#8fdcec')[i % 3], .5, 10)
SM = Mx.Translation((-.1, 3.72, 2.0)) @ Mx.Rotation(-pi / 2, 4, 'Z')
box((-.42, .42, -.03, .05, -.32, .32), '#5b5f86', SM, line=.8); sign('TEA', SM @ Mx.Translation((0, -.035, .04)), .24, '#f7c66a'); sign('& LAMPS', SM @ Mx.Translation((0, -.035, -.19)), .16, '#fff3e6')
for z, y in ((2.35, .55), (1.75, .9), (1.2, .5)): lathe(V((-.08, y, z)), [(.24, 0), (.24, .03), (.15, .05)], ('#e9a03a', '#48b0a8', '#e2587a')[int(z * 2) % 3], .6, 16, Mx.Rotation(-pi / 2, 4, 'Y')); lathe(V((-.135, y, z)), [(.09, 0), (.05, .02)], '#fff3e6', .4, 12, Mx.Rotation(-pi / 2, 4, 'Y'))
# buttress: a plant and a hose of rope; the back: bench, woodpile, barrel
lathe(V((.8, 4.95, 5.45)), [(.2, 0), (.3, .24), (.26, .34)], '#d9775f'); agave(V((.8, 4.95, 5.78)), .5, '#4fb07a')
many([(2.2, 4.1, 4.75, 5.2, .42, .5), (2.3, 2.42, 4.8, 5.15, 0, .42), (3.88, 4.0, 4.8, 5.15, 0, .42)], WOOD, line=.8)
for r_ in range(4):
    for i in range(7 - r_): p = V((6.0 + i * .22 + r_ * .11, 4.85, .12 + r_ * .19)); beam(p, p + Y * .7, .1, ('#c98f6a', '#b9866a')[(i + r_) % 2], line=.5)
lathe(V((4.7, 5.0, 0)), [(.27, 0), (.33, .4), (.27, .85)], '#c98f6a', .8, 16); many([(4.35, 5.05, 4.98, 5.02, .85, .9)], WOOD2)

# --- inside: two rooms, stairs to the roof, a passage to the loggia. The game knows the same numbers (ROOMS in game.js)
box((3.85, 7.75, .45, 4.15, -.1, .04), '#cf9f82', line=0); many([(3.85, 7.75, .5 + i * .3, .515 + i * .3, .04, .046) for i in range(12)], '#8f6a66', line=0)
box((3.85, 7.75, .45, 3.1, 3.46, 3.6), '#c98f6a', line=.6); many([(3.85, 4.5, 3.1, 4.15, 3.46, 3.6), (7.5, 7.75, 3.1, 4.15, 3.46, 3.6)], '#c98f6a', line=.6)
many([(3.9 + i * .3, 3.915 + i * .3, .45, 3.1, 3.6, 3.606) for i in range(13)], '#8f6a66', line=0); many([(4.2 + i * .8, 4.32 + i * .8, .45, 3.1, 3.3, 3.46) for i in range(5)], WOOD2, line=.6)
for x0, dx, z0, dz, n in ((4.5, .25, .0, 3.6 / 13, 12), (4.5, .24, 3.6, 4.05 / 14, 13)):
    many([(x0 + i * dx, x0 + (i + 1) * dx + .03, 3.14, 4.12, z0 + (i + 1) * dz - .07, z0 + (i + 1) * dz) for i in range(n)], '#d9a98c', line=.6)
    many([(x0 + (i + .85) * dx, x0 + (i + .95) * dx, 3.2, 4.12, z0 + i * dz, z0 + (i + 1) * dz - .07) for i in range(n)], '#b9866a', line=0)
    for y in (3.17, 4.07): beam(V((x0, y, z0 + .02)), V((x0 + n * dx, y, z0 + n * dz - .06)), .06, WOOD2, line=.6)
for x in (5.3, 6.1, 6.9): beam(V((x, 3.08, 3.6)), V((x, 3.08, 4.5)), .03, WOOD2, line=.6)
beam(V((5.2, 3.08, 4.5)), V((7.0, 3.08, 4.5)), .035, WOOD2, line=.6)
for x in (5.65, 6.4, 7.1): beam(V((x, 3.03, 7.6)), V((x, 3.03, 8.5)), .03, '#e9b04a', line=.6)
beam(V((5.6, 3.03, 8.5)), V((7.15, 3.03, 8.5)), .035, '#e9b04a', line=.6); box((2.85, 3.22, 1.72, 2.68, 7.15, 7.43), '#e8c2b0', line=.8)
# ground floor: the trader's counter, skulls, jars, rug, lamp, barrels under the stairs
box((6.4, 6.85, .95, 2.35, .04, .95), '#b9866a', line=.8); box((6.34, 6.91, .89, 2.41, .95, 1.02), '#e0b08c', line=.8); many([(6.37, 6.4, 1.02 + i * .34, 1.28 + i * .34, .2, .82) for i in range(4)], '#48b0a8', line=.5)
for i, y in enumerate((1.12, 1.5, 1.95)): blob([((6.62, y, 1.15), (6.58, y, 1.17), .1, .095), ((6.53, y, 1.08), (6.53, y, 1.07), .055, .05)], '#fff3e6', line=.5, vox=.02); many([(6.47, 6.5, y - .055 + k * .07, y - .015 + k * .07, 1.14, 1.19) for k in (0, 1)], '#3a3550', line=0)
lathe(V((6.65, 2.2, 1.02)), [(.07, 0), (.11, .08), (.04, .2)], '#48b0a8', .5)
many([(7.42, 7.72, .75, 2.9, z, z + .05) for z in (1.0, 1.55, 2.1, 2.65)], WOOD, line=.6)
for z in (1.05, 1.6, 2.15):
    for i in range(8): lathe(V((7.56, .88 + i * .26, z)), [(.08, 0), (.1, .14), (.05, .26), (.06, .32)], DR.choice(('#e2587a', '#48b0a8', '#e9a03a', '#7f79c9', '#fff3e6')), .45, 9)
box((4.35, 5.9, 1.2, 2.6, .045, .06), '#b4506a', line=.5); many([(4.35, 5.9, y, y + .08, .06, .065) for y in (1.3, 1.6, 2.1, 2.42)], '#f0bd5f', line=0)
beam(V((5.5, 1.9, 3.4)), V((5.5, 1.9, 2.85)), .012, '#3a3550', line=.3); lathe(V((5.5, 1.9, 2.5)), [(.1, 0), (.17, .1), (.17, .28), (.06, .38)], '#f0bd5f', .6)
for x, c in ((6.45, '#c98f6a'), (7.1, '#b9866a')): lathe(V((x, 3.6, .04)), [(.24, 0), (.29, .4), (.24, .8)], c, .7, 14)
box((3.9, 3.99, 1.0, 2.6, 1.0, 2.6), '#5f6fc0', line=.6); many([(3.985, 4.0, 1.12 + i * .3, 1.3 + i * .3, 1.15, 2.45) for i in range(5)], '#f0bd5f', line=0)
box((5.85, 6.35, .55, .9, .04, .5), '#e8879a', line=.7)
# upstairs: bed, table, bookshelf, rug, pictures, lamp
box((5.55, 7.3, .52, .6, 3.6, 3.75), WOOD, line=.5); box((4.75, 6.3, .52, 1.12, 3.6, 4.0), WOOD, line=.8); box((4.77, 6.28, .54, 1.14, 4.0, 4.14), '#fff3e6', line=.7); box((5.2, 6.3, .53, 1.16, 4.1, 4.17), '#7f79c9', line=.6); blob([((4.95, .72, 4.2), (4.95, .98, 4.2), .1, .1)], '#f29bb0', line=.6)
box((4.7, 5.9, 1.55, 2.6, 3.605, 3.62), '#48b0a8', line=.5); many([(4.7, 5.9, y, y + .08, 3.62, 3.625) for y in (1.65, 2.42)], '#fff3e6', line=0)
many([(7.42, 7.72, 1.45, 2.05, z, z + .05) for z in (3.62, 4.15, 4.68, 5.2)] + [(7.42, 7.72, y, y + .05, 3.6, 5.25) for y in (1.4, 2.05)], WOOD, line=.6)
for i in range(18): y = 1.5 + (i % 6) * .09; z = (3.67, 4.2, 4.73)[i // 6]; box((7.45, 7.68, y, y + .07, z, z + DR.uniform(.26, .4)), DR.choice(('#e2587a', '#48b0a8', '#f3e9d8', '#e9a03a', '#7f79c9')), line=.4)
for y, z, c in ((.85, 5.6, '#e9a03a'), (2.65, 5.7, '#8fdcec')): box((3.88, 3.97, y - .25, y + .25, z - .3, z + .3), WOOD, line=.6); box((3.97, 3.985, y - .18, y + .18, z - .23, z + .23), c, line=.4)
beam(V((5.6, 1.9, 7.3)), V((5.6, 1.9, 6.5)), .012, '#3a3550', line=.3); lathe(V((5.6, 1.9, 6.25)), [(.3, 0), (.12, .2), (.05, .26)], '#e8879a', .6)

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
if not CAST: person(G(118, 880), 0, 1.7, top='#6f9fd0', legs='#5f7fb0')
for q in () if CAST else (G(205, 722), G(232, 715)): person(q, 0, 1.9, robe='#f0a7a4', hat='cone', hatc='#f0a7a4')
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

# --- the second sheet of heroes: only in the game
if CAST:
    for n, p, a, h in (('karmel', (7.15, 1.65, .04), -pi / 2, 1.95), ('azaelle', (6.7, 1.3, 3.6), -pi / 2, 1.85), ('wergan', (7.15, .8, 3.6), -pi / 2, 1.95),
        ('charmaine', (7.5, -3.1, 0), -.5, 2.35), ('domyo', (6.75, -3.5, 0), -.2, 1.25), ('xing', (9.4, -4.7, 0), .9, 1.95), ('joansson', (10.6, -4.9, 0), -1.0, 1.9),
        ('arzak', (7.4, .9, 7.65), .1, 2.3), ('kimorg', (-4.4, 4.4, 0), .8, 2.3), ('egland', (-4.9, -.9, 0), .2, 1.95), ('ettom', tuple(G(118, 880)), .3, 2.05), ('ark', (1.6, -8.6, 0), -.5, 2.3)): SPOTS.append([n, *(round(v, 3) for v in p), round(a, 3), h])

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
if not CAST:   # in the game a robot parrot flies instead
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
