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
| Run | Hold Shift | Click the left stick (runs until you stop) |

The takes start only on the ground. While a take runs, the member ignores movement, jump, switching and the other takes until the take has blended back to the stance. The capsule follows the take's own hips travel through a root-motion source, so the member finishes where the take lands and keeps their facing. Each member gets a capsule sized from their mesh. The standing pose is the first frame of Cartwheel, lowered so the feet rest on the floor. Blends in and out lift the hips when needed so the feet don't pass through the floor.

### Walk and run

Members walk by default and run while Shift is held. On a pad, clicking the left stick runs until the member stops. A light stick push walks slower with the same strides. Each member walks and runs at the speed of their own cycle, so the bigger members cover more ground per step:

| Member | Walk | Run |
| --- | --- | --- |
| DragonMaster | 2.03 m/s | 4.80 m/s |
| Armed Turtle | 1.53 m/s | 3.68 m/s |
| Galan Monster | 2.84 m/s | 6.66 m/s |
| Panda | 1.77 m/s | 4.23 m/s |
| God Being | 2.05 m/s | 4.92 m/s |

The cycles are played in place. At load the explorer measures how fast each cycle's planted ball of the foot travels backwards, and uses that as the member's walk or run speed, so the feet don't slide. The cycle phase advances with the ground covered, and the walk and run share one phase, so a member speeding up to a run keeps their footing. Starting and stopping blend between the stance and the cycle. The blend lifts the hips when needed so the feet stay above the floor. It measures the feet at points on the skin of each sole, skinned with the same bone weights as the mesh. These are every vertex of the flat sole plus the skin each foot would land on if it tipped. A heel reaching back behind the ankle, a toe tip curled up off the floor, or the skin under a bending toe can touch down where no joint is. The points are kept on each skeleton as `ABFuriousSoleData` asset user data. They're a few hundred skin points per foot, not the mesh.

The walk and run come from the RealMotion Pro library for Blender (its `walking` and `running` clips), retargeted onto each rig with foot IK and keyed 100 times a second. Each foot plants and rolls over its own ball of the foot, the swing foot clears the floor, and no skinned point goes below it. The RealMotion clips and the baked walk/run GLBs are not in the repository (they're licensed library animation and carry the character meshes). Only the imported Unreal sequences (`<slug>-locomotionWalk` and `<slug>-locomotionRun`) are. See [Rebuild the walk and run](#rebuild-the-walk-and-run).

[Walk and run contact sheet](previews/locomotion/walk-run.png) · [PIE measurements](previews/locomotion/PIE.json)

`Tests/furious_five_locomotion_pie.py` walks and runs every member in PIE with the real keys: W, Shift, and the left-stick click for the pad members. It checks that:

- walking and running settle within 3% of the cycle speeds, and a light push walks slower;
- the member faces the way the cycle walks, and the cycle fully replaces the stance;
- a planted ball of the foot drifts no more than 3 cm while it stays down, including on the light push;
- no skinned point goes more than 0.6 cm below the floor while starting, walking, running and stopping;
- the left-stick run ends when the member stops, and the feet rest on the floor afterwards.

Set `AB_FURIOUS_TRACE=1` to also write every sampled frame to `Saved/FuriousFive/Locomotion/Trace-<slug>.json`, including the bone under the lowest skinned point.

~~~powershell
.\Scripts\Run-EditorPython.ps1 -Script Tests\furious_five_locomotion_pie.py -LogName FuriousLocomotionPIE -Render
~~~

[Cartwheel](previews/playable/cartwheel.png) · [Macaco Side](previews/playable/macaco-side.png) · [Au To Role](previews/playable/au-to-role.png) · [PIE measurements](previews/playable/PIE.json)

`Tests/furious_five_playable_pie.py` plays all three takes on all five members in PIE. It presses the real key or pad button for each take, then checks that:

- presses in the air or during a take are refused;
- the capsule follows the take's travel and ends where the take does;
- the facing doesn't change;
- each planted hand reaches the floor in its window;
- no skinned point goes more than 0.6 cm below the floor, including during the blends;
- the standing feet rest within 1 cm of the floor;
- the member can move again afterwards.

Run it from the project folder. `-Render` is needed for the preview frames. Set `AB_FURIOUS_ONLY` to a comma-separated list of member slugs (for example `panda`) to check only those members.

~~~powershell
.\Scripts\Run-EditorPython.ps1 -Script Tests\furious_five_playable_pie.py -LogName FuriousPlayablePIE -Render
~~~

The cycles and takes were made for slimmer bodies, so a hand can swing into the panda's belly or a baggy thigh, and blending two clips that are each clear can still put a hand inside the hips. Once the pose is final, the party's animation (`UABFuriousFiveAnimInstance`, through `FABFuriousHandClearance`) moves any hand that's inside the hips, spine or thighs back out to the skin. It bends the arm to reach, and the hand keeps its orientation. A hand within 10 cm of the floor is left where the clip puts it, so hand plants stay planted. Each skeleton keeps the body as `ABFuriousBodyData` asset user data:

- a shell around each of those six bones, whose radius is found by casting rays out to the first skin, so a robe, loincloth or carapace rim that stands off the body doesn't count;
- 384 points on the skin of each hand.

Set the console variable `ab.FuriousFive.HandClearance 0` to see the clips without the pass. Without it, Galan Monster's walk puts a hand 21 cm inside a thigh. With it, no hand clear of the floor goes more than 0.5 cm in.

`Tests/furious_five_hands.py` samples every take and cycle 120 times a second on its member's skeleton, without the pass and with it. It checks that:

- no hand clear of the floor stays more than 1 cm inside the body;
- between two samples, the pass never moves a hand more than 6 cm further than the clip does.

It writes `Saved/FuriousFive/Hands.json`. With `AB_FURIOUS_PREVIEWS=1` and `-Render`, it also captures each clip's deepest moment with and without the pass. `Scripts/build_furious_five_bodies.py` rebuilds the body data from the meshes.

~~~powershell
.\Scripts\Run-EditorPython.ps1 -Script Tests\furious_five_hands.py -LogName FuriousFiveHands
~~~

`Scripts/commission_furious_five_playground.py` rebuilds the playground level.

## Rebuild

Use the original game rig and the corresponding job in Blender 5.3. The jobs resolve the original FBX names from the parent directory of the jobs folder. Use a new output stem for the rebuild.

~~~powershell
& $blender -b --python-exit-code 1 --python tools/character_pipeline.py -- retarget --character <game-rig.blend> --job retargets/dragon-master-hand-plants.json --out <output-stem> --fps 25
~~~

### Rebuild the walk and run

These steps need the RealMotion Pro add-on (`AnimationGen`) installed in Blender 5.3. First save the two library clips as retarget sources. This writes `realmotion/walking.blend` and `realmotion/running.blend`. It also recalculates the clips' key handles: the add-on leaves every handle a whole frame long, which makes the motion stall at each key and jump between keys.

~~~powershell
& $blender -b --factory-startup --python tools/realmotion_load.py -- realmotion walking running
~~~

Then bake each member onto the hand-plants rig with the member's locomotion job:

~~~powershell
& $blender -b --python-exit-code 1 --python tools/character_pipeline.py -- retarget --character retargets/panda-hand-plants.blend --job retargets/panda-locomotion.json --out retargets/panda-locomotion --fps 25
~~~

The locomotion jobs use these clip keys:

- `rootMotion` with `inPlace` takes the hips' travel out of the cycle and records it.
- `hipsScale: "legs"` scales the hips' motion by leg length rather than torso height.
- `plantFeet` adds two-bone foot IK and keys the take 100 times a second. With it:
  - each foot follows a smooth curve through the source's keyed foot positions, because interpolating each joint separately would swing a planted foot back and forth between keys;
  - the foot rolls over its ball, and lets go of it over 0.2 s, so a foot much larger or smaller than the source's doesn't snap its knee;
  - a second pass lifts any sole that dips below the floor and raises the swing foot;
  - the hips settle so the planted sole sits on the floor.

The jobs' `hangingChains` (robes, loincloths, the mane and the apron) are simulated after the body is baked. They're kept off the torso and legs and inside a swing limit. A leg or limit that pushes a chain carries it along, but the chain doesn't keep that speed. If it did, a robe pressed by a running shin would whip up behind the hips once the leg moved away. The swing limit also turns with the body through each key's substeps, instead of jumping there at the first substep and throwing the chain. The acrobatic takes (`*-hand-plants`) were baked before this change, so baking them again will change their chains slightly.

Finally import the two sequences onto the existing skeletons. `AB_FURIOUS_CYCLES` points at the folder with the `<slug>-locomotion.glb` files; it defaults to `retargets`. The importer also rebuilds each skeleton's sole points (`ABFuriousSoleData`) and body (`ABFuriousBodyData`) from the mesh.

~~~powershell
.\Scripts\Run-EditorPython.ps1 -Script Scripts\import_furious_five_cycles.py -LogName FuriousCycles
~~~
