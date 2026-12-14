# M2b — Native Metal renderer and Apple frame pacing: report

**Branch:** `m2b-metal-renderer` (stacked on `m2-yr-skeleton`), opened as nine stacked PRs ·
**Claude Code setting:** Opus 5.5, max · **Date:** 2026-12-12

## Summary

The game now draws through Metal on the Mac, by default, from a native layer written in
Swift. OpenGL stays one argument away as the fallback.

- **Native layer.** `libyrmetal` is a Swift package behind a C header, `yrmetal.h`, with 38
  functions. The functions are exported with `@c @implementation` (D-028), so the compiler
  checks every signature against the header. A test holds the C# P/Invoke declarations to the
  same header, parameter by parameter and struct by struct.
- **No stalls on the GPU.** A write the GPU may still be reading never waits for it:
  - vertex data goes to an upload ring as a piece, and a blit folds the pieces back;
  - a texture moves to another backing, and the old one is reused once the GPU is done.
- **C# platform.** `OpenRA.Platforms.Metal` implements the engine's graphics interfaces over
  P/Invoke. It reuses the Default platform's SDL2 window, input and audio by composition,
  through a small engine patch (D-019). The engine's GLSL programs are ported line for line
  to MSL and compiled when the game starts (D-020).
- **The same pictures.** On a replay of a fixed scene, no pixel of OpenGL's and Metal's
  frames differs by more than 1 of 255, at any of the 4 capture ticks. In the map editor the
  frames are identical. Two engine patches and two small C# changes make replays draw the
  same frames every time, which this comparison needs (D-022 to D-026).
- **Performance.** Metal's mean frame time is within 5% of OpenGL's in every window of a
  12-minute replay of four AIs, VSync on and off, and lower in five of the six; in the map
  editor the two are equal. The game uses 28% less CPU under Metal with VSync on and 16% less
  with it off. Its slowest frames are a little longer, waiting for a drawable, and its
  simulation ticks take longer for a reason not yet proven, though inside their budget. The
  benchmarks ran on a build of `9a8fb22` with uncommitted work in it (see "Performance").
- **API validation.** The 12-minute replay of the final code ran under Metal's API
  validation without a message, with 86,709 of its 86,711 frames shown in the game's window,
  and the 223 Swift tests run with validation's errors and warnings set to fail them.
  Getting there took one design change:
  the first run logged 3.9 million warnings in 70 seconds, nearly all of them state set
  again on every draw, so each render pass now binds its state once (D-031).
- **Delegation.** 210 tasks went to six local models on three Macs: 172 for code and tests,
  26 bug hunts and 12 documentation drafts. 43% of the milestone's counted code lines and 54%
  of its test lines started as a local-model draft. Every draft was reviewed, built and
  tested before it was committed.
- **Size.** The branch changes about 20,800 lines, far past CLAUDE.md's ~3,000-line PR
  size, so it goes up as nine stacked PRs of 1,986 to 3,383 lines each (see "Pull requests").

## Acceptance

| Criterion | Status | Evidence |
|-----------|--------|----------|
| Skirmish renders through Metal with no visual regressions | ✅ | `render_parity.py` on the benchmarks' build of `9a8fb22` ("Performance"): a replay of the render-parity map, captured at ticks 50, 200, 330 and 400 with each renderer. 0.0000% of pixels differ by more than 2 at every tick; the largest difference is 1 of 255 (rounding). Frames and diff images are in `build/render-parity/` |
| Map editor renders through Metal with no visual regressions | ✅ | `render_parity.py --editor` on the same build: the same map opened in the editor with each renderer. The frames are identical (largest difference 0). Frames are in `build/render-parity/editor/` |
| Frame time no worse than OpenGL on both scenes, numbers in the report | ✅, one window 4% slower | Metal's mean `render` is lower than OpenGL's in five of the six replay windows (the whole replay and its first and last three minutes, VSync on and off). In the sixth, VSync off in the first three minutes, it is 0.10 ms (4%) higher, at about 400 frames a second on a 120 Hz display. In the editor the means differ by 0.3% and 0.7%. The tables are under "Performance" |
| Metal API validation (`MTL_DEBUG_LAYER=1`) reports no errors during a 10-minute skirmish | ✅ | `metal_validation.py` played the 12-minute replay under validation on the final code (`840dde7`; the commits after it add only tests and documents), with the display awake and unlocked: Metal logged nothing, and 86,709 of the 86,711 frames the game drew reached its window (`build/logs/m2b-validation-rerun.log`). The earlier run on the benchmarks' build logged nothing either ("Verification") |

The plan's seven items:

| PLAN item | Status | Notes |
|-----------|--------|-------|
| 1. Design note | ✅ | `docs/design/metal-renderer.md` maps every member of the engine's platform interfaces to Metal: threading, passes and clears, blend modes, scissor and depth as the GL backend uses them, and what stays on SDL2. It matches the code; each review pass checked it, and its drift was fixed (`4968d56`, `ca571d5`, `ff8ceb2`) |
| 2. Native layer | ✅, two deviations | A Swift package built into `libyrmetal.dylib` by `make`. It exports with `@c @implementation` instead of `@_cdecl`, so the compiler checks each function against the header (D-028). It paces frames through `CAMetalLayer`'s drawable queue, not a display link: on the Mac the engine's loop owns frame timing (D-021, D-029). The display link and the iOS build come in M12 |
| 3. Shaders | ✅, one deviation | The engine's combined, model and post-processing programs in MSL, line for line. They are compiled from source when the renderer starts (0.6 s the first time, then cached by the system), not into a `.metallib` at build time: that needs Apple's Metal Toolchain, a separate download (D-020) |
| 4. `OpenRA.Platforms.Metal` | ✅ | The window, input, cursor and audio are the Default platform's, by composition (engine patch 0001, D-019) |
| 5. Pixel parity | ✅ | Capture mode (`CaptureFrames`), reproducible replays (patch 0002, D-022, D-023), `render_parity.py` for replays and the editor (patch 0003, D-026) |
| 6. Performance | ✅ | CPU and GPU frame time and memory, both renderers, on an early and a late game and in the editor: see "Performance". The early game replaces M1's scene, whose replay never played (D-032) |
| 7. Metal by default, OpenGL as the fallback | ✅ | The dev app's launcher passes `Game.Platform=Metal` unless told otherwise (D-025); `Game.Platform=Default` picks OpenGL. If Metal can't start, the engine falls back to OpenGL by itself |

## What was built

| Item | Files |
| --- | --- |
| Renderer design: every engine graphics interface mapped to its Metal counterpart | `docs/design/metal-renderer.md` |
| Engine patch 0001: SDL2's window is created for another graphics API, so Metal can draw into it; `fetch-engine.sh` applies the patches | `engine-patches/0001-sdl2-window-graphics-api.patch`, `fetch-engine.sh` |
| Swift package and the C header the engine's P/Invoke declarations follow | `platform/apple/metal/Package.swift`, `Sources/CYRMetal/` |
| The engine's shaders in Metal's shading language, their reflection and the blend modes | `platform/apple/metal/Shaders/*.metal`, `Sources/YRMetal/Shader.swift`, `BlendMode.swift` |
| Upload ring for data written while the GPU may still be reading the last copy | `UploadRing.swift` |
| Textures that rename instead of waiting for the GPU, and framebuffers | `Texture.swift`, `Framebuffer.swift` |
| Vertex buffers as a base buffer plus pending pieces, and index buffers | `VertexBuffer.swift`, `PieceMap.swift` |
| The context: render passes, clears, pass splits, the GPU's progress and timings, presentation and frame pacing | `Context.swift`, `GPUProgress.swift`, `GPUReports.swift`, `WindowPresenter.swift` |
| The C API the game calls, its handles, and problems reported once to the engine's log | `CAPI.swift`, `Handles.swift`, `Messages.swift` |
| `OpenRA.Platforms.Metal`: the engine's graphics interfaces in C# over P/Invoke, with the uniforms packed into Metal's blocks | `OpenRA.Platforms.Metal/*.cs` |
| Its NUnit tests: uniform packing, and every P/Invoke declaration held to the C header | `OpenRA.Platforms.Metal.Tests/` |
| `make` builds and installs the native library | `platform/apple/metal/build.sh`, `Makefile` |
| Engine patch 0002: replays draw the same frames every time (cosmetic randomness seeded, the timer's status steady) | `engine-patches/0002-reproducible-cosmetics.patch` |
| The Electric Bolt's distortion once per tick instead of per frame | `OpenRA.Mods.RA2/Projectiles/ElectricBolt.cs` |
| `CaptureFrames`, which holds a replay or the editor still at given ticks and saves a screenshot, its tests, and the parity test map | `OpenRA.Mods.YR/Traits/World/CaptureFrames.cs`, `OpenRA.Mods.YR.Tests/CaptureFramesTest.cs`, `mods/yr/maps/test/render-parity/` |
| Pixel comparison of OpenGL and Metal on a replay and in the map editor | `tools/testmaps/render_parity.py`, `tools/testmaps/run_test_map.py` |
| Engine patch 0003: `Launch.Editor=<map>` opens a map in the editor | `engine-patches/0003-launch-editor.patch` |
| Swift tests: the piece map, upload ring, textures, vertex buffers and shader reflection; on the GPU, the context's OpenGL behaviour, every blend mode drawn, every shader's names against the engine's | `platform/apple/metal/Tests/YRMetalTests/` |
| Metal by default in the dev app, OpenGL one argument away | `platform/macos/dev-app.sh` |
| The GPU's frame time in the engine's perf history as `render_gpu` | `OpenRA.Platforms.Metal/MetalGraphicsContext.cs` |
| Benchmark of both renderers on one replay, summarised whole and over windows of ticks | `tools/perf/renderer_bench.py`, `tools/perf/bench_summary.py` |
| The benchmark's late-game scene: four AIs for 12 minutes | `mods/yr/maps/test/perf-skirmish/` |
| The 12-minute replay under Metal's API validation | `tools/perf/metal_validation.py` |
| Delegation tool: reasoning effort, surviving power cuts | `tools/llm/delegate.py` |
| Decisions D-019 to D-029, and the delegation guide's machines, power cuts, linked LM Studios and lessons | `docs/DECISIONS.md`, `docs/LOCAL_LLM.md` |
| The frame's waits timed apart: for a free drawable (`flip_drawable`) and for the oldest command buffer in flight (`flip_gpu`), next to the GPU's own time (`render_gpu`) | `Context.swift`, `MetalGraphicsContext.cs` |
| Review fixes: a disposed texture or frame buffer refuses further use; a texture's old backing is replaced only once its copy is encoded; draws split over pieces without allocating; the scissor's scaling in a pure, tested function; the benchmark stops when a renderer falls back; `render_parity.py` reports a file error as a run that couldn't compare | `OpenRA.Platforms.Metal/`, `platform/apple/metal/Sources/YRMetal/`, `tools/perf/`, `tools/testmaps/` |
| The Electric Bolt's zaps kept in an array, so the order they draw from the random generator is fixed | `OpenRA.Mods.RA2/Projectiles/ElectricBolt.cs` |
| The frame interval that nothing set, removed (D-029) | `platform/apple/metal/`, `OpenRA.Platforms.Metal/` |
| How much of a milestone started as a local-model draft, measured from `git blame` and the saved drafts | `tools/llm/delegation_share.py` |
| Tests that reach the rest of `delegate.py`, `lmstudio_mcp.py` and the test-map runner | `tests/tools/` |
| CI shellchecks `fetch-engine.sh`, the one Mod SDK script we changed | `.github/workflows/ci.yml` |
| Every C API call drains an autorelease pool of its own, so the objects Metal autoreleases on the game's thread are freed each call (D-030) | `CAPI.swift` |
| Each render pass binds its state once and a draw sets only what changed; the Swift tests run under Metal's validation with its errors and warnings set to fail them (D-031) | `PassBindings.swift`, `Context.swift`, `build.sh` |
| `metal_validation.py` counts every line the system logs but Metal's banner, stops a game whose output passes 100 MB, and refuses a run that fell back to OpenGL or showed no frame in its window | `tools/perf/metal_validation.py` |
| The frames that reach the window, counted and logged when the context is disposed | `Context.swift`, `MetalGraphicsContext.cs` |
| The window's passes: a clear still pending at present reaches the window whatever is bound, and tests draw a window's passes into a layer of their own under validation (rows, scissor, fresh drawables, a hidden window, VSync and pacing) | `Context.swift`, `WindowPresenter.swift`, `Tests/YRMetalTests/WindowPassGPUTests.swift` |
| A disposed context refuses every call; the thread is checked where the engine calls in, as the engine's OpenGL platform does | `OpenRA.Platforms.Metal/` |
| The map editor benchmarked as well as the replay, a minute for each renderer | `tools/perf/renderer_bench.py`, `mods/yr/maps/test/render-parity/rules.yaml` |
| Decisions D-030 to D-032; an erratum for M1's benchmark | `docs/DECISIONS.md`, `docs/reports/M1.md` |
| A vertex buffer of no vertices, as OpenGL makes one: the engine asks for one when no voxel model loaded | `VertexBuffer.swift`, `CAPI.swift` |
| Tests of the refusals and fallbacks that coverage showed no test reached | `Tests/YRMetalTests/` |
| The validation tool refuses a run that showed fewer than nine in ten frames; the benchmark refuses two names for one renderer and times that aren't finite, and draws no memory slope through less than two minutes of readings | `tools/perf/` |

## Performance

Both renderers played the same 12-minute replay of four AIs on the perf-skirmish map (18,000
ticks), fullscreen on the MacBook Pro's display at 120 Hz, on AC power, with no build, test or
local model running on it, and with the display awake and unlocked throughout (checked every
30 s). The game was built from `9a8fb22` with uncommitted work, toward the commits that follow
it, in five of the renderer's source files (`Context.swift`, `Shader.swift`, `yrmetal.h`,
`NativeMethods.cs`, `MetalGraphicsContext.cs`), and the benchmark ran from an uncommitted
`renderer_bench.py`; `build/logs/m2b-acceptance-chain.log` lists the files, and the results are
in `build/bench/m2b-final`. The commits after `9a8fb22` don't change what a frame does on the
GPU: they count the frames shown, pace a game whose window is hidden (`5f37791`), check the C#
context's thread in fewer places, refuse every call through a disposed context (`91a9725`),
queue no destroy for a buffer the native layer refused (`9182455`), bind each shader stage the
same buffers by a rule that no longer reads `isUsed`, make a vertex buffer of no vertices,
change the tools and the parity map's editor session, and add tests and documents. The
benchmarks weren't run again on the final code ("Known gaps").

**M1's scene.** PLAN.md compares the renderers on M1's scene and a late game. M1's benchmark
replay turned out never to have played: the recording ends before its closing block, so the
engine stops at its incompatible-replay dialog, and M1's OpenGL figures were measured on the
menu behind that dialog (`M1.md` now says so). The first three minutes of the four-AI replay
take its place as the early game (D-032).

How to read the engine's series (`engine/OpenRA.Game/Game.cs`, `RenderTick`): `render` is one
whole frame on the game thread, waits included, and holds `render_world`, `render_widgets` and
`render_flip`. `render_prepare` is the exception: it isn't reset each frame, so each sample is
the sum over every frame drawn during one game tick. `tick_time` is one simulation tick.

**The frame (the acceptance).** Metal's frame matches OpenGL's in every window, paced or not.
Means, with p95 and p99, in milliseconds:

| `render` | OpenGL | Metal | Change |
|----------|-------:|------:|-------:|
| VSync on, whole replay | 8.56 (10.78, 11.82) | 8.49 (11.01, 12.14) | −0.8% |
| VSync on, early game (ticks 51–4500) | 8.55 (10.82, 11.92) | 8.54 (11.21, 12.24) | −0.1% |
| VSync on, late game (ticks 13501–18000) | 8.54 (10.64, 11.60) | 8.47 (10.71, 12.03) | −0.8% |
| VSync off, whole replay | 2.47 (4.97, 5.49) | 2.44 (4.83, 6.07) | −1.0% |
| VSync off, early game | 2.44 (4.94, 5.52) | 2.54 (5.11, 6.76) | +4.2% |
| VSync off, late game | 2.52 (5.00, 5.47) | 2.39 (4.76, 5.66) | −4.9% |

The early and late windows come from the same runs (D-032): the four AIs start from bare
construction yards, so the first three minutes are a small scene (17.6 batches a frame) and the
last three a large one (31.6). The means agree within 5% in every window, Metal ahead in
five of six. Metal's tails are a little longer: up to 0.4 ms at p95 and p99 with VSync on,
and up to 1.2 ms at p99 with VSync off, which is its wait for a drawable (below).

**Where the time goes.** The renderers split the same frame differently:

| VSync on, whole replay | OpenGL | Metal |
|------------------------|-------:|------:|
| `render_prepare`, per frame (about 4.8 frames a tick at 120 Hz) | 0.23 | 0.32 |
| `render_widgets` | 1.17 | 0.73 |
| `render_flip` (Metal: waiting for a drawable, which paces it) | 0.07 | 7.26 |
| `render_gpu` (Metal only: the GPU's own time, p99) | | 2.29 (3.86) |
| Process CPU, mean | 46.0% | 33.1% |
| Whole GPU busy, mean | 61.0% | 55.7% |

OpenGL hands every call to a render thread of its own (`ThreadedGraphicsContext`) and waits for
it inside the frame; Metal encodes on the game thread, by design ("Threading" in the design
note). So Metal does more on the game thread before the frame (preparing it includes encoding
the voxel passes) and less after it (the widgets), and the process as a whole uses 28% less
CPU and less GPU (with VSync off, 16% less CPU: 60.5% against 71.8%). With VSync off, OpenGL's swap returns at once while Metal waits about
1.7 ms a frame for a drawable, which the window server frees at the display's rate: the frames
OpenGL draws beyond that are never shown, and the frame time is the same.

**The simulation is slower under Metal.** `tick_time`, the same simulation code on the same
thread, means in milliseconds:

| `tick_time` | VSync off | VSync on |
|-------------|----------:|---------:|
| OpenGL | 0.75 | 1.70 |
| Metal | 1.46 | 2.06 |

A tick stays inside its 40 ms budget either way, so the game plays the same: with VSync on,
p99 is 5.28 ms under OpenGL and 6.28 ms under Metal, and the slowest tick of any run took
33.8 ms.
The cause isn't proven. OpenGL's own ticks more than double between VSync off and on, so how
long the game thread waits between ticks moves the simulation's speed on this machine; and
encoding on the game thread puts the renderer's working set in the caches the next tick needs.
Both fit; telling them apart needs the CPU's counters (cycles, instructions, cache misses per
tick) under Instruments, which is in "Known gaps".

**The map editor**, a still scene of the parity map (`renderer_bench.py --editor
render-parity`, one minute each):

| `render` | OpenGL | Metal | Change |
|----------|-------:|------:|-------:|
| VSync on | 8.53 (10.72, 11.75) | 8.56 (11.34, 12.40) | +0.3% |
| VSync off | 2.60 (5.21, 5.89) | 2.62 (5.62, 7.92) | +0.7% |

The same picture: equal means, Metal's tail up to 0.7 ms longer paced and 2 ms at p99
unpaced, again waiting for a drawable.

**Memory.** `ps` shows Metal's game larger in both scenes: by about 110 MB with VSync on
(599 against 710 MB on average in the skirmish, 562 against 669 MB in the editor) and by 83
to 85 MB with it off (601 against 684, 560 against 645). Both grow slowly, and neither
faster: the skirmish's slopes after its first minute are +6.3 MB a minute (OpenGL) and +10.2
(Metal) with VSync on, and +9.6 and +2.2 with it off. On Apple silicon the GPU's
memory is the process's own, and `ps` counts only part of it, so the editor scene was also
measured with `footprint`, which is what macOS charges the process under memory pressure
(`build/bench/m2b-memory`):

| Editor, 30 s in | OpenGL | Metal | Change |
|-----------------|-------:|------:|-------:|
| Footprint | 1,618 MB | 1,677 MB | +3.6% |
| Graphics memory, mapped and unmapped | 1,160 MB | 1,324 MB | +164 MB |
| Everything else | 458 MB | 353 MB | −105 MB |

Metal holds 164 MB more graphics memory, and the process 105 MB less of its own: OpenGL's
driver keeps CPU-side copies (52 MB of large allocations against Metal's 15 MB). Where the
extra graphics memory goes isn't broken down yet; see "Known gaps".

## Verification

Each suite's final run is logged in `build/logs/` as `m2b-final-*.log`, headed by the commit
it ran on, anything uncommitted outside `docs/`, and the Metal validation variables set. They
ran on `717ba8f`, after review pass 5 had the branch rebased onto M2's merge `54a8bf0` (its
B1); `build/logs/m2b-rebase-map.txt` pairs each of the 127 earlier commits with its new one,
and the logs from before the rebase, such as the benchmarks' and the validation replays',
name the old commits.

- **Swift:** 223 tests pass, built with warnings as errors and run on the Mac's GPU by
  `build.sh test`, which sets Metal's validation to fail a test on any error or warning
  (`m2b-final-swift-tests.log`, whose header quotes the variables it sets).
  Besides the piece map, upload ring, textures, vertex buffers and shaders, they check:
  - the context's OpenGL behaviour (clears, passes, scissor, depth, reading back);
  - every blend mode, drawn and compared with OpenGL's equation;
  - every shader's uniforms, textures and vertex layout against the engine's C# bindings,
    and that each shader function declares only what it reads;
  - the C API itself, called as the engine calls it, refusing bad sizes, NULL handles and
    a framebuffer's own texture, each reported once;
  - that every C API function runs in an autorelease pool of its own (D-030);
  - the window's passes, drawn into a `CAMetalLayer` of their own: rows, scissor, fresh
    drawables, a hidden window, VSync and the count of frames shown. That layer is in no
    window, and the tests read it back, which the game's layer doesn't allow
    (`framebufferOnly`), so the game's own window pass is checked by the validation replay
    below.

  Line coverage of `Sources/YRMetal` is **97.6%** (2,686 of 2,752 lines, `swift test
  --enable-code-coverage --no-parallel` under the same validation settings,
  `m2b-final-swift-coverage.log`). Review pass 4 found twelve reachable paths no test ran;
  they and three more now have tests (`e0f8173`, `b0605a8`), and pass 5 one more
  (`ab31d85`, `717ba8f`). The 66 lines no test reaches are:
  - the paths Metal takes only when it fails: no device, command queue, encoder, buffer,
    texture, sampler, depth state, reflection or memory; a command buffer the GPU failed; a
    buffer the C API couldn't make;
  - preconditions and asserts that stop the process;
  - the retry of a compare-and-exchange, which needs two threads to collide;
  - presenting with no presenter, which can't happen by design, or with no drawable;
  - the private storage mode for GPUs older than Apple's 7th family;
  - two fallbacks in the shader reflection that none of the engine's shaders reaches.
- **C#:** 125 NUnit tests in `OpenRA.Platforms.Metal.Tests` and 38 in `OpenRA.Mods.YR.Tests`
  pass (`m2b-final-metal-csharp-tests.log`, `m2b-final-yr-tests.log`). `make check` is clean
  (`m2b-final-make-check.log`), and every project builds with warnings as errors. Coverage
  isn't measured: the engine's SDK has no coverage collector, and adding one is a NuGet
  download Wenbo hasn't approved. Mutation tests stand in for it:
  - 8 mutants of the uniform packing, one of them a bug a draft really had (`b57b519`). Its
    tests were written from the specification and never saw the implementation;
  - 10 mutants of the P/Invoke declarations, at least one per check: parameter counts, C
    bools that cross as one byte, and the shared structs' field offsets and sizes
    (`197d5fd`);
  - 48 mutants of the thread and disposed-object checks, each removing one check. 47 fail
    their own test (`DisposedHandleTests` and the `Every…FromAnotherThreadThrows` tests);
    the 48th, the disposed context's handle guard, crashes the test host with a
    use-after-free, which fails the run as well. The first run of these mutants found ten
    checks that could never fire, because every path to them passed a checked member first,
    and nine context members and the frame buffer with no off-thread test. The duplicates
    are gone, so each check sits where the engine calls in, as in the engine's OpenGL
    platform, and every member has its test (`9f0aba9`).

  Every mutant makes the run fail.
- **Python:** 969 tests pass (`m2b-final-pytest.log`; 1 skipped: a case-sensitive file-name check that the Mac's
  file system can't run). Coverage: `tools/perf` 99.4%, `tools/testmaps` 99.6%, `tools/llm`
  98.9%, and `tools/import` 99.7%. Each file misses only its `__main__` line, except
  `lmstudio_mcp.py` (88%): its fallback for an older MCP package and its `run()`. `ruff
  check`, `ruff format --check` and `mypy --strict` are clean.
- **Shell and YAML:** `shellcheck` is clean on every script we wrote or changed, CI's new
  check of `fetch-engine.sh` included, and `make check-scripts` passes. `make test` and
  `./utility.sh --check-yaml` lint both test maps' YAML (`m2b-final-scripts.log`,
  `m2b-final-yaml.log`).
- **Every part on its own:** after the rebase, each stacked part was checked out at its own
  last commit into a scratch folder, given its own native library, and built with warnings
  as errors, and its NUnit and Python tests pass there. Each part's logs are in
  `build/logs/m2b-parts/<part>-<commit>/`. Its Swift tests pass under Metal's validation
  with errors and warnings set to fail them, as parts 8 and 9 run them, in every part but 4
  to 7: those stop at the first pass whose constants (buffer 2) are bound to a stage that
  doesn't read them, which D-031 ends in part 8 (`6bc654f`). Their Swift tests pass as their
  own `build.sh test` runs them, without validation.
- **Pixels:** see "Acceptance". I looked at the Metal frames myself: the skirmish capture
  at tick 330 shows the bases, units, ore, an explosion and the observer UI, and the editor
  capture shows the terrain, the tile palette and the minimap, with nothing missing, black
  or garbled. The frames are in `build/render-parity/`; they show the game's art, so they
  aren't committed (hard rule 1).
- **API validation:** `tools/perf/metal_validation.py` plays the 12-minute replay with
  `MTL_DEBUG_LAYER=1`, counts every line the system logs but Metal's banner, and fails a run
  that logged any, fell back to OpenGL, or showed fewer than nine in ten of its frames in its
  window. Its runs:
  - before D-031: 3.9 million warnings in its first 70 seconds, when it was stopped, nearly
    all a sampler, texture, scissor, pipeline or depth state set again on a draw although the
    pass already had it. Each pass now binds its state once (D-031);
  - after D-031, behind a locked screen: no message;
  - on the benchmarks' build of `9a8fb22`, with the display awake and unlocked throughout
    (checked every 30 s): no message. That build didn't count frames yet, so that they
    reached the window is inferred from the display's state;
  - on a later build, behind a locked screen: 589,102 frames, no message, and none shown in
    the window, so the tool exits 2 for this run, as it should;
  - on the final code (`840dde7`), with the display awake and unlocked throughout: no
    message, and 86,709 of the 86,711 frames drawn reached the window
    (`m2b-validation-rerun.log`, with the display's state every 30 s in
    `m2b-validation-rerun-screen.log`).
- **CI:** `.github/workflows/ci.yml` runs on Linux for each PR: the mod build, `make check`,
  YAML and rule lint, ruff, mypy, pytest and shellcheck. Its results are on the PRs; this
  report claims none. CI has no Mac, so the Swift package, its GPU tests and the Metal
  platform's native tests run only on this Mac (see "Known gaps").

## Independent review

The `code-reviewer` subagent reviewed the full branch diff against §7a with fresh context.

**Pass 1: changes required.** Two blocking findings and a list of others. Every one is
fixed or answered:

| # | Finding | Fix |
|---|---------|-----|
| B1 | A disposed texture or frame buffer still passed its handle to native code, where the Swift object was already freed: a use-after-free the design note said couldn't happen | Each member of `MetalTexture` and `MetalFrameBuffer` throws `ObjectDisposedException` after `Dispose`, as the buffers already did, and the context's `Dispose` checks its thread like every other member (`b8ac4d7`) |
| B2 | `renderer_bench.py` would report OpenGL's numbers as Metal's if Metal fell back to OpenGL at start | Each run's log is checked for the engine's fallback line before its numbers are loaded, and the benchmark stops with exit code 2; tested with fake logs (`db3d7d9`) |
| N1 | The frame-cap pacing API (`yrm_context_set_frame_interval`) was documented but nothing called it | Removed, with the claims in the design note. A capped frame rate is the engine loop's job (`5d15ef6`, D-029) |
| N2 | The design note had drifted from the code: alignment, file names, function names, `@_cdecl` | Brought in line; the switch to `@c @implementation` recorded as D-028 (`4968d56`) |
| N3 | No test of the scissor's scaling; no GPU test of indexed draws split across pieces, `copy(into:)`, the early fold, or destroying the bound framebuffer | The scissor arithmetic is a pure function with tests (`a9d99c6`); `ContextPathGPUTests` covers the four GPU paths (`39fe154`) |
| N4 | CI never builds the Swift code, and doesn't shellcheck `fetch-engine.sh` | `fetch-engine.sh` is shellchecked (`9e9cf5e`). A macOS CI runner is Wenbo's call: see "Known gaps" |
| N5 | The two patches' descriptions said "unchanged" and "behaves as before" where they don't | Each description now says exactly what changes, and D-022 says how the generators are seeded either way (`f2dbd42`) |
| N6 | The Electric Bolt drew random numbers while iterating a `HashSet`, so the frames depended on its enumeration order | The zaps are an array (`7fe1c71`). The reviewer also noted a pre-existing upstream bug: `PlayerColorZaps` never adds zaps, because `colors.Append(...)` discards its result. It is upstream's code and changes how the weapon looks, so it is left for upstream |
| N7 | Splitting draws over pieces allocated arrays on every batch | No allocations on that path (`c53b2e2`); a test checks that a piece map hands nothing over twice (`6d5293e`) |
| N8 | `render_parity.py` let an `OSError` end in a traceback with exit code 1, which means "the frames differ" | Reported as exit code 2, "couldn't compare" (`d808169`) |
| N9 | `copy(into:)` renamed the destination texture before it had a blit encoder | The backing is replaced only once the copy is encoded (`68f2120`) |
| N10 | STATUS.md was stale and had no Swift toolchain row; the perf map, D-027 and a runner change were uncommitted | STATUS.md is updated with the M2b tasks and toolchain; the map and D-027 are in `9a8bd8e` |

**Pass 2: changes required.** One blocking finding and nine others. Every one is fixed or
answered:

| # | Finding | Fix |
|---|---------|-----|
| B1 | `metal_validation.py` could pass a run in which Metal fell back to OpenGL | The fallback check is shared by both tools, and a fallen-back run exits 2; tested (`4435f39`) |
| N1 | The autorelease-pool test only scanned `CAPI.swift`, and the C API had no behavioural tests | The test reads the function names from `yrmetal.h` and requires each whole body inside one pool (`1d72993`); the `CAPI*Tests` suites call the C API as the engine does. The reviewer's three mutants of the pools are all caught |
| N2 | A failed Metal start leaves its SDL window behind | Answered, not changed (D-019): the OpenGL fallback's profile probe calls `SDL_Quit`, which destroys every window (`ca571d5`) |
| N3 | The disposed-handle guards had no tests | `DisposedHandleTests` (`9d2503f`) |
| N4 | The design note and decisions had drifted | Brought in line (`ca571d5`, `3655ff5`) |
| N5 | `metal_validation.py` caught only `FileNotFoundError` | It catches `OSError`; tested (`4435f39`) |
| N6 | A frame buffer whose constructor threw made its finalizer throw | `Dispose(false)` is null-safe; `FrameBufferFinalizerTests` (`9d2503f`) |
| N7 | The RSS growth slope used the sample index and included the map's loading | Measured times, and readings from the first minute on (`4435f39`) |
| N8 | `Texture.setFloatData` allocated an array every frame | The buffer is kept and only grown; tested (`4f163ff`) |
| N9 | Upstream's `ElectricBolt` discards `colors.Append(...)`'s result | Left for upstream: it is their code, and fixing it changes how the weapon looks |

**Pass 3: changes required.** The reviewer found no defect in the code. Both blocking
findings were about the acceptance evidence:

| # | Finding | Fix |
|---|---------|-----|
| B1 | The window's pass, which every frame ends in, was never checked by Metal's validation: the validation replay ran behind a locked screen, and no Swift test drew into the window | The replay ran again under validation with the screen unlocked and the window showing (see "Verification"). The context now counts the frames that reach the window and logs the count, and `metal_validation.py` refuses a run that showed none (`3efc151`, `1d31d7a`). `WindowPassGPUTests` draws the window's passes into a layer of its own under validation: rows, scissor, fresh drawables, a hidden window, VSync and the count (`06967c8`, `9a8fb22`, `3efc151`). Pass 4 found that replay's frames uncounted and its build uncommitted; see its B1 |
| B2 | The benchmarks predated D-031 and the review fixes, and the M1 baseline scene had no Metal run | Every benchmark ran again on `9a8fb22`: the four-AI replay with VSync on and off, and the map editor, a minute for each renderer (`c5abe45`, `ffa5d92`). M1's replay couldn't run with either renderer: the recording was never finished, so the engine stops at its incompatible-replay dialog, and M1's OpenGL figures were the menu behind it. The first three minutes of the four-AI replay are the early game now (D-032, `ee6ca7a`) |
| N1 | Two thread-check tests passed with the check removed: other refusals throw the same exception type | `AssertRefusedOffThread` checks the thread check's own message, and the two calls are now valid ones (a model shader's matrix; a draw with a shader and buffer bound) (`13da14d`; and each check moved to where the engine calls in, `9f0aba9`) |
| N2 | A missing `libyrmetal.dylib` skipped about 100 tests on macOS | It fails them on macOS, where `make` builds it (`8b5e3d3`) |
| N3 | The design note's test list and `common.metal`'s comment had drifted | Both brought in line (`f344ba7`, `ff8ceb2`) |
| N4 | Vertex-buffer range tests were split over two fixtures, and one test repeated another's asserts | The range tests moved to `MetalBufferTests` (`91a9725`). The off-thread dispose test keeps its asserts: they check that a dispose from another thread takes effect at once, although the native release waits for the next frame, which the on-thread test doesn't |
| N5 | The shader reflection honoured `isUsed` for the pass constants only | A stage is bound everything it declares, and `ShaderReflectionTests` requires every program to read all it declares, so validation can't find an unread binding. Dropping unread uniform blocks at run time instead would have made the engine's calls on those uniforms throw, where OpenGL ignores them (`f344ba7`) |
| N6 | `ElectricBolt` (pass 2's N9) | Still left for upstream |

**Pass 4: changes required.** One blocking finding and eleven others, again mostly about the
evidence. Every one is fixed or answered:

| # | Finding | Fix |
|---|---------|-----|
| B1 | The report said tests drew into "a real window", but `WindowPassGPUTests` draw into a `CAMetalLayer` in no window, which they read back and the game's layer can't be; so no validated run showed the final code's window pass, and the `9a8fb22` replay's frames were never counted, on a binary built from an uncommitted tree | The replay ran again under validation on the final code with the display awake and unlocked: no message, 86,709 of 86,711 frames shown (`build/logs/m2b-validation-rerun.log`). The tests are described as what they are, and the earlier run's limits are stated ("Verification") |
| N1 | The benchmarks and the pixel comparison were credited to `9a8fb22`, but ran on a build of its tree with uncommitted changes and an uncommitted `renderer_bench.py` | Stated under "Performance" and "Acceptance", with the files listed in the chain's log; a rerun on the final code is in "Known gaps" |
| N2 | Figures that didn't match the data: tick p99 (5.28 and 6.28 ms with VSync on, not under 5), memory growth (both grow, 2 to 10 MB a minute), the CPU saving (28% with VSync on and 16% off, not a quarter), Metal's extra memory with VSync off (83 to 85 MB), the 48th mutant (it crashes the run rather than failing a test), the frame-time row's unqualified ✅, a coverage figure from a parallel run, and old test counts | Corrected from the benchmark outputs and the final runs' logs |
| N3 | Coverage showed twelve reachable paths no test ran, though the report called every unreached line a Metal failure, a precondition or a contended retry | A test for each (`e0f8173`), three more found while sorting the rest (`b0605a8`), and the remaining 67 lines listed by kind ("Verification") |
| N4 | The delegation tally was off: 0145r and 0150r counted as rejected though edited, 0141r and 0163r left out, 0183 counted twice, and the excluded tasks unnamed | Recounted from the trailers and `.delegation/log.jsonl` ("Delegation") |
| N5 | The benchmark drew memory slopes through a few seconds of the one-minute editor sessions | No slope through less than two minutes of readings (`ad2d222`) |
| N6 | The validation tool passed a run that showed a single frame | It requires nine in ten frames shown (`656d021`) |
| N7 | STATUS.md's machine rows disagreed with the report and `LOCAL_LLM.md`; "Metal doesn't block there" rested on no game run; and the parts' branches aren't deleted on merge, so GitHub wouldn't retarget the next part | The tables agree; the claim cites the hidden-window pacing tests (`5f37791`); "Pull requests" says to delete each part's branch once it has merged |
| N8 | The CI paragraph claimed results | It says what CI runs and claims no result |
| N9 | Several results had no saved log | Each final run's log is in `build/logs/` and named where it is cited |
| N10 | A vertex buffer of no vertices was refused, where OpenGL makes one and the engine asks for one when no voxel model loaded | It is made, its base holding one vertex no write or draw reaches (`840dde7`) |
| N11 | M1's report committed three screenshots of the game, which show its art (hard rule 1) | Removed from `m1-stock-ra2` (`57fc309`). That left them in M2's tree and every M2b commit's, which pass 5's B1 found and fixed |

**Pass 5: changes required.** One blocking finding and five others. Every one is fixed or
answered:

| # | Finding | Fix |
|---|---------|-----|
| B1 | M1's screenshots, removed from `m1-stock-ra2`, were still in the trees of `m2-yr-skeleton` and of every M2b commit, so pushing the parts would publish them again (hard rule 1); and pass 4's N11 and STATUS.md said they were out of the repository | `m1-stock-ra2` merged into `m2-yr-skeleton` and pushed (`54a8bf0`), and this branch rebased onto that merge before any of it was pushed. Each of the 127 commits kept its message, but for the report's (`986397d`), whose two mentions of part 8's last commit now name the new one, and its tree differs from the old one only in M1's report and its screenshots folder; `build/logs/m2b-rebase-map.txt` pairs the old and new commits. The screenshots stay in the published history of `m1-stock-ra2` and `m2-yr-skeleton` (`5ec32e4`): keeping them out of `main`'s history needs squash merges of M1, M2 and M2b's parts, or a rewrite, which is Wenbo's call. N11 and STATUS.md say so |
| N1 | The delegation table left out 0141r, 0145r, 0150r and 0163r, so it didn't add up to the 172 tasks counted | Added to their commits' rows (`23792ec`, `1bd2b84`, `e561934`). With the five tasks that ended before any commit, the table now adds up to 172, and it says which two bug hunts it also lists |
| N2 | `Context.swift`'s refusal of shaders without the clear quad was a reachable line no test ran, of none of the kinds the report listed | A test for it (`ab31d85`, `717ba8f`), which fails when the guard stops checking either function; 66 lines are now unreached |
| N3 | Parts 4 to 7 had no log of a passing Swift run: their runs under validation exited 1 | Every part checked again after the rebase, with its logs in `build/logs/m2b-parts/`. Parts 4 to 7 run their Swift tests both ways, and "Verification" says where validation stops them |
| N4 | The pytest log had no header, and the Swift count came from the coverage run, whose log didn't show the validation variables | Every final log starts with its commit, what is uncommitted outside `docs/`, and the `MTL_*` variables set. The Swift count comes from `build.sh test`, and coverage from a run of its own |
| N5 | Part 9's line count was off, and the list of what follows `9a8fb22` left out the hidden-window pacing, the disposed context's refusals and the refused buffers' destroys | Both corrected ("Performance", "Pull requests") |

**Pass 6: approved, no blocking findings.** Its five one-line corrections are made: the
Swift test count in the Summary, the test share measured at the final commit, part 9's
commit count, the report commit whose message now names part 8's new commit, and a word in
part 1's PR body. Its summary:

> **Independent review (code-reviewer, pass 6, on `8e1279a`): approved, no blocking
> findings.** Six passes reviewed the full branch diff against CLAUDE.md §7a with fresh
> context. In the last two, the reviewer traced the report's figures to their evidence: the
> benchmark outputs, the validation replay's logs, the test and coverage logs, and the
> delegation trailers and log. They match. The rebase that took M1's screenshots out of the
> stack was checked pair by pair: each of the 127 commits keeps its tree apart from M1's
> report, and no part carries game data. The last code changes, a vertex buffer of no
> vertices and tests of the clear quad's refusal, are correct and catch their mutants. The
> open items are those under "Known gaps": the benchmarks weren't rerun on the final code,
> the extra graphics memory isn't broken down yet, and there is no macOS CI.

## Delegation

210 tasks went to six local models on three Macs: a build of Qwen4 35B-A3B with a 131K
context on this MacBook Pro; Qwen4 35B-A3B, Qwen3.6 27B and Granite 4.2 30B with 8K on the
second MacBook Pro; and Gemma 4 26B and Gemma 4 E4B with 8K on the Mac mini.

- **Code and tests: 172 tasks.** 154 were done in one round, 17 in two, one in three.
  Outcomes: 27 accepted as drafted, 115 edited, 7 rewritten, 23 rejected. Every accepted
  line was reviewed, built and tested first, and most test drafts were also checked against
  mutants of the code they test. The table below lists them by commit, from each commit's
  `Delegated-To` trailers, with two bug hunts whose findings a commit fixed (0190, 0239). Three have no trailer: 0076's Lua script went into `9a8bd8e`
  without one, so the share figures don't count its lines, and 0183 and 0188 ran out of
  tokens on the test `b985206` adds. Five more ran out of tokens or were replaced by a
  narrower task before any commit (0086, 0087, 0087a, 0097, 0150), and count as rejected.
- **Bug hunts: 26 tasks**, below the table.
- **Documentation: 12 tasks** (0081, 0082, 0082a, 0082c, 0083, 0084, 0088, 0117 to 0121)
  drafted STATUS.md rows, decision D-027, two of this report's sections and PR bodies.
  What I used of them I edited, and the share figures count no documentation.

**Share.** `tools/llm/delegation_share.py 54a8bf0` measures it from `git blame` and the saved
drafts: **43%** of the counted code lines (2,539 of 5,951) and **54%** of the test lines
(3,890 of 7,138) started as a local-model draft. That is short of CLAUDE.md's 70%:

- the renderer's core (the context's passes and pieces, D-031's pass state, the C API's
  contract) was design work I wrote myself, and the models drafted around it;
- two of the three Macs run 8K contexts, and at high reasoning effort 69 of the 178 runs on
  them ran out of tokens, against 3 of 51 on the 131K slot, so I wrote or finished those
  (below). Runs are counted from `.delegation/log.jsonl`, retries included, for every M2b
  task from 0031 to 0255; four (0141r, 0163, 0179, 0201) logged no run. M2's 0039 and 0047
  and M3's tasks (0207 to 0214, 0216, 0217, 0222 to 0227, 0234 to 0236, 0238, 0240, 0242,
  0243, 0247, 0248, 0252 to 0254, 0256 and 0257, with their lettered parts) aren't counted.

**Failure patterns**, most frequent first:

1. **Out of tokens on 8K.** At high reasoning effort an 8K slot finishes a task only when
   its answer is short and there is little to work out. Where the reasoning held usable code
   I took it from there; otherwise I wrote the file. Task specs got shorter and narrower over
   the milestone, which helped the 131K model more than the 8K ones.
2. **Comments that invent their reasons**, such as "a resized window makes new vertex
   buffers" or "the names come from rules and trait defaults". Every such comment was
   rewritten in review, so each one states the engine's real need.
3. **NUnit slips:** a whole file of tests without `[Test]`, and `[Test]` beside
   `[TestCase]` or `[TestCaseSource]`, which adds a case without arguments.
4. **Wrong expectations**, such as a quad test that expected black before anything was
   drawn, or a test of a cache that couldn't tell a cache from none. Mutants caught these.
5. **My own spec slips:** two specs asked for tests the context-level suites already had,
   and those were dropped at review.
6. **A model swapped mid-draft** on the second MacBook Pro ended two tasks with "server is
   shutting down".

Twenty-six tasks were bug hunts over the renderer's sources and tools rather than code. Four
found real defects, and each was fixed test first:

- **0190** (Qwen 35B, 131K slot; the context): a window clear still pending when the frame
  ended with a framebuffer bound was dropped, where OpenGL clears the window whatever is
  bound (`06967c8`, with the `Presenter` seam that let a test see it); and a pass that failed
  to open spent its pending clears (`7f02177`). Its third finding, a wrong upload byte
  count, misread what `write` returns.
- **0197** (Qwen 35B, 8K; the C# context's deferred releases): a call after the context's
  `Dispose` reached the freed native context, now refused (`91a9725`; 0200 drafted
  the fix). Its other two claims didn't hold: buffers are unbound when their release runs, a
  shader can't be disposed, and the queued releases are native destroys, which report
  problems instead of throwing.
- **0239** (Qwen 35B, 131K slot; the C# context and its resources): a vertex or index buffer
  whose constructor threw was still finalized, and queued a destroy that reached the native
  layer with a NULL handle, logged there as the engine's misuse (`9182455`). Its other three
  claims didn't hold: the primitive type casts straight across (the engine's `TriangleList`
  is 2, as the header's), destroying a bound frame buffer is safe (the native destroy unbinds
  it first), and the message loop can't spin (the native call never returns a negative
  length).
- **0244** (Qwen 35B, 131K slot; the benchmark and validation tools): `renderer_bench.py`
  compared its two renderers' names as text, but the engine finds a platform's library
  whatever the name's case, and both runs log under one prefix, so `--reference Default
  --candidate default` compared OpenGL with itself; and a NaN or infinite time passed its
  checks (`14124e2`; 0249 drafted the fix). Its other claim, that `ioreg`'s GPU figure is
  never matched, didn't hold: this Mac's `ioreg` prints the key with no spaces around `=`.
- **0191, 0192, 0193, 0194, 0196** (8K slots; the upload ring, vertex buffers, GPU progress
  and reports, frame and index buffers, textures) ran out of tokens. What their reasoning
  reached was either "correct" or a claim that didn't hold: a `Double`'s precision for GPU
  times, which stays under a nanosecond after weeks of uptime, or a frame buffer's texture
  getter after disposal, which OpenGL's has too and whose texture refuses every use.
- **0201, 0205, 0206, 0218 to 0221, 0228 to 0233, 0241, 0245, 0246 and 0255** (the C#
  context, the window presenter, the uniform packing, the piece map, vertex buffers, handles
  and blend modes, GPU progress and reports, the validation verdict, the context's disposal,
  pass bindings, the upload ring, textures, the shaders' reflection, the shader programs, and
  the fix for a vertex buffer of no vertices) found nothing. 0201's server returned no
  answer, and the rest ran out of tokens while tracing. Their claims didn't hold: the layer's VSync never
  set at start (`CAMetalLayer` starts with it on, as the presenter does, and the engine sets
  it from its settings), a `float3` uniform's unwritten padding, two about vertex buffers
  that misread the piece map, a frame's GPU time summed into the wrong frame (a queue runs
  its command buffers in the order they were committed), a release racing the
  context's disposal (only an SDL call runs between them, and a release from another thread
  only queues), `NSScreen` having no `maximumFramesPerSecond` (it has had it since
  macOS 12), and a `bool` uniform the engine couldn't set (it sets two, such as
  `EnableDepthPreview`, through `SetBool`).

| Commit | Tasks (model, rounds, outcome) |
|---|---|
| `359f08a` platform/apple/metal: the engine's shaders in MSL; reflection and blend modes | 0031 (Qwen 35B, 131K, 1, edited); 0032 (Qwen 35B, 131K, 1, edited); 0033 (Qwen 35B, 131K, 1, edited); 0036 (Qwen 35B, 131K, 1, edited) |
| `30fee03` platform/apple/metal: upload ring for writes the GPU may still read | 0034 (Qwen 35B, 131K, 1, edited); 0035 (Qwen 35B, 131K, 1, edited) |
| `524e5f1` platform/apple/metal: textures that rename instead of stalling; framebuffers | 0037 (Qwen 35B, 131K, 1, edited); 0040 (Qwen 35B, 131K, 1, edited) |
| `495461c` platform/apple/metal: vertex buffers with pieces; quad index buffers | 0038 (Qwen 35B, 131K, 1, edited); 0041 (Qwen 35B, 131K, 1, rewritten) |
| `55ca706` platform/apple/metal: the C API | 0042 (Qwen 35B, 131K, 2, edited) |
| `7a80136` OpenRA.Platforms.Metal: the project and its P/Invoke declarations | 0043 (Gemma 26B, 8K, 3, edited) |
| `28d8cfa` OpenRA.Platforms.Metal: pack the engine's uniforms into Metal's blocks | 0049 (Gemma 26B, 8K, 2, edited) |
| `53dbc9d` OpenRA.Platforms.Metal: the platform, its context and resources | 0044 (Gemma 26B, 8K, 2, edited); 0045 (Qwen 35B, 131K, 2, edited); 0046 (Gemma 26B, 8K, 2, edited); 0048 (Gemma 26B, 8K, 2, edited); 0050 (Gemma 26B, 8K, 2, edited); 0052 (Gemma 26B, 8K, 1, edited); 0053 (Gemma 26B, 8K, 1, edited) |
| `4289b0e` platform/apple/metal: build and install the native layer from make | 0055 (Gemma 26B, 8K, 2, edited) |
| `b57b519` OpenRA.Platforms.Metal.Tests: test the uniform packing | 0051 (Qwen 35B, 131K, 2, edited) |
| `197d5fd` OpenRA.Platforms.Metal.Tests: hold the P/Invoke declarations to the C header | 0054 (Qwen 35B, 131K, 2, edited) |
| `952654d` OpenRA.Mods.YR: add CaptureFrames for the renderer parity map | 0056 (Gemma 26B, 8K, 2, edited) |
| `decd298` yr/maps: add the renderer parity test map | 0057 (Qwen 35B, 131K, 1, edited) |
| `f674649` tools/testmaps: compare renderers with render_parity.py | 0058 (Qwen 35B, 131K, 2, edited); 0059 (Gemma 26B, 8K, 2, edited); 0060 (Qwen 35B, 8K, 2, edited); 0060c (Qwen 35B, 8K, 1, edited); 0061 (Gemma 26B, 8K, 2, rewritten) |
| `0df6184` tools/llm: survive power cuts in delegate.py | 0062 (Qwen 35B, 131K, 1, edited); 0063 (Qwen 35B, 8K, 1, edited) |
| `4ecbade` platform/apple/metal: test the blend table against OpenGL's | 0064 (Gemma 26B, 8K, 2, accepted) |
| `55373ef` platform/apple/metal: check the renderer's OpenGL behaviour on the GPU | 0066 (Qwen 35B, 131K, 1, edited) |
| `4f4082a` platform/apple/metal: check every shader against the engine's names | 0067 (Gemma 26B, 8K, 2, edited) |
| `c0fd5af` platform/macos: draw the dev app with Metal by default | 0068 (Qwen 35B, 8K, 1, edited) |
| `0dd4541` OpenRA.Mods.YR: capture the map editor for the parity check | 0071 (Gemma 26B, 8K, 1, edited) |
| `ea7dbe7` tools/testmaps: compare the map editor's frames with --editor | 0072 (Qwen 35B, 8K, 1, edited); 0073 (Gemma 26B, 8K, 1, rewritten) |
| `90511e1` platform/apple/metal: draw every blend mode and compare it with OpenGL's | 0065 (Qwen 35B, 131K, 1, edited) |
| `e661d45` tools/perf: benchmark both renderers on one replay with renderer_bench.py | 0069 (Qwen 35B, 131K, 1, edited); 0070 (Gemma 26B, 8K, 1, edited); 0075 (Gemma 26B, 8K, 1, rewritten) |
| `9554da0` docs/design: bring the Metal renderer's note up to date with the code | 0074 (Qwen 35B, 131K, 1, edited) |
| `0db1be7` tools/perf: summarise a window of game ticks with bench_summary --ticks | 0077a (Gemma E4B, 8K, 1, edited); 0077b (Qwen 35B, 8K, 1, accepted); 0078 (Qwen 35B, 8K, 1, edited); 0079 (Qwen 35B, 8K, 1, edited) |
| `f549eb5` docs: five model slots, a token cap at the window, and later M2b's lessons | 0080 (Qwen 35B, 8K, 1, accepted) |
| `ab2c431` tools/perf: play the replay under Metal's API validation with metal_validation.py | 0085 (Qwen 35B, 8K, 1, edited); 0086a (Qwen 35B, 8K, 1, accepted); 0086b (Qwen 35B, 8K, 1, edited); 0087b (Qwen 35B, 8K, 1, edited) |
| `39fe154` platform/apple: test draws across pieces, copies and forgetting on the GPU | 0089 (Qwen 35B, 131K, 1, edited) |
| `db3d7d9` tools/perf: stop the benchmark when a renderer falls back to another | 0090 (Qwen 35B, 8K, 1, edited) |
| `d808169` tools/testmaps: report a file error in render_parity as a run that could not compare | 0093 (Gemma 26B, 8K, 1, edited) |
| `c53b2e2` platform/apple: split draws over pieces without allocating | 0094 (Qwen 35B, 131K, 1, edited) |
| `a9d99c6` OpenRA.Platforms.Metal: scale the scissor in a pure function with tests | 0091 (Granite 30B, 8K, 1, rejected: no answer within 8K); 0091r (Qwen 35B, 131K, 1, edited) |
| `b8ac4d7` OpenRA.Platforms.Metal: refuse to use a texture or frame buffer after Dispose | 0095 (Gemma 26B, 8K, 1, rewritten: no answer within 8K) |
| `3a78b9b` Metal: report each frame's waits for a drawable and for the GPU | 0099 (Qwen 35B, 131K, 1, edited) |
| `4968d56` docs: bring the Metal design note in line with the code, and record D-028 | 0098 (Granite 30B, 8K, 1, rewritten: no answer within 8K) |
| `7fe1c71` OpenRA.Mods.RA2: keep the Electric Bolt's zaps in an array | 0096 (Qwen 35B, 8K, 1, rejected: no answer within 8K); 0096r (Qwen 35B, 131K, 1, edited) |
| `6d5293e` platform/apple: check that a piece map hands nothing over twice | 0097a (Gemma 26B, 8K, 1, edited: merged into the existing test) |
| `f2dbd42` engine-patches: say exactly what the two patches change | 0102 (Qwen 35B, 131K, 1, edited) |
| `940cb34` tools/llm: measure how much of a milestone started as a local-model draft | 0100 (Qwen 35B, 8K, 1, rejected: no answer within 8K); 0100a (Qwen 35B, 8K, 1, edited); 0100b (Gemma 26B, 8K, 1, edited); 0101 (Gemma 26B, 8K, 1, accepted); 0103 (Gemma 26B, 8K, 1, accepted); 0104 (Granite 30B, 8K, 1, accepted); 0105 (Qwen 35B, 8K, 1, accepted); 0106 (Gemma 26B, 8K, 1, accepted); 0107 (Granite 30B, 8K, 1, accepted) |
| `05f4483` tests/tools: cover delegate.py's refusals, warnings and token header | 0108 (Qwen 27B, 8K, 1, accepted; Granite was unloaded mid-task); 0109 (Gemma 26B, 8K, 1, accepted); 0110 (Qwen 35B, 8K, 1, accepted); 0111 (Gemma 26B, 8K, 1, accepted); 0112 (Qwen 35B, 8K, 1, accepted); 0113 (Qwen 27B, 8K, 1, accepted) |
| `51c6c17` tests/tools: cover delegate.py's model resolution and context paths | 0114 (Gemma 26B, 8K, 1, accepted); 0115 (Qwen 35B, 8K, 1, accepted); 0116 (Qwen 27B, 8K, 1, accepted) |
| `88e92da` tests/tools: cover how delegate.py treats malformed answers | 0122 (Gemma 26B, 8K, 1, edited); 0123 (Gemma E4B, 8K, 1, edited); 0124 (Qwen 35B, 8K, 1, accepted); 0125 (Gemma E4B, 8K, 1, edited) |
| `08f1cf5` tests/tools: cover delegate.py's --out and --task-file paths | 0126 (Qwen 35B, 8K, 1, accepted); 0127 (Gemma 26B, 8K, 1, edited) |
| `3fc363b` tests/tools: test the MCP tools and a log that vanishes mid-scan | 0128 (Gemma 26B, 8K, 1, edited); 0129 (Qwen 35B, 8K, 1, edited); 0130 (Gemma E4B, 8K, 1, edited); 0131 (Qwen 35B, 8K, 1, accepted) |
| `3d67061` tests/tools: test the runner's checks for dotnet and a running game | 0132 (Qwen 35B, 8K, 1, accepted); 0133 (Gemma 26B, 8K, 1, accepted); 0134 (Gemma E4B, 8K, 1, edited) |
| `ff35204` tests/tools: cover both answers of _group_alive without timing | 0135 (Qwen 35B, 8K, 1, accepted); 0136 (Gemma 26B, 8K, 1, edited) |
| `376e9d1` platform/apple: drain what Metal autoreleases in every C API call | 0137 (Qwen 35B, 8K, 1, rejected: no answer within 8K) |
| `4e68196` tools/perf: report how fast each renderer's memory grows | 0148 (Gemma 26B, 8K, 1, edited: no answer within 8K; draft taken from its reasoning, mypy and line lengths fixed); 0149 (Qwen 35B, 8K, 1, edited: a wrong expectation for the dash row) |
| `23792ec` platform/apple: test the message queue, GPU progress, handles and C text | 0138 (Qwen 35B, 8K, 1, accepted); 0139 (Gemma 26B, 8K, 1, edited: serials completed highest first so the concurrent test can fail); 0140 (Gemma E4B, 8K, 1, edited: one test passed capacity 1 instead of 0, so it could neither build nor pass); 0141 (Qwen 35B, 8K, 1, rejected: no answer within 8K); 0141r (Gemma 26B, 8K, 1, rejected: no answer within 8K) |
| `60b92ad` platform/apple: test framebuffers, shader refusals and the window's layer | 0142 (Gemma E4B, 8K, 1, edited: a guard that let a test pass silently, a pointless do/catch); 0143 (Qwen 35B, 8K, 1, edited: duplicate set-up moved to a helper); 0147 (Qwen 35B, 8K, 1, edited: no answer within 8K) |
| `62ebb8a` platform/apple: test the C API's refusals as the engine calls it | 0144 (Qwen 35B, 8K, 1, edited: two comments) |
| `1bd2b84` platform/apple: test the C API's shaders, readback and counters | 0151 (Qwen 35B, 8K, 1, edited: doc comments moved out of the bodies, a test that passed no layout, messages trimmed); 0145 (Granite 30B, 8K, 1, rejected: answer cut off at 8K, with errors); 0145r (Gemma 26B, 8K, 1, edited: no answer within 8K); 0159 (Gemma 26B, 8K, 1, edited: no answer within 8K); 0150r (Qwen 35B, 8K, 1, edited: shared set-up extracted) |
| `e561934` platform/apple: draw whole frames through the C API in tests | 0160 (Qwen 35B, 131K, 1, edited: a write of 48 vertices into a buffer of 6, a let passed by reference, an invalid array literal, an indexed draw that couldn't tell indices from vertices, shared set-up extracted); 0161 (Qwen 35B, 8K, 1, edited: no answer within 8K); 0162 (Gemma 26B, 8K, 1, edited: no answer within 8K); 0163 (Granite 30B, 8K, 1, rejected: the model's server shut down mid-answer); 0163r (Qwen 35B, 131K, 1, edited: three calls that left out the shader argument) |
| `1d72993` platform/apple: read the C API's functions from its header in the pool test | 0155 (Qwen 35B, 8K, 1, rewritten: no answer within 8K) |
| `4f163ff` platform/apple: convert float texels into memory the texture keeps | 0154 (Qwen 35B, 8K, 1, edited: no answer within 8K) |
| `4435f39` tools/perf: refuse runs Metal didn't play, and leave loading out of RSS growth | 0152 (Granite 30B, 8K, 1, rejected: no code within 8K); 0153 (Gemma 26B, 8K, 1, edited: no answer within 8K); 0156 (Gemma 26B, 8K, 1, edited: no answer within 8K); 0158 (Gemma 26B, 8K, 1, edited: no answer within 8K) |
| `9d2503f` OpenRA.Platforms.Metal: finalize a refused frame buffer quietly, and test disposed handles | 0157 (Qwen 35B, 131K, 1, edited: casts to the platform's types, a getter that has no guard left out, the shared texture set-up extracted); 0164 (Gemma 26B, 8K, 1, edited: no answer within 8K); 0146 (Gemma 26B, 8K, 1, edited: no answer within 8K) |
| `85a0a2b` platform/apple: test how a shader's uniforms are read from Metal's reflection | 0170 (Qwen 35B, 131K, 1, edited: a struct with a member of its own name renamed, long lines wrapped) |
| `f89efc8` platform/apple: test the texture writes the C API refuses | 0167 (Qwen 35B, 8K, 1, rejected: no code within 8K) |
| `6e8d4d7` platform/apple: test refused draws, early clears and empty texture slots | 0166 (Qwen 35B, 131K, 1, edited: the call passed by value as the table takes it, a vertex buffer that was never written, so the pixel check could not fail); 0168 (Gemma 26B, 8K, 1, edited: no answer within 8K); 0171 (Gemma 26B, 8K, 1, rejected: no answer within 8K, and the draft in its reasoning didn't compile) |
| `0c28205` platform/apple: test the window presenter's drawables and a view that's gone | 0169 (Qwen 35B, 131K, 1, edited: the size compared as one tuple, a closure that couldn't throw given try, the released view checked to be gone) |
| `2267b54` platform/apple: test which spares a texture forgets, and how frame GPU time adds up | 0172 (Qwen 35B, 8K, 1, edited: why-comments); 0173 (Gemma 26B, 8K, 1, edited: no answer within 8K) |
| `10b985f` platform/apple: test uniform draws, vertex layouts, and refused copies and vertex writes | 0174 (Qwen 35B, 131K, 1, edited: block helper rewritten); 0175 (Gemma 26B, 8K, 1, edited: 2 of 4 tests from its reasoning, 2 rewritten); 0176 (Qwen 35B, 8K, 1, rejected: out of tokens before any code); 0165 (Qwen 27B, 8K, 1, rejected: out of tokens before any code) |
| `aabebc3` platform/apple: test quad draws, binding the window, and base offsets within a pass | 0177 (Gemma 26B, 8K, 1, edited: 3 helpers from its reasoning, tests rewritten); 0178 (Qwen 35B, 8K, 1, edited: comments rewritten, 2 of 4 tests dropped) |
| `9d2625c` OpenRA.Platforms.Metal: test the shader's uniform blocks, texture slots and thread checks | 0180 (Qwen 35B, 131K, 1, edited: missing using added, comments rewritten) |
| `f3007a5` platform/apple: test scissor changes between draws of one pass | 0182 (Gemma 26B, 8K, 1, edited: the file from its reasoning, restyled, comments rewritten) |
| `287851e` OpenRA.Platforms.Metal: test the texture's and the context's checks before native code | 0181 (Qwen 35B, 131K, 1, edited: added the missing [Test] attributes, rewrote the comments' reasons) |
| `b9a653d` platform/apple: test that a fragment function gets the pass constants | 0184 (Gemma 26B, 8K, 1, edited: its fragment function kept, the rest written by me after it ran out of tokens) |
| `ab7d805` OpenRA.Platforms.Metal: refuse a vertex write whose end overflows, and test the buffers | 0186 (Qwen 35B, 131K, 1, edited: rewrote the comments' reasons, added the fixture comment) |
| `8151030` platform/apple: test every C call without a context | 0185 (Qwen 35B, 8K, 1, rejected: ran out of tokens before any whole draft) |
| `62c1bae` platform/apple: test copies reaching past the framebuffer's right edge and top | 0179 (Qwen 27B, 8K, 1, rejected: its server shut down mid-draft); 0187 (Gemma 26B, 8K, 1, rejected: ran out of tokens) |
| `9a8bd8e` mods/yr: a four-AI skirmish test map for benchmarking the renderers | 0076 (Qwen 35B, 8K, 1, edited: its Lua script; the commit's trailer left it out, so the share figures don't count its lines) |
| `53c8581` OpenRA.Platforms.Metal: test the shader programs, their cache, and the engine's GLSL set | 0189 (Qwen 35B, 131K, 1, edited: removed [Test] beside [TestCaseSource], made test 2 compare post-process passes, rewrote two comments, named the prefixes) |
| `06967c8` platform/apple: clear the window at present whatever is bound, and test window passes | 0190 (Qwen 35B, 131K, 1, edited: its finding kept, the fix rewritten) |
| `7f02177` platform/apple: spend a pass's pending clears only once the pass has opened | 0190 (the same task's second finding: kept, the fix mine) |
| `c5abe45` tools/perf: benchmark the map editor as well as a replay | 0195 (Qwen 35B, 131K, 1, edited: an assert ruff forbids rewritten, three docstrings and a comment reworded) |
| `9a8fb22` platform/apple: test the window pass's rows, scissor, fresh drawables and pacing | 0199 (Qwen 35B, 131K, 1, edited: a helper's doc and type fixed, the VSync check split into its own test, comments reworded); 0198 (Gemma 26B, 8K, 1, accepted) |
| `b985206` platform/apple: test that a filter changed between draws reaches the next draw | 0183 (Qwen 35B, 8K, 1, rejected: out of tokens); 0188 (Granite 30B, 8K, 1, rejected: out of tokens); the test is mine |
| `3efc151` platform/apple: count the frames that reach the window | 0203 (Gemma 26B, 8K, 1, edited: taken from its reasoning after it ran out of tokens; a stray framebuffer and window bind dropped, one GPU wait, the doc comment above the attribute) |
| `1d31d7a` tools/perf: pass a validation run only if frames reached the window | 0204 (Gemma 26B, 8K, 1, edited: its parser kept with our docstring, its four tests rewritten in the suite's style; reading the log and the verdict's new reasons are mine) |
| `13da14d` OpenRA.Platforms.Metal.Tests: check that the thread check refused each call | 0202 (Qwen 35B, 8K, 1, edited: the helper's comment shortened) |
| `91a9725` OpenRA.Platforms.Metal: refuse every call through a disposed context | 0200 (Qwen 35B, 8K, 1, edited: an expression-bodied property; tests renamed and commented in the suite's style, using its fixture data; the CA2216 suppression is mine) |
| `f4834ca` platform/apple: test that a float write of no texels empties the texture | 0237 (Gemma 26B, 8K, 1, edited: the doc comment reworded, non-zero texels written first) |
| `9182455` OpenRA.Platforms.Metal: queue no destroy for a buffer the native layer refused | 0239 (Qwen 35B, 131K, 1, edited: one of four findings real; the fix and tests are mine) |
| `14124e2` tools/perf: refuse two names for one renderer, and times that aren't finite | 0249 (Qwen 35B, 8K, 1, edited: the message reworded, a comment on why) |
| `ad2d222` tools/perf: draw no memory slope through less than two minutes of readings | 0251 (Gemma 26B, 8K, 1, edited: out of length; the tests' new times taken from its reasoning, the code mine) |
| `e0f8173` platform/apple: test the refusals and fallbacks no test reached | 0250 (Qwen 35B, 131K, 1, edited: @testable import added, the split-pass set-up made one helper, the draw test's enum made internal, four doc comments reworded) |

## Known gaps

- **Memory.** Metal's game holds 164 MB more graphics memory than OpenGL's in the editor scene,
  and 105 MB less of its own ("Performance"). Where the extra graphics memory goes isn't
  broken down: the upload ring, the spare backings textures keep for renaming, and the
  drawables are the candidates, and Instruments' allocations view would split them. M12
  needs that breakdown anyway, for the iPhone's smaller memory.
- **Shaders compiled at startup.** PLAN.md asks for a `.metallib` built ahead of time. That
  needs Apple's Metal Toolchain, a separate download of several hundred MB that this Mac
  doesn't have, so the game compiles the `.metal` sources when the renderer starts (D-020):
  0.6 s the first time, then served from the system's shader cache. `swift test` compiles
  every shader, so a broken one fails the tests rather than the game. M12 looks at it again
  for the iOS app's launch time.
- **No display link.** D-013 planned display-link pacing. On the Mac the engine's own loop
  owns frame timing, so the drawable queue paces frames instead, at the display's rate
  (D-021); a capped frame rate is the loop's job too (D-029). The display link moves to M12,
  where SDL already drives the iOS loop from one.
- **Parity on two scenes.** Pixels are compared with OpenGL on one replay of the parity map
  and on one map in the editor. Other screens and maps aren't compared pixel by pixel.
- **GPU time on Metal only.** The engine has no GPU timer for OpenGL, so `render_gpu` exists
  only for Metal. The two are compared on CPU frame time and on how busy the whole GPU is,
  which `ioreg` reports.
- **Shader validation not run.** The acceptance asks for Metal's API validation, which
  checks how the CPU side uses the API; its result is under "Verification". Metal's shader
  validation (`MTL_SHADER_VALIDATION`), which checks the shaders' memory accesses on the GPU,
  wasn't run. It is worth one run before the iOS port.
- **macOS only for now.** The Swift layer builds for iOS unchanged except the parts under
  `#if os(macOS)`: window occlusion, `displaySyncEnabled` and the screens' refresh rates. The
  iOS build makes a static library instead of a dylib. Both come in M12.
- **Swift not built in CI.** CI runs on Ubuntu, which has no Metal, so the Swift layer and its
  tests run only on the Mac, before each commit. A macOS runner would build and test it on
  every push, but its minutes cost ten times a Linux runner's on a private repo. Whether to add
  one is Wenbo's call.
- **Upstream's `ElectricBolt` bug** is left for upstream (review pass 2, N9).
- **Simulation ticks under Metal.** A tick takes 1.46 ms under Metal against 0.75 ms under
  OpenGL with VSync off, and 2.06 against 1.70 with it on: the same simulation code on the
  same thread. A tick's budget is 40 ms, so the game plays the same, but the cause isn't
  proven (see "Performance"). Counting cycles, instructions and cache misses per tick under
  Instruments would tell the two explanations apart.
- **Benchmarks not rerun on the final code.** The benchmarks and the pixel comparison ran on
  a build of `9a8fb22` with uncommitted work in it ("Performance"). The commits since change
  no GPU work, but only a rerun would show the numbers unchanged: `renderer_bench.py` and
  `render_parity.py`, about an hour with the Mac on AC power and nothing else running.

## Pull requests

The branch is about 20,800 changed lines, so it goes up as nine stacked PRs. Each part was
built and tested at its own last commit ("Verification"), and each targets the one before
it; part 1 targets `m2-yr-skeleton` (PR #5).

| Part | Branch | Commits | Lines | What it adds |
|------|--------|--------:|------:|--------------|
| 1 | `m2b-1-native-resources` | 6 | 3,327 | The design note, engine patch 0001, the Swift package and its C header, the shaders in MSL with their reflection and blend modes, the upload ring, textures and framebuffers |
| 2 | `m2b-2-native-context` | 3 | 1,989 | Vertex buffers with pieces, index buffers, the context and the C API |
| 3 | `m2b-3-csharp-platform` | 9 | 2,324 | `OpenRA.Platforms.Metal` over P/Invoke, the uniform packing, `make` building the native layer, and their tests |
| 4 | `m2b-4-parity` | 11 | 3,383 | Engine patches 0002 and 0003, `CaptureFrames`, the parity map and `render_parity.py`, and GPU tests of the OpenGL behaviour, blend modes and shader names |
| 5 | `m2b-5-default-and-benchmarks` | 11 | 2,497 | Metal by default, the benchmark and its summaries, the validation tool |
| 6 | `m2b-6-review-fixes` | 29 | 3,162 | Review pass 1's fixes, the four-AI benchmark map (D-027), D-028 and D-029, the delegation share tool and tests of the delegation tools, the frame waits, memory growth in the benchmark, and an autorelease pool in every C API call (D-030) |
| 7 | `m2b-7-capi-tests` | 13 | 1,986 | The C API's behavioural tests, review pass 2's fixes, and the design note brought up to date |
| 8 | `m2b-8-pass-state` | 23 | 2,341 | Each pass's state bound once and the tests under validation (D-031), the validation tool's counts, the window's passes and their tests, and the editor benchmark: the code the benchmarks ran on |
| 9 | `m2b-metal-renderer` | 26 | 2,019 | Review passes 3 to 6's fixes (each stage bound all it declares, the frames shown counted, a disposed context refusing every call, a vertex buffer of no vertices), tests of the paths no test reached, D-032, and this report |

Merge them in order, after M0, M1 and M2. The repository doesn't delete a merged PR's
branch, and GitHub retargets the next part only when that branch is deleted, so delete each
part's branch once it has merged.

## Next: M3 plan

**M3 — Yuri's Revenge Allied + Soviet additions** (Opus 5.5, high), on
`m3-yr-allied-soviet`, stacked on part 9. Its design note,
`docs/design/m3-yr-allied-soviet.md`, comes with M3's first commit. It groups the
FEATURES.md rows that upstream's RA2 mod doesn't cover into 13 items. Six of them need C#,
which makes M3 about twice PLAN.md's estimate, so it goes up in three parts, each with its
own test maps, report section and review:

1. **M3a: rules only.** The Allied dog and Soviet engineer as each side's own actors; the
   Guardian GI's deployed weapon; the industrial plant's discount; the robot tank and its
   control center; the battle fortress and the garrisonable bunker; the siege chopper's two
   forms; the spy plane. Also two importer additions: the art rules' infantry sequences
   become OpenRA sequences under a git-ignored folder, and the rules importer learns
   support powers' charge times and the plant's discount, and a third stage sizes the new
   buildings from the art rules, so their footprints aren't typed in either. Their drafts
   are written and in review.
2. **M3b: spawned actors.** The force shield (a small trait for its power blackout), the V3
   launcher and Dreadnought with their missile actors, and Boris with his air strike.
3. **M3c: units acting on units.** The terror drone's infection and the Chrono
   Legionnaire's temporal erase.

Each part follows PLAN.md: a design note for each non-trivial mechanic, structure YAML over
imported values, C# traits only where upstream has none, a test map per feature, and
screenshots. M3's acceptance is checked at the end of M3c: every M3 row of FEATURES.md ✅
with a test map, `make check` and `make test` clean, and a 20-minute AI-versus-AI skirmish
without exceptions, which each part also runs.
