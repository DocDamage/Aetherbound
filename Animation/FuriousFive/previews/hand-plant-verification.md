# Furious Five floor and hand-plant verification

Cartwheel, Macaco Side, and Au To Role use the source support timings. The low transitions lift the body as needed, and the bake restores the supporting wrists. DragonMasterâ€™s hair and Armed Turtleâ€™s tail turn along the floor where needed. Local deform joints correct remaining contact edges without altering the arm lengths. The editable scenes play at 25 fps and the exports retain subframe keys.

Blender re-imported the five GLBs and evaluated 86,415 poses across the 15 takes, including 69,132 poses in the 12 newly revised takes. All 45 hand plants were checked. The floor used the lowest point of each bind-pose mesh. The garment check included vertices with at least 30% combined robe, loincloth, or apron weight. The hand checks used at least 50% hand and finger weight.

| Rig | Clip | Garment clearance | Closest skin point | Hand plants | Hand clearance | Wrist drift |
|---|---|---:|---:|---:|---:|---:|
| DragonMaster | Cartwheel | 11.79 mm | 2.12 mm | 2 | 2.12–2.52 mm | 0.24 mm |
| DragonMaster | Macaco Side | 11.18 mm | 0.59 mm | 3 | 0.59–3.05 mm | 4.31 mm |
| DragonMaster | Au To Role | 11.90 mm | 1.16 mm | 4 | 1.16–4.90 mm | 2.23 mm |
| Armed Turtle | Cartwheel | 12.00 mm | 1.25 mm | 2 | 1.25–2.76 mm | 4.08 mm |
| Armed Turtle | Macaco Side | 11.30 mm | 0.95 mm | 3 | 0.95–6.21 mm | 5.03 mm |
| Armed Turtle | Au To Role | 11.81 mm | 0.98 mm | 4 | 0.98–4.77 mm | 1.62 mm |
| Galan Monster | Cartwheel | 147.03 mm | 1.96 mm | 2 | 1.96–2.50 mm | 0.34 mm |
| Galan Monster | Macaco Side | 12.00 mm | 1.18 mm | 3 | 1.18–5.11 mm | 4.13 mm |
| Galan Monster | Au To Role | 11.55 mm | 1.25 mm | 4 | 1.25–2.87 mm | 0.83 mm |
| Panda | Cartwheel | 119.99 mm | 1.92 mm | 2 | 1.92–2.67 mm | 0.38 mm |
| Panda | Macaco Side | 11.97 mm | 1.92 mm | 3 | 1.92–3.37 mm | 0.56 mm |
| Panda | Au To Role | 87.07 mm | 1.18 mm | 4 | 1.18–2.85 mm | 2.31 mm |
| God Being | Cartwheel | 11.99 mm | 1.99 mm | 2 | 1.99–2.50 mm | 0.31 mm |
| God Being | Macaco Side | 11.31 mm | 0.82 mm | 3 | 0.82–2.51 mm | 1.60 mm |
| God Being | Au To Role | 11.99 mm | 0.50 mm | 4 | 0.50–2.51 mm | 2.28 mm |

## Clothing floor contact before the fixes

Negative values indicate penetration. The baseline measurements sampled the previous exports at 200 Hz.

| Rig | Cartwheel | Macaco Side | Au To Role |
|---|---:|---:|---:|
| DragonMaster | -294.2 mm | -304.1 mm | -236.7 mm |
| Armed Turtle | -81.7 mm | -201.0 mm | -117.6 mm |
| Galan Monster | 73.9 mm | -393.6 mm | -365.5 mm |
| Panda | 60.9 mm | -48.5 mm | -73.6 mm |

[God Beingâ€™s robe verification](god-being-robe-verification.md) provides the before-and-after results for that rig. [The original hand-floor audit](hand-floor-check.md) records the uncorrected hand plants.
