# bird.glb (Meshy) -> bird-rig.glb: lighter mesh, white beak tip, bones: body, neck, wing1-3 on each side. Front is -Y.
import bpy, numpy as np
from mathutils import Vector as V
D=__import__('os').environ.get('MODELS_DIR', __import__('os').getcwd()+'/models/')
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=D+'bird.glb')
S=bpy.context.scene; o=[o for o in S.objects if o.type=='MESH'][0]
mw=o.matrix_world.copy(); o.parent=None; o.data.transform(mw); o.matrix_world.identity()
for x in list(S.objects):
    if x is not o: bpy.data.objects.remove(x)
bpy.context.view_layer.objects.active=o; o.select_set(True)
m=o.modifiers.new('d','DECIMATE'); m.ratio=24000/len(o.data.polygons); bpy.ops.object.modifier_apply(modifier='d')
me=o.data; uv=me.uv_layers[0].data
white=next(uv[l].uv.copy() for p in me.polygons for l in p.loop_indices if -.5<p.center.y<-.46)
for p in me.polygons:
    if min(me.vertices[i].co.y for i in p.vertices)<-.57:
        for l in p.loop_indices: uv[l].uv=white
arm=bpy.data.objects.new('BirdRig',bpy.data.armatures.new('BirdRig')); S.collection.objects.link(arm)
bpy.context.view_layer.objects.active=arm; bpy.ops.object.mode_set(mode='EDIT')
def bone(n,a,b,parent=None):
    e=arm.data.edit_bones.new(n); e.head=a; e.tail=b
    if parent: e.parent=arm.data.edit_bones[parent]
bone('body',(0,.3,0),(0,0,0)); bone('neck',(0,-.14,.06),(0,-.4,.07),'body')
for s,k in ((1,'L'),(-1,'R')):
    X=[(.12,.15,.06),(.4,.05,.115),(.68,.05,.108),(.95,.08,.097)]; X=[(s*x,y,z) for x,y,z in X]
    bone('wing1'+k,X[0],X[1],'body'); bone('wing2'+k,X[1],X[2],'wing1'+k); bone('wing3'+k,X[2],X[3],'wing2'+k)
bpy.ops.object.mode_set(mode='OBJECT')
st=lambda a,b,x: (lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
P=np.array([v.co for v in me.vertices]); x=np.abs(P[:,0]); W={}
w=st(.115,.21,x)*st(-.03,.05,P[:,2]+np.maximum(0,x-.15)*5); w2=st(.32,.48,x); w3=st(.6,.76,x)
n=st(.1,.26,-P[:,1])*st(-.02,.05,P[:,2])*(1-w)
for s,k in ((1,'L'),(-1,'R')):
    q=(P[:,0]*s>0); W['wing1'+k]=q*w*(1-w2); W['wing2'+k]=q*w*w2*(1-w3); W['wing3'+k]=q*w*w3
W['neck']=n; W['body']=1-w-n
for k,a in W.items():
    g=o.vertex_groups.new(name=k)
    for i in np.nonzero(a>.001)[0]: g.add([int(i)],float(a[i]),'REPLACE')
o.parent=arm; o.modifiers.new('a','ARMATURE').object=arm; o.name='BirdMesh'
for i in bpy.data.images:
    if i.size[0]>1024: i.scale(1024,1024)
bpy.ops.export_scene.gltf(filepath=D+'bird-rig.glb',export_format='GLB',export_image_format='JPEG',export_animations=False)
# check: wings up / down
from math import radians as R
for pb in arm.pose.bones: pb.rotation_mode='XYZ'
def flap(f,a):
    for s,k in ((1,'L'),(-1,'R')):
        for b,c in (('wing1',1),('wing2',.7),('wing3',.5)):
            pb=arm.pose.bones[b+k]; M=arm.data.bones[b+k].matrix_local.to_3x3(); from mathutils import Matrix
            pb.rotation_euler=(M.inverted()@Matrix.Rotation(-s*R(a)*c,3,'Y')@M).to_euler(); pb.keyframe_insert('rotation_euler',frame=f)
flap(1,35); flap(2,-28)
result({'faces':len(me.polygons)})
