# Performance targets

| Profile | Target | Rendering choices to validate |
| --- | --- | --- |
| Desktop RTX 3060 12 GB | 1080p, 60 FPS | DX12 SM6, Lumen and Nanite as justified, high shadows and volumetrics |
| Laptop Intel Iris Xe | 30 FPS | Reduced render resolution and foliage density, cheaper shadow/reflection settings, reduced or disabled Lumen and volumetrics |

Capture a timed course through the arrival area and a repeatable fixed-camera view. Record resolution, RHI, scalability settings, frame-time distribution, GPU and game/render-thread times and memory. Measure a packaged Development build after shader warm-up and record first-entry stutter separately. Full regional targets require a connected regional route and a physical laptop run.

## Elderboom arrival capture

The RTX 3060 ran the packaged Development build in DirectX 12 at requested 1920 × 1080 with a 100% screen percentage. The stationary arrival camera averaged 15.58 ms per frame (64.2 FPS equivalent) with an 18.11 ms p95 after discarding the first 120 of 480 samples. This captures a single view. First-launch pipeline state compilation caused stalls up to 4.74 s during the startup sample. A moving regional route and the Iris Xe capture remain open.
