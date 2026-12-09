# Furious Five hand-to-floor check

Cartwheel, Macaco Side, and Au To Role were retargeted onto all five game rigs with the clips’ horizontal travel and a 25 fps bake. The check sampled both hands at frames and half-frames. The floor was the lowest point of each character in its bind pose.

Each cell gives the lowest weighted skin vertex on each hand in centimetres, left then right. Negative values indicate penetration. Positive values indicate the hand stayed above the floor.

| Rig | Cartwheel L / R | Macaco Side L / R | Au To Role L / R |
|---|---:|---:|---:|
| Armed Turtle | -18.5 / -20.8 | -25.2 / -19.1 | -27.3 / -28.8 |
| DragonMaster | -19.6 / -21.0 | -21.1 / -21.3 | -20.0 / -21.9 |
| Galan Monster | -45.4 / -48.8 | -47.8 / -50.2 | -41.6 / -49.2 |
| God Being | +6.4 / +3.1 | +4.6 / +4.0 | +4.8 / +3.3 |
| Panda | -44.1 / -50.1 | -48.1 / -52.7 | -45.8 / -51.5 |

Galan Monster and Panda reached roughly 50 cm below their floor planes on some plants. Armed Turtle and DragonMaster penetrated on both hands in all three moves. God Being’s closest fingers hovered about 3–6 cm above the floor.

These measurements capture how the current source motion transfers to each body shape. Foot-mesh penetration, hand sliding, and physical grip are separate checks.
