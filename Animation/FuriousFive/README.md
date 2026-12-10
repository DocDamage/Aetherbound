# Furious Five floor-clearance animations

The five GLBs contain Cartwheel, Macaco Side, and Au To Role. The Blender files keep the editable actions and the jobs record the timed hand supports. Body and garment corrections preserve the supporting hand poses through the low transitions.

## Review

[Cartwheel](previews/cartwheel-hand-plants.mp4) · [Macaco Side](previews/macaco-side-hand-plants.mp4) · [Au To Role](previews/au-to-role-hand-plants.mp4)

[Contact sheet](previews/hand-plants.png) · [Floor-clearance measurements](previews/hand-plant-verification.md)

## Unreal Engine review

The five Unreal skeletal meshes and their 15 animation sequences are in `/Game/Aetherbound/Characters/FuriousFive`. Open `L_FuriousFiveReview` to see the rigs on a shared floor.

[Cartwheel PIE](previews/pie/cartwheel.mp4) · [Macaco Side PIE](previews/pie/macaco-side.mp4) · [Au To Role PIE](previews/pie/au-to-role.mp4)

[PIE contact sheet](previews/pie/contact-sheet.png) · [PIE measurements](previews/pie/PIE.json)

Run `Tests/furious_five_pie.py` through Unreal Editor with the Python Editor Script Plugin enabled. The script starts PIE, checks that each take advances in real time, then measures the skinned hands and garments against the stage floor throughout the take. It writes measurements and preview frames to `Saved/FuriousFive` on the project's configured user path. Set `AB_FURIOUS_PREVIEWS=none` to run just the measurements. For a fresh import, run `Scripts/import_furious_five.py` on the source GLBs before running the review. The importer also flags the five materials for use on skeletal meshes; without that flag a packaged game draws the members with the default material.

## Playable in Aetherbound

`AABFuriousFiveExplorer` (`Source/Aetherbound/FuriousFive`) makes the five rigs one party that you switch between in place. Open `/Game/Aetherbound/Characters/FuriousFive/L_FuriousFivePlayground` and press Play. Its world settings use `ABFuriousFiveMode`. Use that game mode as the override on any other level to play the party there.

| Action | Keyboard | Gamepad |
| --- | --- | --- |
| Cartwheel | 1 | B (face right) |
| Macaco Side | 2 | Y (face top) |
| Au To Role | 3 | Right trigger |
| Previous / next member | Q / R | LB / RB |
| Move, jump, interact | WASD, Space, E | Left stick, A, X |

The takes start only on the ground. While a take runs, the member ignores movement, jump, switching and the other takes until the take has blended back to the stance. The capsule follows the take's own hips travel through a root-motion source, so the member finishes where the take lands and keeps their facing. Each member gets a capsule sized from their mesh. The standing pose is the first frame of Cartwheel, lowered so the feet rest on the floor. Blends in and out lift the hips when needed so the feet don't pass through the floor.

There is no walk cycle yet; members glide in the standing pose.

[Cartwheel](previews/playable/cartwheel.png) · [Macaco Side](previews/playable/macaco-side.png) · [Au To Role](previews/playable/au-to-role.png) · [PIE measurements](previews/playable/PIE.json)

`Tests/furious_five_playable_pie.py` plays all three takes on all five members in PIE. It presses the real key or pad button for each take, then checks that:

- presses in the air or during a take are refused;
- the capsule follows the take's travel and ends where the take does;
- the facing doesn't change;
- each planted hand reaches the floor in its window;
- no skinned point goes more than 0.6 cm below the floor, including during the blends;
- the standing feet rest within 1 cm of the floor;
- the member can walk again afterwards.

Run it from the project folder. `-Render` is needed for the preview frames.

~~~powershell
.\Scripts\Run-EditorPython.ps1 -Script Tests\furious_five_playable_pie.py -LogName FuriousPlayablePIE -Render
~~~

`Scripts/commission_furious_five_playground.py` rebuilds the playground level.

## Rebuild

Use the original game rig and the corresponding job in Blender 5.3. The jobs resolve the original FBX names from the parent directory of the jobs folder. Use a new output stem for the rebuild.

~~~powershell
& $blender -b --python-exit-code 1 --python tools/character_pipeline.py -- retarget --character <game-rig.blend> --job retargets/dragon-master-hand-plants.json --out <output-stem> --fps 25
~~~
