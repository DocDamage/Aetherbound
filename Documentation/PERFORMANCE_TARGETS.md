# Performance targets

| Profile | Target | Rendering choices to validate |
| --- | --- | --- |
| Desktop RTX 3060 12 GB | 1080p, 60 FPS | DX12 SM6, Lumen and Nanite as justified, high shadows and volumetrics |
| Laptop Intel Iris Xe | 30 FPS | Reduced render resolution and foliage density, cheaper shadow/reflection settings, reduced or disabled Lumen and volumetrics |

Capture a timed course through the arrival area and a repeatable fixed-camera view. Record resolution, RHI, scalability settings, frame-time distribution, GPU and game/render-thread times and memory. Measure a packaged Development build after shader warm-up and record first-entry stutter separately. Full regional targets require a connected regional route and a physical laptop run.

## Elderboom arrival capture

The RTX 3060 ran the packaged Development build in DirectX 12 at requested 1920 × 1080 with a 100% screen percentage. The stationary arrival camera averaged 15.58 ms per frame (64.2 FPS equivalent) with an 18.11 ms p95 after discarding the first 120 of 480 samples. This captures a single view. First-launch pipeline state compilation caused stalls up to 4.74 s during the startup sample. A moving regional route and the Iris Xe capture remain open.

## Full Elderboom capture

The full town initially averaged 23.72 ms per frame at 1920 × 1080 on the RTX 3060 in DirectX 12. GPU shadow depth passes averaged 18.09 ms. Limiting the exterior shadow distance to 48 m and disabling ground-cover shadow casting reduced that pass to 2.06 ms.

The optimized Win64 Development build averaged 7.28 ms per frame (137.3 FPS equivalent) with an 8.48 ms p95 at the stationary arrival camera, using 100% screen percentage and 420 samples after 180 warm-up frames. The largest startup frame took 4.33 s. These figures cover a stationary view. A packaged moving course and the Iris Xe run remain open.

## Packaged Elderboom clear and rain course

The RTX 3060 12 GB used NVIDIA driver 610.88. The Win64 Development build rendered at 1920 × 1080 in DirectX 12 with Epic scalability, a 100% screen percentage, and audio, VSync, the frame cap and dynamic resolution disabled. Each capture followed the same 29.78 m Recast route from Elderboom's default arrival to the Whisperwood departure. Each process walked the route once to warm it up, returned to the same starting position, and measured a second walk of about 6.74 seconds. The capture order was clear, rain, rain, clear.

| Weather | Frames | Average FPS | p95 frame | p99 frame | Average GPU | Average game thread | Average render thread | Peak physical memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Clear | 1,118 | 82.94 | 13.88 ms | 15.55 ms | 11.29 ms | 3.70 ms | 12.03 ms | 2,230 MB |
| Rain | 1,100 | 81.66 | 14.14 ms | 15.55 ms | 11.57 ms | 3.75 ms | 12.23 ms | 2,176 MB |

Both warmed conditions met the 60 FPS desktop target on this course. The slowest measured frames were 19.97 ms in clear weather and 22.16 ms in rain. The first in-world warm-up passes recorded peaks from 443.70 to 592.99 ms. The physical Iris Xe run remains open.

Rebuild with `Scripts/Package-Elderboom.ps1` and run `Scripts/Measure-ElderboomWeather.ps1` to collect raw CSVs, per-run logs and a combined summary under `Saved/Benchmarks`.
