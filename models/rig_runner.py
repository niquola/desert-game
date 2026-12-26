# lite/runner.glb -> crowd/runner.glb: a galloping skeleton. Rest pose is the full stretch. Front is -Y, height 1, length 3.6.
import bpy, bmesh
from mathutils import Vector as V
from mathutils.kdtree import KDTree
D=__import__('os').environ.get('MODELS_DIR', __import__('os').getcwd()+'/models/')
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=D+'lite/runner.glb')
S=bpy.context.scene; o=[o for o in S.objects if o.type=='MESH'][0]; M=o.matrix_world.copy(); o.parent=None; o.data.transform(M); o.matrix_world.identity()
for x in list(S.objects):
    if x is not o: bpy.data.objects.remove(x)
P=[v.co.copy() for v in o.data.vertices]
def paw(s,front):       # the far end of a leg
    q=sorted((p for p in P if p.x*s>.03 and p.z<.45 and (p.y<-1.3 if front else p.y>1.3)),key=lambda p:p.y if front else -p.y)[:25]
    return sum(q,V())/len(q)
arm=bpy.data.objects.new('DogRig',bpy.data.armatures.new('DogRig')); S.collection.objects.link(arm)
bpy.context.view_layer.objects.active=arm; bpy.ops.object.mode_set(mode='EDIT')
def bone(n,a,b,p=None):
    e=arm.data.edit_bones.new(n); e.head=a; e.tail=b
    if p: e.parent=arm.data.edit_bones[p]
bone('body',(0,.15,.72),(0,-.1,.72)); bone('chest',(0,-.1,.72),(0,-.8,.68),'body'); bone('neck',(0,-.85,.75),(0,-1.2,.83),'chest'); bone('head',(0,-1.2,.83),(0,-1.7,.78),'neck')
bone('hips',(0,.15,.72),(0,.7,.75),'body'); bone('tail',(0,.75,.82),(0,1.2,.78),'hips'); bone('tip',(0,1.2,.78),(0,1.75,.8),'tail')
info={}
for s,k in ((1,'L'),(-1,'R')):
    f,h=paw(s,True),paw(s,False); info[k]=[[round(c,2) for c in f],[round(c,2) for c in h]]
    a=V((s*.13,-.75,.55)); e=V((s*.14,-1.02,.3+f.z*.3)); bone('fore'+k,a,e,'chest'); bone('foreLow'+k,e,f,'fore'+k); bone('foreEnd'+k,f,f+V((0,-.08,0)),'foreLow'+k)
    a=V((s*.13,.6,.62)); e=V((s*.15,1.25,.18+h.z*.7)); bone('hind'+k,a,e,'hips'); bone('hindLow'+k,e,h,'hind'+k); bone('hindEnd'+k,h,h+V((0,.08,0)),'hindLow'+k)
for e in arm.data.edit_bones:
    if 'End' in e.name: e.use_deform=False
bpy.ops.object.mode_set(mode='OBJECT')
w=o.copy(); w.data=o.data.copy(); S.collection.objects.link(w); bpy.ops.object.select_all(action='DESELECT'); w.select_set(True); bpy.context.view_layer.objects.active=w
m=w.modifiers.new('r','REMESH'); m.mode='VOXEL'; m.voxel_size=.018; bpy.ops.object.modifier_apply(modifier='r')
bm=bmesh.new(); bm.from_mesh(w.data); left=set(bm.verts); parts=[]
while left:
    st=[left.pop()]; part=list(st)
    while st:
        for e in st.pop().link_edges:
            for v in e.verts:
                if v in left: left.remove(v); st.append(v); part.append(v)
    parts.append(part)
parts.sort(key=len); bmesh.ops.delete(bm,geom=[v for p in parts[:-1] for v in p],context='VERTS'); bm.to_mesh(w.data); bm.free()
arm.select_set(True); bpy.context.view_layer.objects.active=arm; bpy.ops.object.parent_set(type='ARMATURE_AUTO')
names=[g.name for g in w.vertex_groups]; good=[v for v in w.data.vertices if sum(g.weight for g in v.groups)>.2]
kd=KDTree(len(good))
for i,v in enumerate(good): kd.insert(v.co,i)
kd.balance()
for x in names: o.vertex_groups.new(name=x)
for v in o.data.vertices:
    _,i,_=kd.find(v.co); t=sum(g.weight for g in good[i].groups)
    for g in good[i].groups:
        if g.weight/t>.01: o.vertex_groups[names[g.group]].add([v.index],g.weight/t,'REPLACE')
info['unweighted']=len(w.data.vertices)-len(good); bpy.data.objects.remove(w)
o.parent=arm; o.modifiers.new('a','ARMATURE').object=arm; o.name='DogMesh'
bpy.ops.export_scene.gltf(filepath=D+'crowd/runner.glb',export_format='GLB',export_image_format='JPEG',export_animations=False)
result(info)
