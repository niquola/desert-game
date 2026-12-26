# rider-moves.glb -> rider-game.glb: the cape gets its own 3 bones, the mesh is lighter, plus poses "ride" and "idle"
import bpy, numpy as np
from mathutils import Vector as V, Matrix as Mx
D=__import__('os').environ.get('MODELS_DIR', __import__('os').getcwd()+'/models/')
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=D+'rider-moves.glb')
S=bpy.context.scene; S.render.fps=30
o=[o for o in S.objects if o.type=='MESH' and len(o.data.polygons)>1000][0]; arm=[a for a in S.objects if a.type=='ARMATURE'][0]
for x in list(S.objects):
    if x not in (o,arm): bpy.data.objects.remove(x)
me=o.data; N=len(me.vertices)
img=[n for n in me.materials[0].node_tree.nodes if n.type=='BSDF_PRINCIPLED'][0].inputs['Base Color'].links[0].from_node.image
w,h=img.size; px=np.array(img.pixels[:]).reshape(h,w,4)
buf=np.zeros(len(me.loops)*2,dtype=np.float32); me.uv_layers[0].data.foreach_get('uv',buf); uv=buf.reshape(-1,2)
li=np.zeros(len(me.loops),dtype=np.int32); me.loops.foreach_get('vertex_index',li)
c=px[(np.clip(uv[:,1],0,.9999)*h).astype(int),(np.clip(uv[:,0],0,.9999)*w).astype(int),:3]
blue=(c[:,2]>c[:,0]+.1)&(c[:,2]>.3)
P=np.array([o.matrix_world@v.co for v in me.vertices])
_,key=np.unique(np.round(P,5),axis=0,return_inverse=True); key=key.ravel(); K=key.max()+1     # weld seams for the vote
a=np.zeros(K); b=np.zeros(K); np.add.at(a,key[li],blue); np.add.at(b,key[li],1); val=(a/np.maximum(b,1)>.5).astype(float)
pos=np.zeros((K,3)); pos[key]=P
hand={g.index for g in o.vertex_groups if 'Hand' in g.name or 'ForeArm' in g.name}
bad=np.zeros(K,bool)
for v in me.vertices:
    if sum(e.weight for e in v.groups if e.group in hand)>.6 and P[v.index][1]<.05: bad[key[v.index]]=True
val[bad|((pos[:,1]<.03)&(pos[:,2]<1.3))]=0
E=np.array([e.vertices for e in me.edges]); E=key[E]
for _ in range(6):                                              # neighbours vote: no lonely torn points
    s=val.copy()*1.5; n=np.full(K,1.5); np.add.at(s,E[:,0],val[E[:,1]]); np.add.at(s,E[:,1],val[E[:,0]]); np.add.at(n,E[:,0],1); np.add.at(n,E[:,1],1); val=(s/n>.5).astype(float)
cape=val[key]>.5
# bones
bpy.context.view_layer.objects.active=arm; bpy.ops.object.mode_set(mode='EDIT'); I=arm.matrix_world.inverted(); eb=arm.data.edit_bones
Z=[1.36,1.08,.8,.52]; par='mixamorig:Spine2'
for i in range(3):
    e=eb.new(f'cape{i+1}'); e.head=I@V((0,.1+.02*i,Z[i])); e.tail=I@V((0,.12+.02*i,Z[i+1])); e.parent=eb[par]; par=e.name
bpy.ops.object.mode_set(mode='OBJECT')
st=lambda a,b,x: (lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
z=P[:,2]; k1=1-st(1.26,1.42,z); k2=1-st(.96,1.2,z); k3=1-st(.68,.92,z)
W={'mixamorig:Spine2':1-k1,'cape1':k1*(1-k2),'cape2':k1*k2*(1-k3),'cape3':k1*k2*k3}
ids=[int(i) for i in np.nonzero(cape)[0]]
for g in o.vertex_groups: g.remove(ids)
for n,a in W.items():
    g=o.vertex_groups.get(n) or o.vertex_groups.new(name=n)
    for i in ids:
        if a[i]>.001: g.add([i],float(a[i]),'REPLACE')
bpy.context.view_layer.objects.active=o; m=o.modifiers.new('d','DECIMATE'); m.ratio=30000/len(me.polygons)
while o.modifiers[0]!=m: bpy.ops.object.modifier_move_up(modifier='d')
bpy.ops.object.modifier_apply(modifier='d')
# poses
if not arm.animation_data: arm.animation_data_create()
ad=arm.animation_data
for t in list(ad.nla_tracks): ad.nla_tracks.remove(t)
for x in bpy.data.actions: x.use_fake_user=True
R3=arm.matrix_world.to_3x3().inverted(); pb=arm.pose.bones; m_='mixamorig:'
def aim(b,child,d):
    bpy.context.view_layer.update(); p=pb[b]; q=(pb[child].head-p.head).rotation_difference(R3@V(d)); h=p.head.copy()
    p.matrix=Mx.Translation(h)@q.to_matrix().to_4x4()@Mx.Translation(-h)@p.matrix; bpy.context.view_layer.update()
def pose(name,f):
    ad.action=None
    for p in pb: p.matrix_basis.identity()
    f(); act=bpy.data.actions.new(name); act.use_fake_user=True; ad.action=act
    for fr in (0,30):
        for p in pb:
            p.rotation_mode='QUATERNION'; p.keyframe_insert('rotation_quaternion',frame=fr); p.keyframe_insert('location',frame=fr)
def ride():
    for s,k in ((1,'Left'),(-1,'Right')):
        aim(m_+k+'UpLeg',m_+k+'Leg',(s*.85,-.45,-.28)); aim(m_+k+'Leg',m_+k+'Foot',(s*.12,.12,-1)); aim(m_+k+'Foot',m_+k+'ToeBase',(s*.25,-1,-.3))
        aim(m_+k+'Arm',m_+k+'ForeArm',(s*.3,-.45,-.85)); aim(m_+k+'ForeArm',m_+k+'Hand',(-s*.25,-.95,-.1))
def idle():
    for s,k in ((1,'Left'),(-1,'Right')): aim(m_+k+'Arm',m_+k+'ForeArm',(s*.3,.03,-1)); aim(m_+k+'ForeArm',m_+k+'Hand',(s*.12,-.2,-1))
pose('ride',ride); pose('idle',idle)
bpy.ops.export_scene.gltf(filepath=D+'rider-game.glb',export_format='GLB',export_image_format='JPEG',export_animation_mode='ACTIONS')
result({'cape':len(ids),'faces':len(o.data.polygons),'actions':[[a.name,list(a.frame_range)] for a in bpy.data.actions]})
