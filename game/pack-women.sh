# the dancing women: Meshy skeletons and dances (models/dances.py, needs numpy and the raw Meshy files in models/dance, which are not in the repository)
cd "$(dirname "$0")"; set -e
python3 ../models/dances.py
for n in azaelle charmaine egland violet wergan woman; do python3 slim.py ../models/dance/$n.glb /tmp/w-full.glb; python3 jpeg.py /tmp/w-full.glb /tmp/w-slim.glb 512; node_modules/.bin/gltfpack -i /tmp/w-slim.glb -o pack/crowd/$n.glb -c -kn -km -si 0.11; done
ls -la pack/crowd/{azaelle,charmaine,egland,violet,wergan,woman}.glb
