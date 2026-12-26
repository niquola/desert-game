# models/lite/<name>.glb -> models/crowd/<name>.glb: simple skeleton (hips spine head, arms, legs) and a rest pose with arms down.
# Heights are fractions of the figure: shoulder, crotch, neck. Front is -Y, height 1.
import bpy, bmesh, os, math
import numpy as np
from mathutils import Vector as V, Matrix as Mx
from mathutils.kdtree import KDTree
D=__import__('os').environ.get('MODELS_DIR', __import__('os').getcwd()+'/models/'); os.makedirs(D+'crowd',exist_ok=True)
T={'woman':(.79,.47,.84),'boy':(.73,.36,.77),'seller':(.81,.46,.86),'cowboy':(.81,.45,.86),'horseman':(.81,.46,.86),
   'hooded':(.755,.42,.79),'purple':(.70,.40,.735),'khaki':(.765,.43,.80),'traveller':(.80,.44,.85),
   'redhead':(.79,.47,.835),'stripes':(.79,.48,.84),'bluebald':(.80,.47,.85),'terrace-man':(.82,.44,.87),'violet':(.76,.45,.81),'roof-hood':(.52,.28,.58),
   'arzak':(.70,.42,.74),'xing':(.787,.49,.83),'joansson':(.78,.48,.83),'ettom':(.80,.47,.85),'kimorg':(.79,.35,.84),'domyo':(.71,.46,.74),
   'karmel':(.79,.31,.85),'azaelle':(.79,.47,.84),'wergan':(.79,.47,.84),'egland':(.78,.49,.83),'charmaine':(.65,.37,.69)}
if isinstance(ARGS,dict) and ARGS.get('names'): T={k:v for k,v in T.items() if k in ARGS['names']}
out={}
def setup(n):
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=D+'lite/'+n+'.glb')
    S=bpy.context.scene; o=[o for o in S.objects if o.type=='MESH'][0]; M=o.matrix_world.copy(); o.parent=None; o.data.transform(M); o.matrix_world.identity()
    for x in list(S.objects):
        if x is not o: bpy.data.objects.remove(x)
    return S,o
for n,(sh,cr,nk) in T.items():
    S,o=setup(n); P=np.array([v.co for v in o.data.vertices])
    arm=bpy.data.objects.new('Rig',bpy.data.armatures.new('Rig')); S.collection.objects.link(arm)
    bpy.context.view_layer.objects.active=arm; bpy.ops.object.mode_set(mode='EDIT'); eb=arm.data.edit_bones
    def bone(name,a,b,par=None):
        e=eb.new(name); e.head=a; e.tail=b
        if par: e.parent=eb[par]
    q=P[(np.abs(P[:,2]-(cr+sh)/2)<.05)&(np.abs(P[:,0])<.08)]; cy=float(q[:,1].mean())
    bone('hips',(0,cy,cr+.02),(0,cy,cr+.1)); bone('spine',(0,cy,cr+.1),(0,cy,nk),'hips'); bone('head',(0,cy,nk),(0,cy,.97),'spine')
    for s,k in ((1,'L'),(-1,'R')):
        c=P[(P[:,2]>cr-.12)&(P[:,2]<sh)]; c=c[np.argsort(-s*c[:,0])[:40]]; hand=V(c.mean(0))
        a=V((s*.085,cy,sh-.015)); e=a.lerp(hand,.5)
        bone('arm'+k,a,e,'spine'); bone('fore'+k,e,hand,'arm'+k)
        f=P[(P[:,2]<.05)&(P[:,0]*s>0)]; fx=float(f[:,0].mean())
        bone('leg'+k,(s*.05,cy,cr),(fx*.95,cy-.004,cr*.53),'hips'); bone('shin'+k,(fx*.95,cy-.004,cr*.53),(fx,cy,.03),'leg'+k)
    bpy.ops.object.mode_set(mode='OBJECT')
    # weights are solved on a welded copy (UV seams split the mesh) and copied back by position
    w=o.copy(); w.data=o.data.copy(); S.collection.objects.link(w)
    bpy.ops.object.select_all(action='DESELECT'); w.select_set(True); bpy.context.view_layer.objects.active=w
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.remove_doubles(threshold=.0004); bpy.ops.object.mode_set(mode='OBJECT')
    # a closed voxel shell: bone heat fails on torn or nested surfaces
    m=w.modifiers.new('r','REMESH'); m.mode='VOXEL'; m.voxel_size=.009; bpy.ops.object.modifier_apply(modifier='r')
    # keep only the biggest island, loose crumbs also break bone heat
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
    kd=KDTree(max(1,len(good)))
    for i,v in enumerate(good): kd.insert(v.co,i)
    kd.balance()
    for x in names: o.vertex_groups.new(name=x)
    if good:
        for v in o.data.vertices:
            _,i,_=kd.find(v.co); t=sum(g.weight for g in good[i].groups)
            for g in good[i].groups:
                if g.weight/t>.01: o.vertex_groups[names[g.group]].add([v.index],g.weight/t,'REPLACE')
    miss=len(w.data.vertices)-len(good); bpy.data.objects.remove(w)
    o.parent=arm; o.modifiers.new('a','ARMATURE').object=arm
    pb=arm.pose.bones
    def aim(b,d):
        bpy.context.view_layer.update(); p=pb[b]; h=p.head.copy(); r=(p.tail-p.head).rotation_difference(V(d))
        p.matrix=Mx.Translation(h)@r.to_matrix().to_4x4()@Mx.Translation(-h)@p.matrix; bpy.context.view_layer.update()
    for s,k in ((1,'L'),(-1,'R')):
        if n=='horseman':
            aim('leg'+k,(s*.62,-.6,-.5)); aim('shin'+k,(s*.05,.12,-1)); aim('arm'+k,(s*.25,-.45,-.85)); aim('fore'+k,(-s*.2,-.95,-.2))
        else: aim('arm'+k,(s*.24,.02,-1)); aim('fore'+k,(s*.12,-.16,-1))
    # the pose becomes the new rest pose, so the game can turn bones from it
    bpy.context.view_layer.objects.active=o; dg=bpy.context.evaluated_depsgraph_get()
    me=bpy.data.meshes.new_from_object(o.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg); o.modifiers.clear(); o.data=me
    bpy.ops.object.select_all(action='DESELECT'); arm.select_set(True); bpy.context.view_layer.objects.active=arm
    bpy.ops.object.mode_set(mode='POSE'); bpy.ops.pose.armature_apply(); bpy.ops.object.mode_set(mode='OBJECT')
    o.modifiers.new('a','ARMATURE').object=arm; o.name=n+'Mesh'
    bpy.ops.export_scene.gltf(filepath=D+'crowd/'+n+'.glb',export_format='GLB',export_image_format='JPEG',export_animations=False)
    out[n]=[len(o.vertex_groups),miss,len(good)]
result(out)
