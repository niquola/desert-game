# Meshy skeleton + two library dances per woman -> dance/<name>.glb, and dances.json with the number of beats in every clip
import struct, json, os
import numpy as np
os.chdir(os.path.dirname(os.path.abspath(__file__)))
PLAN={'charmaine':['Hip_Hop_Dance_1','OMG_Groove'],'egland':['Hip_Hop_Dance_3','Shake_It_Off_Dance'],'azaelle':['Happy_Sway_Standing','Love_You_Pop_Dance'],
 'wergan':['You_Groove','All_Night_Dance'],'violet':['Joyful_Dance_with_Hand_Sway','Cherish_Pop_Dance'],'woman':['Not_Your_Mom','Superlove_Pop_Dance']}
ROOM={'charmaine':.6,'egland':.8,'azaelle':.3,'wergan':0,'violet':.15,'woman':.45}   # how much of the sideways travel is kept, the house is tight
def load(p):
    b=open(p,'rb').read(); n=struct.unpack('<I',b[12:16])[0]
    return json.loads(b[20:20+n]), b[28+n:]
def read(j,b,i):
    a=j['accessors'][i]; v=j['bufferViews'][a['bufferView']]; k={'SCALAR':1,'VEC3':3,'VEC4':4}[a['type']]; assert a['componentType']==5126 and not v.get('byteStride')
    return np.frombuffer(b,np.float32,a['count']*k,v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,k).astype(float)
info={}
for name,clips in PLAN.items():
    J,B=load(f'dance/{name}-rig.glb'); B=bytearray(B); ids={x.get('name'):i for i,x in enumerate(J['nodes'])}; J['animations']=[]; info[name]=[]
    def put(x,t):
        x=np.asarray(x,np.float32)
        while len(B)%4: B.append(0)
        J['bufferViews'].append({'buffer':0,'byteOffset':len(B),'byteLength':x.nbytes}); B.extend(x.tobytes())
        J['accessors'].append({'bufferView':len(J['bufferViews'])-1,'componentType':5126,'count':len(x),'type':t,'min':np.atleast_1d(x.min(0)).tolist(),'max':np.atleast_1d(x.max(0)).tolist()}); return len(J['accessors'])-1
    for c in clips:
        j,b=load(f'dance/{name}-{c}.glb'); a=j['animations'][0]; out={'name':c,'samplers':[],'channels':[]}; speed=0; times={}; lost=set()
        for ch in a['channels']:
            nm=j['nodes'][ch['target']['node']]['name']; path=ch['target']['path']; hips=nm.endswith('Hips')
            if nm not in ids: lost.add(nm); continue
            if not (path=='rotation' or path=='translation' and hips): continue
            s=a['samplers'][ch['sampler']]; t=read(j,b,s['input'])[:,0]; v=read(j,b,s['output'])
            if path=='translation': m=(v.min(0)+v.max(0))/2; v[:,0]=(v[:,0]-m[0])*ROOM[name]; v[:,2]=(v[:,2]-m[2])*ROOM[name]
            elif 'Hand' not in nm:
                d=np.abs((v[1:]*v[:-1]).sum(1)).clip(0,1); speed=speed+2*np.arccos(d)
            if s['input'] not in times: times[s['input']]=put(t-t[0],'SCALAR')
            out['samplers'].append({'input':times[s['input']],'output':put(v,'VEC4' if path=='rotation' else 'VEC3'),'interpolation':'LINEAR'})
            out['channels'].append({'sampler':len(out['samplers'])-1,'target':{'node':ids[nm],'path':path}})
        J['animations'].append(out); secs=float(t[-1]-t[0]); x=speed-speed.mean(); u=(np.arange(len(x))+.5)/len(x)
        # the dancer's own beat: the strongest whole number of pulses in the loop between 65 and 135 a minute; a hit is where the motion slows down
        best=max((abs(np.sum(x*np.exp(-2j*np.pi*u*n))),n) for n in range(max(2,int(np.ceil(secs*65/60))),int(secs*135/60)+1))
        n=best[1]; ph=np.angle(np.sum(x*np.exp(-2j*np.pi*u*n))); first=((np.pi-ph)/(2*np.pi))%1
        info[name].append({'name':c,'beats':n,'first':round(first,3)}); print(name,c,round(secs,2),'s beats',n,'bpm',round(n*60/secs),'speed at 90',round(secs/(n*60/90.01),2),'at 84',round(secs/(n*60/84.05),2),'lost',lost)
    J['buffers']=[{'byteLength':len(B)}]
    while len(B)%4: B.append(0)
    s=json.dumps(J,separators=(',',':')).encode(); s+=b' '*(-len(s)%4)
    open(f'dance/{name}.glb','wb').write(struct.pack('<4sII',b'glTF',2,28+len(s)+len(B))+struct.pack('<I4s',len(s),b'JSON')+s+struct.pack('<I4s',len(B),b'BIN\0')+B)
json.dump(info,open('../game/dances.json','w'),indent=1)
