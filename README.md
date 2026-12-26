# Desert flight

A small browser game: fly a white bird around a house in the desert, land, get off and walk, collect 12 rings.
The house is open: go in through the blue door, up the stairs and out onto the roof. A robot parrot circles above.
The higher you fly, the quieter the music and the louder the wind.

**Play:** https://storage.googleapis.com/niquola-public/desert-game/index.html

| | Keyboard | Touch |
|---|---|---|
| Turn, up and down, walk | arrows or WASD | stick on the left |
| Take off, faster, jump | Space | big button |
| Slow down and land, run | Shift | button, or push the stick to the edge to run |
| Get off, get on | E | button |
| Look around | drag the mouse | drag a finger |
| Start again | R | button |
| Sound | M | button |

## Build

Needs [Bun](https://bun.sh).

```bash
cd game
bun install
bun build.ts      # writes game.html, one file that works offline
```

`check-*.ts` play the game in headless Chrome on macOS and print what happened.

## How it is made

- `house.py` builds the house in Blender from code.
- The characters were drawn with Nano Banana and turned into 3D with Meshy. `models/*.py` make them lighter and
  give them simple skeletons in Blender. The raw Meshy files are not here, only the light versions.
- The six women have Meshy skeletons and two Meshy library dances each. `models/dances.py` joins them,
  `game/pack-women.sh` packs them; only the packed result is here, the raw files are too big.
  The dances follow the beat of the track chosen on the start screen.
- `game/pack.sh` compresses the models with gltfpack.
- `game/game.js` is the game, `game/world.js` the light, sky and ink look, on three.js.
- Music is from Suno, wind from ElevenLabs.

The Blender scripts read their options from a global `ARGS` and return data with `result(...)`; both come from the
runner, [hyper-code-harness/blender](https://github.com/hyper-code-harness/blender).

The scene is a fan homage to a comic book drawing in the style of Moebius. The drawing itself is not included.
