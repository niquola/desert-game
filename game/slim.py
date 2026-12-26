# keeps only the colour texture of a glb: python3 slim.py in.glb out.glb
import struct,json,sys
b=open(sys.argv[1],'rb').read(); n=struct.unpack('<I',b[12:16])[0]; j=json.loads(b[20:20+n])
for m in j['materials']:
    for k in ('normalTexture','occlusionTexture','emissiveTexture','extensions'): m.pop(k,None)
    m.get('pbrMetallicRoughness',{}).pop('metallicRoughnessTexture',None)
# drop textures and images nobody uses any more
used=sorted({m['pbrMetallicRoughness']['baseColorTexture']['index'] for m in j['materials'] if 'baseColorTexture' in m.get('pbrMetallicRoughness',{})})
imgs=sorted({j['textures'][t]['source'] for t in used})
j['images']=[j['images'][i] for i in imgs]
tex=[]
for t in used: x=dict(j['textures'][t]); x['source']=imgs.index(x['source']); tex.append(x)
j['textures']=tex
for m in j['materials']:
    c=m.get('pbrMetallicRoughness',{}).get('baseColorTexture')
    if c: c['index']=used.index(c['index'])
s=json.dumps(j,separators=(',',':')).encode(); s+=b' '*(-len(s)%4); r=b[20+n:]
open(sys.argv[2],'wb').write(struct.pack('<4sII',b'glTF',2,20+len(s)+len(r))+struct.pack('<I4s',len(s),b'JSON')+s+r)
