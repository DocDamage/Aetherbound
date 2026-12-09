# Furious Five floor-clearance animations

The five GLBs contain Cartwheel, Macaco Side, and Au To Role. The Blender files keep the editable actions and the jobs record the timed hand supports. Body and garment corrections preserve the supporting hand poses through the low transitions.

## Review

[Cartwheel](previews/cartwheel-hand-plants.mp4) · [Macaco Side](previews/macaco-side-hand-plants.mp4) · [Au To Role](previews/au-to-role-hand-plants.mp4)

[Contact sheet](previews/hand-plants.png) · [Floor-clearance measurements](previews/hand-plant-verification.md)

## Rebuild

Use the original game rig and the corresponding job in Blender 5.3. The jobs resolve the original FBX names from the parent directory of the jobs folder. Use a new output stem for the rebuild.

~~~powershell
& $blender -b --python-exit-code 1 --python tools/character_pipeline.py -- retarget --character <game-rig.blend> --job retargets/dragon-master-hand-plants.json --out <output-stem> --fps 25
~~~
