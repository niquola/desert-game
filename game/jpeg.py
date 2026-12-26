# recompresses the textures of an unpacked glb as JPEG: python3 jpeg.py in.glb out.glb max_side
import struct,json,sys,subprocess
b=open(sys.argv[1],'rb').read(); n=struct.unpack('<I',b[12:16])[0]; j=json.loads(b[20:20+n]); data=b[28+n:]; side=sys.argv[3]
new={}
for i in j.get('images',[]):
    if 'bufferView' not in i: continue
    v=j['bufferViews'][i['bufferView']]; o=v.get('byteOffset',0); src=data[o:o+v['byteLength']]
    r=subprocess.run(['ffmpeg','-v','error','-i','pipe:0','-vf',f"scale='min({side},iw)':-2",'-q:v','5','-f','image2pipe','-c:v','mjpeg','pipe:1'],input=src,capture_output=True)
    if r.returncode: sys.exit(r.stderr.decode())
    if len(r.stdout)<len(src): new[i['bufferView']]=r.stdout; i['mimeType']='image/jpeg'
out=bytearray()
for k,v in enumerate(j['bufferViews']):
    o=v.get('byteOffset',0); d=new.get(k,data[o:o+v['byteLength']]); out+=b'\0'*(-len(out)%4); v['byteOffset']=len(out); v['byteLength']=len(d); out+=d
out+=b'\0'*(-len(out)%4); j['buffers'][0]['byteLength']=len(out)
s=json.dumps(j,separators=(',',':')).encode(); s+=b' '*(-len(s)%4)
open(sys.argv[2],'wb').write(struct.pack('<4sII',b'glTF',2,28+len(s)+len(out))+struct.pack('<I4s',len(s),b'JSON')+s+struct.pack('<I4s',len(out),b'BIN\0')+out)
