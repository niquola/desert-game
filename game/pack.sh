cd "$(dirname "$0")"
for n in "bird bird-rig" "rider rider-game"; do set -- $n; python3 slim.py ../models/$2.glb /tmp/$1-full.glb && python3 jpeg.py /tmp/$1-full.glb /tmp/$1-slim.glb 1024 && node_modules/.bin/gltfpack -i /tmp/$1-slim.glb -o pack/$1.glb -c -kn -km; done
# the crowd: people have skeletons (models/crowd), the rest is static (models/lite)
mkdir -p pack/crowd
for f in ../models/crowd/*.glb ../models/lite/{pink-v2,horse,beast,car,worm,beast-lying,runner,ark}.glb; do n=$(basename $f .glb); python3 slim.py $f /tmp/c-slim.glb && node_modules/.bin/gltfpack -i /tmp/c-slim.glb -o pack/crowd/$n.glb -c -kn -km; done
python3 jpeg.py house-cast.glb /tmp/house-slim.glb 1024 && node_modules/.bin/gltfpack -i /tmp/house-slim.glb -o pack/house-cast.glb -c -kn -km
