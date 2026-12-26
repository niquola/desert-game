# lite/parrot.glb -> crowd/parrot.glb: bones body, head, wing1-2 and a trailing rod on each side; the rods get longer. Front is -Y, height about 1.
import bpy, numpy as np
D=__import__('os').environ.get('MODELS_DIR', __import__('os').getcwd()+'/models/')
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=D+'lite/parrot.glb')
S=bpy.context.scene; o=[o for o in S.objects if o.type=='MESH'][0]; M=o.matrix_world.copy(); o.parent=None; o.data.transform(M); o.matrix_world.identity()
for x in list(S.objects):
    if x is not o: bpy.data.objects.remove(x)
me=o.data; P=np.array([v.co for v in me.vertices]); x=np.abs(P[:,0]); z=P[:,2]; ry=float(P[z<.2][:,1].mean()); rx=float(x[z<.2].mean())
st=lambda a,b,v:(lambda t:t*t*(3-2*t))(np.clip((v-a)/(b-a),0,1))
rod=((z<.4)&(np.abs(P[:,1]-ry)<.035)&(np.abs(x-rx)<.03)).astype(float)
for i in np.nonzero((rod>0)&(z<.38))[0]: me.vertices[int(i)].co.z=.38-(.38-z[i])*1.9
arm=bpy.data.objects.new('ParrotRig',bpy.data.armatures.new('ParrotRig')); S.collection.objects.link(arm)
bpy.context.view_layer.objects.active=arm; bpy.ops.object.mode_set(mode='EDIT')
def bone(n,a,b,p=None):
    e=arm.data.edit_bones.new(n); e.head=a; e.tail=b
    if p: e.parent=arm.data.edit_bones[p]
bone('body',(0,0,.45),(0,0,.6)); bone('head',(0,-.03,.66),(0,-.03,.85),'body')
for s,k in ((1,'L'),(-1,'R')):
    bone('wing1'+k,(s*.145,0,.62),(s*.32,0,.74),'body'); bone('wing2'+k,(s*.32,0,.74),(s*.56,0,.75),'wing1'+k); bone('rod'+k,(s*rx,ry,.4),(s*rx,ry,-.3),'body')
bpy.ops.object.mode_set(mode='OBJECT')
w=st(.14,.17,x)*(z>.5); w2=st(.29,.36,x); h=st(.64,.72,z)*(1-w)*(1-rod); W={'head':h,'body':(1-w-h)*(1-rod)}
for s,k in ((1,'L'),(-1,'R')): q=P[:,0]*s>0; W['wing1'+k]=q*w*(1-w2); W['wing2'+k]=q*w*w2; W['rod'+k]=q*rod
for k,a in W.items():
    g=o.vertex_groups.new(name=k)
    for i in np.nonzero(a>.001)[0]: g.add([int(i)],float(a[i]),'REPLACE')
o.parent=arm; o.modifiers.new('a','ARMATURE').object=arm; o.name='ParrotMesh'
bpy.ops.export_scene.gltf(filepath=D+'crowd/parrot.glb',export_format='GLB',export_image_format='JPEG',export_animations=False)
result({'rod':int(rod.sum()),'wing':int((w>.5).sum()),'rx':rx,'ry':ry})
