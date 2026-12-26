# models/<name>.glb -> models/lite/<name>.glb: fewer triangles, 512 px colour texture, feet at zero, height 1 (animals too). ARGS: {names, faces}
import bpy, os
from mathutils import Vector as V, Matrix as Mx
D=__import__('os').environ.get('MODELS_DIR', __import__('os').getcwd()+'/models/'); os.makedirs(D+'lite',exist_ok=True); out={}
for n in ARGS['names']:
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=D+n+'.glb'); S=bpy.context.scene
    ms=[o for o in S.objects if o.type=='MESH']
    for o in ms: M=o.matrix_world.copy(); o.parent=None; o.data.transform(M); o.matrix_world.identity()
    for o in list(S.objects):
        if o not in ms: bpy.data.objects.remove(o)
    for o in ms: o.select_set(True)
    o=ms[0]; bpy.context.view_layer.objects.active=o
    if len(ms)>1: bpy.ops.object.join()
    m=o.modifiers.new('d','DECIMATE'); m.ratio=ARGS['faces']/len(o.data.polygons); bpy.ops.object.modifier_apply(modifier='d')
    P=[v.co for v in o.data.vertices]; lo=V([min(p[k] for p in P) for k in range(3)]); hi=V([max(p[k] for p in P) for k in range(3)])
    s=1/(hi.z-lo.z); o.data.transform(Mx.Scale(s,4)@Mx.Translation((-(lo.x+hi.x)/2,-(lo.y+hi.y)/2,-lo.z))); o.name=n
    for i in bpy.data.images:
        if i.size[0]>512: i.scale(512,512)
    bpy.ops.export_scene.gltf(filepath=D+'lite/'+n+'.glb',export_format='GLB',export_image_format='JPEG',export_animations=False)
    out[n]=[len(o.data.polygons),os.path.getsize(D+'lite/'+n+'.glb')]
result(out)
