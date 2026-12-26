# rider-rig.glb + bone animations of rider-walking/running.glb (matched by node name) -> rider-moves.glb
import struct, json
def load(p):
    b=open(p,'rb').read(); n=struct.unpack('<I',b[12:16])[0]
    return json.loads(b[20:20+n]), b[28+n:28+n+struct.unpack('<I',b[20+n:24+n])[0]]
J,B=load('rider-rig.glb'); B=bytearray(B)
names={x.get('name'):i for i,x in enumerate(J['nodes'])}
print('rig nodes',len(names),'skins',[len(s['joints']) for s in J.get('skins',[])],'own anims',[a.get('name') for a in J.get('animations',[])])
print(list(names))
J['animations']=[]
for n in ('walking','running'):
    j,b=load(f'rider-{n}.glb'); print(n,'nodes',len(j['nodes']),'anims',[(a.get('name'),len(a['channels'])) for a in j['animations']])
    a=j['animations'][0]; missing=set(); diff=0; amap={}
    for i,x in enumerate(j['nodes']):
        k=names.get(x.get('name'))
        if k is not None:
            for key,z in (('translation',[0,0,0]),('scale',[1,1,1])):
                diff=max(diff,max(abs(p-q) for p,q in zip(x.get(key,z),J['nodes'][k].get(key,z))))
    def acc(i):
        if i not in amap:
            c=dict(j['accessors'][i]); v=dict(j['bufferViews'][c['bufferView']]); o=v.get('byteOffset',0)
            while len(B)%4: B.append(0)
            at=len(B); B.extend(b[o:o+v['byteLength']]); v['byteOffset']=at; v['buffer']=0
            J['bufferViews'].append(v); c['bufferView']=len(J['bufferViews'])-1; J['accessors'].append(c); amap[i]=len(J['accessors'])-1
        return amap[i]
    out={'name':n,'samplers':[],'channels':[]}
    for c in a['channels']:
        nm=j['nodes'][c['target']['node']].get('name')
        if nm not in names: missing.add(nm); continue
        s=dict(a['samplers'][c['sampler']]); s['input']=acc(s['input']); s['output']=acc(s['output'])
        out['samplers'].append(s); out['channels'].append({'sampler':len(out['samplers'])-1,'target':{'node':names[nm],'path':c['target']['path']}})
    J['animations'].append(out); print(' kept',len(out['channels']),'missing',missing,'rest diff',round(diff,4),'secs',max(J['accessors'][s['input']]['max'][0] for s in out['samplers']))
while len(B)%4: B.append(0)
J['buffers']=[{'byteLength':len(B)}]
s=json.dumps(J,separators=(',',':')).encode(); s+=b' '*(-len(s)%4)
open('rider-moves.glb','wb').write(struct.pack('<4sII',b'glTF',2,28+len(s)+len(B))+struct.pack('<I4s',len(s),b'JSON')+s+struct.pack('<I4s',len(B),b'BIN\0')+B)
