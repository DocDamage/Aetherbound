# Furious Five floor-clearance animations

The five GLBs contain Cartwheel, Macaco Side, and Au To Role. The Blender files keep the editable actions and the jobs record the timed hand supports. Body and garment corrections preserve the supporting hand poses through the low transitions.

## Review

[Cartwheel](previews/cartwheel-hand-plants.mp4) · [Macaco Side](previews/macaco-side-hand-plants.mp4) · [Au To Role](previews/au-to-role-hand-plants.mp4)

[Contact sheet](previews/hand-plants.png) · [Floor-clearance measurements](previews/hand-plant-verification.md)

## Unreal Engine review

The five Unreal skeletal meshes and their 15 animation sequences are in `/Game/Aetherbound/Characters/FuriousFive`. Open `L_FuriousFiveReview` to see the rigs on a shared floor.

[Cartwheel PIE](previews/pie/cartwheel.mp4) · [Macaco Side PIE](previews/pie/macaco-side.mp4) · [Au To Role PIE](previews/pie/au-to-role.mp4)

[PIE contact sheet](previews/pie/contact-sheet.png) · [PIE measurements](previews/pie/PIE.json)

Run `Tests/furious_five_pie.py` through Unreal Editor with the Python Editor Script Plugin enabled. The script starts PIE, checks that each take advances in real time, then measures the skinned hands and garments against the stage floor throughout the take. It writes measurements and preview frames to `Saved/FuriousFive` on the project's configured user path. Set `AB_FURIOUS_PREVIEWS=none` to run just the measurements. For a fresh import, run `Scripts/import_furious_five.py` on the source GLBs before running the review.

## Rebuild

Use the original game rig and the corresponding job in Blender 5.3. The jobs resolve the original FBX names from the parent directory of the jobs folder. Use a new output stem for the rebuild.

~~~powershell
& $blender -b --python-exit-code 1 --python tools/character_pipeline.py -- retarget --character <game-rig.blend> --job retargets/dragon-master-hand-plants.json --out <output-stem> --fps 25
~~~
