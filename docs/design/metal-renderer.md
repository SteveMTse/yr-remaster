# Design: the Metal renderer (M2b)

## Purpose

On Apple platforms the game renders through Metal instead of OpenGL (D-013), with
the same pictures and at least the same speed. The engine picks its renderer by
name: `Game.Platform=Metal` loads `OpenRA.Platforms.Metal.dll` from the engine's
`bin/` (`Game.CreatePlatform`), so the renderer is our own assembly. The engine's
OpenGL renderer (`Default`) stays selectable as the fallback. The engine tries
`Game.Platform`, then `Default`, so Metal falls back to OpenGL by itself if it cannot
start.

The engine renders every frame in the same order (`Renderer.cs`):

1. voxel models are drawn into their own framebuffers (`ModelRenderer`);
2. the world is drawn into `worldBuffer` (terrain, actors, shroud), with the depth
   buffer on and cleared twice mid-pass (`WorldRenderer.Draw`); post-process effects
   copy the world buffer (`WorldBufferSnapshot`) and draw over it;
3. `screenBuffer` gets the world sprite, scaled with the pixel-art filter, then the UI;
4. the screen sprite is drawn, flipped, to the window, and the frame is presented.

## Layers

```
OpenRA.Game ─ IPlatform / IGraphicsContext / … (engine interfaces)
  │
OpenRA.Platforms.Metal (C#)        MetalPlatform, MetalGraphicsContext, buffers,
  │   P/Invoke, plain C types      textures, framebuffers, shaders: state and
  │                                bookkeeping the engine's interfaces need
libyrmetal.dylib (Swift)           device, queue, passes, pipelines, uploads,
  │   C API (@c @implementation)   hazards, presentation (platform/apple/metal/)
Metal, QuartzCore (CAMetalLayer)
```

Window, input, cursors, clipboard and audio stay the Default platform's SDL2 and
OpenAL code, reused by composition (below). The C# layer is thin: it keeps the
engine's per-object state (a shader's uniforms, a buffer's size) and makes one
native call per engine call, one per draw. Everything that touches Metal objects is
Swift (D-014).

## Reusing the SDL window: a small engine patch

`Sdl2PlatformWindow` owns everything we want to keep: window creation, display
scale, fullscreen modes, input (`Sdl2Input`), hardware cursors, clipboard. But it is
`internal` and hard-wired to OpenGL in six places: the GL profile probe, the
`SDL_WINDOW_OPENGL` flag, GL attributes, `SDL_GL_GetDrawableSize` (three calls), a
GL-only SDL hint, and context creation.

**Approach:** `engine-patches/0001-sdl2-window-graphics-api.patch` moves those six
things behind a public interface in `OpenRA.Platforms.Default`:

```csharp
public interface ISdl2GraphicsApi
{
	SDL.SDL_WindowFlags WindowFlag { get; }      // SDL_WINDOW_OPENGL, SDL_WINDOW_METAL
	GLProfile Profile { get; }
	GLProfile[] SupportedProfiles { get; }
	void Initialize();                           // before SDL_Init (GL probes profiles here)
	void SetWindowAttributes();                  // after SDL_Init, before SDL_CreateWindow
	Size GetDrawableSize(IntPtr sdlWindow);
	IGraphicsContext CreateContext(IPlatformWindow window, IntPtr sdlWindow,
		int vertexBatchSize, int indexBatchSize);
}
```

The GL code moves into an internal `OpenGLGraphicsApi`, with three small changes that
the patch's header lists: a macOS hint set earlier, two getters without a lock, and the
context taking the window's SDL handle. `Initialize()` runs
where the GL probe ran, after Windows' `SetProcessDPIAware()`, so the order of window
creation is exactly upstream's. On a Mac, Metal's `SetWindowAttributes` stops the text that
SDL takes from its start (D-262). `DefaultPlatform` gains
`public static IPlatformWindow CreateSdl2Window(…, ISdl2GraphicsApi graphicsApi)`, and
its existing `CreateWindow` passes an `OpenGLGraphicsApi`. `Sdl2PlatformWindow`
and `ThreadAffine` stay internal. The Default platform creates the same context as
before. A window whose graphics API can't create its context is left as upstream
leaves it: the OpenGL platform the game falls back to quits SDL while it probes
profiles, which destroys every window SDL still has. The
patch is about 250 changed lines, most of them moved, and written to upstream
standard: it is how any other graphics API (Vulkan, a later SDL3 GPU port) would
reuse the window. `fetch-engine.sh` applies the patches after extracting the engine,
and records them in `engine/PATCHES`. When the patch set changes, the engine is
fetched afresh, so a patch is never half-applied or applied twice.

Rejected:
- **Copying the window, input and cursor classes** (about 900 lines) into our
  assembly: duplication that the plan explicitly rules out ("by composition, not by
  copying"), and every upstream input fix would need porting.
- **Reflection or `InternalsVisibleTo`:** reflection breaks silently on engine
  updates. `InternalsVisibleTo` alone doesn't help, because the window would still
  create a GL context.
- **A Metal view on top of the GL window:** `SDL_Metal_CreateView` refuses windows
  created without `SDL_WINDOW_METAL`, and a GL context would still be created and
  driven.

With Metal the window reports `GLProfile.Automatic` and no supported profiles. The
display settings then grey out the profile drop-down, and `BlankLoadScreen` resets a
stored non-automatic profile. That reset is harmless; OpenGL picks again when it
runs.

## Threading: no render thread

The Default platform wraps GL in `ThreadedGraphicsContext`. It queues every call to a
render thread, because GL driver calls are expensive and `SwapWindow` blocks. That
costs a copy of every vertex batch into pooled arrays and a blocking round trip for
every call that returns something.

Metal encoding is cheap and its costly work runs on the GPU asynchronously. A frame
is about 15–30 draws (M1 baseline: 15 batches), so one P/Invoke plus Swift encoding
per draw costs well under 0.1 ms. The Metal platform therefore calls straight
through on the game thread, which is also the main thread that AppKit, SDL and
`CAMetalLayer` want. CPU/GPU overlap comes from keeping up to **three command
buffers in flight**. Every Metal-backed object asserts thread affinity like the
engine's `ThreadAffine`. The wrappers verify the calling thread as OpenGL's do. A
Dispose from another thread, a finalizer's included, is queued and run at the next
Present, because the native layer is single-threaded. A disposed buffer or texture
never passes its handle to native code again. Metal hands out command buffers,
encoders and drawables autoreleased, and the engine's loop, not AppKit's, runs the
game thread, so nothing drains an autorelease pool between frames: every C API call
runs in a pool of its own (D-030).

## Interface mapping

`IPlatform` (`MetalPlatform`): `CreateWindow` is
`DefaultPlatform.CreateSdl2Window(…, new MetalGraphicsApi())`. `CreateSound` and
`CreateFont` delegate to a `DefaultPlatform` instance (OpenAL, FreeType).

`IPlatformWindow`: the patched `Sdl2PlatformWindow`, unchanged.
`MetalGraphicsApi.WindowFlag` is `SDL_WINDOW_METAL`. `GetDrawableSize` calls
`SDL_Metal_GetDrawableSize`. `CreateContext` calls `SDL_Metal_CreateView`, and the
Swift side takes the view's `CAMetalLayer`.

`IGraphicsContext` (`MetalGraphicsContext`):

| Member | Metal |
|---|---|
| `CreateVertexBuffer<T>(n)` | a vertex buffer of `n × sizeof(T)` bytes, shared storage (see *Updates*) |
| `CreateVertices<T>(n)` | `new T[n]` (no pooling: nothing crosses threads) |
| `CreateIndexBuffer(uint[])` | an immutable index buffer; records whether it is the quad pattern (`0,1,2,2,3,0 + 4q`) |
| `CreateTexture()` | an empty texture; storage is made by the first `SetData` |
| `CreateFrameBuffer(size[, clear])` | BGRA8 color + Depth32Float, both private storage |
| `CreateShader(bindings)` | vertex function `<VertexShaderName>_vertex`, fragment `<FragmentShaderName>_fragment`, vertex descriptor from `bindings.Attributes`/`Stride`; the context keeps one program per set of bindings, so the shaders world traits make again at every map load reuse the programs already built |
| `EnableScissor(x, y, w, h)` | scaled by the window scale as the GL code does, then clamped to the target |
| `DisableScissor()` | scissor = whole target |
| `Present()` | end the pass, present the drawable, commit (see *Presentation*) |
| `DrawPrimitives(type, first, n)` | `drawPrimitives` with the bound shader and vertex buffer |
| `DrawElements(n, offset)` | `drawIndexedPrimitives`, 32-bit indices from `offset` |
| `Clear()` | clear color (0, 0, 0, 1) and depth (1) of the current target |
| `EnableDepthBuffer()` | clear depth, then test `lessEqual` with writes |
| `DisableDepthBuffer()` | test `always`, no writes (as `glDisable(GL_DEPTH_TEST)`) |
| `ClearDepthBuffer()` | clear depth inside the scissor (see *Clears*) |
| `SetBlendMode(mode)` | part of the pipeline key (table below) |
| `SetVSyncEnabled(on)` | `CAMetalLayer.displaySyncEnabled` (macOS) |
| `GLVersion` | `"Metal (<device name>)"`, for the log |

`IVertexBuffer<T>`: `Bind()` makes it the context's current vertex buffer. All three
`SetData` overloads become one native write of `length` elements at `start`.
`SetData(ref T[], n)` leaves the caller's array alone; GL's array swap exists only
for the render thread.

`IIndexBuffer.Bind()`: the context's current index buffer.

`IShader`: uniforms live in two byte blocks per shader, vertex and fragment, which go
with each draw (see "Pipelines and state"). Their layout comes from Metal's
reflection of each function's uniform struct, so the offsets have one source, the MSL.
`SetBool`/`SetVec`/`SetMatrix` write the value at the name's offset in every block
that has it. Setting a uniform the shader lacks throws, as OpenGL's does. `SetTexture`
stores the texture in the name's reflected slot. `Bind()` makes the shader current.
`PrepareRender()` has nothing left to do, because textures and uniforms travel with
each draw.

`ITexture`: `ScaleFilter` picks one of two immutable samplers (nearest or linear,
clamp to edge, no mipmaps; as the GL textures). `SetData(bgra, w, h)` and
`SetFloatData(rgba, w, h)` (RGBA16Float) replace the whole texture (see *Updates*).
`SetDataFromReadBuffer(rect)` copies from the bound framebuffer (see *Splits*).
`GetData()` returns BGRA bytes after the GPU finished every earlier write; it blocks,
like `glGetTexImage`. `Size` is the current storage size.

`IFrameBuffer`: `Bind()` makes it the current target with a pending clear to its
clear color and depth 1; `Unbind()` returns to the window, as GL's
`glBindFramebuffer(0)` does (not a stack). `Unbind()` throws while a scissor is set,
as GL's does. `EnableScissor(rect)` and `DisableScissor()` are in target pixels.
`Texture` wraps the color attachment; it can be sampled but not `SetData`.

## Coordinates

Both APIs put texture row 0 at t = 0, so texture data and texture coordinates mean
the same. They differ in where clip space lands: GL draws NDC y = −1 to framebuffer
row 0, Metal draws y = +1 to row 0.

- **Offscreen targets** (every framebuffer): the vertex shaders multiply clip y by a
  per-pass sign, −1 here. Every framebuffer then holds exactly the rows GL would
  write, so its texture is sampled the same way. `[[position]]` rows equal GL's
  `gl_FragCoord` rows, so `texelFetch(…, gl_FragCoord.xy)` ports as
  `read(uint2(position.xy))`. `dfdy` keeps GL's sign. Scissor rectangles in target
  pixels are passed unchanged.
- **The window** (drawable): sign +1. Both APIs put NDC y = +1 at the top of the
  window, so the engine's flipped screen sprite comes out upright, as with GL. No
  pixel-art filtering or scissoring happens on this pass.

The sign is a 4-byte value in buffer index 2 (`YR_PASS`), after the vertices at index
0 and the engine's uniforms at index 1, set by the native layer per pass in every
vertex function, so the engine's own uniforms are untouched.

Depth: GL maps NDC z ∈ [−1, 1] to window depth (z + 1) / 2, and Metal takes NDC z ∈
[0, 1] as is. Every vertex function outputs `z' = (z + w) / 2` (here w = 1). Then
`position.z` equals GL's `gl_FragCoord.z`, clipping is the same, and the sprite
shader's explicit depth output (`[[depth(any)]]` for `gl_FragDepth`) is already in
[0, 1]. Depth is Depth32Float, as Apple's OpenGL uses on Apple silicon for
`GL_DEPTH_COMPONENT`, which has no 24-bit format there.

## Passes, clears and splits

A render pass opens lazily, at the first draw or clear on the current target. Its
load actions come from what is pending:

- `Bind()` (and `Clear()`) leaves a pending clear;
- otherwise color and depth use `.load`.

A clear becomes the pass's load action when the pass has no draws yet and covers the
whole target; any other clear is a quad drawn by `clear.metal`'s shader inside the
scissor. So Bind → EnableDepthBuffer → draw is one pass with both clears in its load
actions, and a target that is bound and unbound with no draws still gets its clear, as
a pass with no draws.

Store actions: color always `.store`. Framebuffer depth is `.dontCare` when the pass
ends at `Unbind()`, because the next `Bind()` clears it anyway. It is `.store` when
the pass is split and will resume. The window's depth attachment is a `.memoryless`
texture (no memory on Apple GPUs). The engine never draws to the window with depth
across an offscreen pass, and the native layer reports it once if that ever happens.

**Clears inside an open pass.** `WorldRenderer.Draw` clears the depth buffer twice
mid-pass, once after actors and once after the effects drawn above them. A Metal pass
can't be cleared partway. Ending it and reopening it with a depth clear would store
and reload the whole world buffer each time. So a clear inside an open pass is a
full-target quad drawn by `clear.metal`'s shader, with depth compare `always`, writing
depth 1 and color writes off. It honours the scissor, as `glClear` does. A color clear
inside a pass uses the same quad, writing color.

**Splits.** Two engine calls need GPU work that a render pass can't do:

- `SetDataFromReadBuffer` (the world-buffer snapshot for post-process effects):
  end the pass with both attachments stored, blit the rectangle into the texture
  (sized to the rectangle, as `glCopyTexImage2D`), and reopen the pass with `.load`
  at the next draw.
- `GetData` on a texture written by unfinished work: end the pass, blit into a
  shared staging buffer, commit, wait, copy out. The rest of the frame continues in
  a new command buffer.

Both are rare: snapshots happen only while a post-process effect runs, and readbacks
only for screenshots.

## Updates without hazards

GL orders a `glBufferSubData` or `glTexImage2D` after the draws issued before it and
before the draws after it. Metal doesn't: the CPU writes shared memory now, and the
GPU reads it whenever the command buffer runs. That may be after a later write.
Rule: **a write never changes memory that an encoded draw may still read**, and it
never stalls on the GPU. The engine writes in three patterns:

| Pattern | Who | How it's handled |
|---|---|---|
| written once, before any draw | voxel models, post-process quad, chrono vortex | in place: the buffer was never used |
| rewritten for every batch, then drawn at once | `Renderer.tempVertexBuffer`, many times a frame | the data goes to the upload ring; the draw reads it there |
| some rows rewritten, then all visible rows drawn | `TerrainSpriteLayer` (terrain, shroud, fog), most frames | rows go to the ring; the draw is split by source; rows are folded back later |

**Upload ring.** Shared-storage chunks of 4 MB, plus a dedicated chunk for any larger
write. Allocations are linear and 16-byte aligned. A chunk is reused once the last
command buffer that used it has completed. That is tracked by a serial number per
command buffer: `lastUse` on each resource against the GPU's `completedSerial`, which
completion handlers advance.

**Vertex buffers: a base buffer plus pending pieces.**

- A write lands in the base in place when the base is idle (`lastUse <=
  completedSerial`). Otherwise it is copied into the ring and recorded as a pending
  piece: vertex range → ring location; a later piece wins where pieces overlap.
- A draw asks which source holds each part of its vertex range. Draws on a quad index
  buffer are split at piece boundaries into quad-aligned segments. Each segment binds
  either the base or a piece at a byte offset and draws from index 0, so all offsets
  stay non-negative. `drawPrimitives` draws are split the same way at
  primitive-aligned boundaries.
- If a boundary isn't aligned, or the index buffer isn't the quad pattern, the slow
  path folds now: end the pass, blit, reopen. The engine never takes it, and the
  native layer reports it once.
- Pieces are folded into the base by blits whenever a pass ends. Metal's hazard
  tracking orders those blits after every earlier read of the base, in this command
  buffer and in earlier ones.
- The pure planning step (range bookkeeping and segmentation) is a separate Swift type
  with unit tests.
- A buffer of no vertices is made, as OpenGL makes one: the engine's voxel loader asks
  for one when no model loaded. Metal makes no empty buffer, so its base holds one
  vertex that no write or draw reaches. An index buffer must hold indices; the engine
  never asks for an empty one. A draw through the quad pattern is refused if its quads
  reach past the vertex buffer; another index buffer's indices aren't checked against the
  vertices, as OpenGL doesn't check them, and the engine makes none.

The batch buffer's draws are always covered by its latest piece, so they are one
draw each. A terrain layer's draw becomes a few draws, around its freshly written
rows. No path copies a whole terrain layer (several MB on a large map).

**Textures: renaming.** `SetData` always replaces the whole texture, so a texture in
use gets a fresh backing:

- the new data goes into an idle spare backing of the same size, or a new one;
- draws encoded earlier keep the old backing alive through Metal's retain;
- a texture swaps at most every frame (the palettes, the radar), so its pool holds
  at most frames-in-flight + 1 backings.

Data textures use shared storage (`replace(region:)`). Render targets use private
storage.

**Throttle.** `Present()` waits when three command buffers are still in flight. That
bounds the ring and the texture pools, and is the usual Metal frame pacing when vsync
is off.

## Pipelines and state

- **Pipeline cache:** key (shader, blend mode). All targets are BGRA8Unorm plus
  Depth32Float, so one key fits every pass. Pipelines are built on first use from the
  shader's functions and vertex descriptor.
- **Depth-stencil states:** three: `lessEqual` with writes, `always` without, and
  `always` with writes for the clear quad, which overwrites depth as well as colour.
- **Samplers:** two: nearest and linear, clamp to edge.
- **Uniforms:** go with each draw through `setVertexBytes`/`setFragmentBytes` at
  buffer index 1. Blocks are under 200 bytes; the vertex data is at index 0 and the
  per-pass constants (`YR_PASS`) at index 2.
- **Bound once per pass:** `PassBindings` keeps what the open pass has bound (the
  pipeline, depth state, scissor, vertex buffer and offset, and each texture and sampler
  slot), and a draw sets only what differs. The pass constants go to a stage at the first
  draw whose function declares them. Metal's validation reports every redundant set and
  every binding nothing reads, and each set is encoding work (D-031).
- **Textures:** go in the slots that reflection reports. A slot the engine never set
  gets a 1×1 black texture, because Metal validation rejects missing bindings that
  GL would sample as black.
- **Scissor:** clamped to the target, as GL clips silently. An empty scissor skips the
  draw, since Metal can't express it.

Blend modes (`Sdl2GraphicsContext.SetBlendMode`); operation `add` unless noted:

| BlendMode | source | destination |
|---|---|---|
| None | blending off | |
| Alpha | one | oneMinusSourceAlpha |
| Additive | one | one |
| Subtractive | one | one; RGB `reverseSubtract`, alpha `add` |
| Multiply | destinationColor | oneMinusSourceAlpha |
| Multiplicative | zero | sourceColor |
| DoubleMultiplicative | destinationColor | sourceColor |
| LowAdditive | destinationColor | one |
| Screen | sourceColor | oneMinusSourceColor |
| Translucent | destinationColor | oneMinusDestinationColor |

GL applies one factor pair to RGB and alpha alike, so Metal gets the same pair for
both.

## Shaders

The engine's 11 GLSL files are ported to Metal Shading Language in
`platform/apple/metal/Shaders/`, one `.metal` file per program family, plus the
native layer's own clear quad:

- `combined.metal`: sprites, `combined_vertex` / `combined_fragment`;
- `model.metal`: voxels;
- `postprocess.metal`: the plain and the textured vertex functions, and the
  chronoshift, flash, menufade, tint and chrono vortex fragments;
- `clear.metal`: the clear quad the native layer draws for clears inside an open pass.

Each port keeps the GLSL's names, so reflection can map the engine's uniform names.
It is a line-for-line translation, with these conventions:

- `float` everywhere (GL desktop is highp; no `half`);
- `[[flat]]` for flat varyings;
- `uint` vertex attributes;
- `discard_fragment()` for `discard`;
- `dfdx`/`dfdy` for `dFdx`/`dFdy`;
- `[[depth(any)]]` for `gl_FragDepth`;
- `read()` and `get_width()`/`get_height()` for `texelFetch` and `textureSize`;
- the shared `ClipYSign` and depth remap in every vertex function.

**Compiled at startup, not into a build-time `.metallib`** (a change from PLAN.md
M2b item 3; D-020):

- The offline compiler is a separate Xcode download, the Metal Toolchain, and this
  Mac doesn't have it.
- The native layer compiles each `.metal` file with `makeLibrary(source:options:)`,
  with `mathMode = .safe` so floating point matches GL's.
- The system caches the compiled code: 0.6 s for the first compile on the M5 Max,
  then 0 ms on later launches.
- The same files build unchanged for iOS.
- `swift test` compiles every shader and checks each function's reflection against
  the engine's attribute and uniform names, so a broken shader fails the build's
  tests, not the game.

## Presentation and pacing

The engine's defaults are `VSync = true` and no frame cap. It relies on GL's swap
blocking to run at the display's rate. In Metal, `CAMetalLayer.nextDrawable()`
blocks the same way once all its drawables (3) are queued, so pacing to the display
is kept. That includes 120 Hz ProMotion, because the layer follows the display's
refresh.

- **Late acquisition.** The drawable is acquired only when the window pass opens,
  at the very end of the frame. All earlier passes are encoded before any wait. A
  window clear still pending at `Present()` opens that pass then, even with a
  framebuffer bound, since OpenGL clears the window whatever is bound when it presents.
- **Hidden window.** When the window isn't visible (occluded, minimised, screen
  locked; `NSWindow.occlusionState`), the window pass is skipped and no drawable is
  requested. With vsync on, `Present()` sleeps until one refresh interval has passed
  since the last frame. So a hidden game neither blocks in `nextDrawable` (which waits
  up to a second there) nor spins at full speed. Offscreen passes still run, so
  screenshots and the simulation are unaffected.
- **Capped frame rates.** With `CapFramerate`, the engine's `Game.Loop` paces the
  frames, as it does for OpenGL; frames are presented as soon as they are drawn
  (D-029).
- **No display link.** PLAN.md names `CAMetalDisplayLink`/`CADisplayLink`. A display
  link drives rendering from its callback, but here the engine's `Game.Loop` owns
  timing, so using one would mean an engine change. The drawable and present-time
  pacing above covers the same needs on the Mac. iOS (M12), where SDL already runs
  the loop from a display link, revisits this (D-021).
- **GPU time.** The native layer times each command buffer (`gpuEndTime -
  gpuStartTime`) and `yrm_stats.gpu_milliseconds` is the last completed frame's.
  `MetalGraphicsContext.Present` records it in the engine's perf history as
  `render_gpu`, ticked once a frame like the engine's render items, so the perf graph
  and benchmark CSVs hold it.
- **Flip waits.** The engine's `render_flip` holds the whole `Present()`. Two items
  ticked the same way split out its waits: `flip_drawable`, for a drawable from the
  window's layer, and `flip_gpu`, for an older command buffer to finish (the
  throttle above). So a slow flip shows whether the display or the GPU held it.

## Native C API

`platform/apple/metal/` is a Swift package (tools 6.0, Swift 6 language mode) with a
C target `CYRMetal` and a Swift target `YRMetal`:

- `CYRMetal` holds only the plain structs and enums shared with C#
  (`yrmetal.h`: `yrm_draw`, `yrm_vertex_attribute`, `yrm_uniform_info`,
  `yrm_stats`).
- `YRMetal` implements that header's functions as `@c @implementation` functions in
  `CAPI.swift`.

Handles are opaque pointers to retained Swift objects. Every call takes the context
first, and there is no global state. Errors come back as a status plus a message
copied into a caller buffer. Swift never throws across the boundary.

```
context   yrm_context_create(view, shader_dir, err, cap) / _destroy / _set_vsync /
          _device_name / _stats / _next_message
targets   yrm_bind_framebuffer(ctx, fb) / yrm_bind_window(ctx) / yrm_present(ctx)
window    yrm_window_safe_area(ctx, &top, &left, &bottom, &right)   // adaptive-ui.md
state     yrm_clear(ctx, color, depth) / yrm_set_depth_test / yrm_set_blend_mode /
          yrm_set_scissor / yrm_disable_scissor
buffers   yrm_vertex_buffer_create / _write / _destroy, yrm_index_buffer_create / _destroy
textures  yrm_texture_create / _set_filter / _set_data / _set_float_data /
          _copy_from_target / _get_data / _size / _destroy
fbos      yrm_framebuffer_create(ctx, w, h, clear rgba) / _texture / _destroy
shaders   yrm_shader_create(ctx, vs, fs, stride, attributes, n, err, cap) /
          _uniform_count / _uniform / _block_size / _texture_slot / _texture_slot_count /
          _destroy
draw      yrm_draw(ctx, const yrm_draw_call *)   // shader, buffers, range, uniform blocks,
                                                 // texture slots
```

The C# side declares the same functions with `[DllImport("yrmetal")]` and blittable
types only. Its tests hold those P/Invoke declarations to that header: every function
is declared once, with matching parameter counts, one-byte booleans and struct
layouts.

## Build and packaging

- **Native layer:** `platform/apple/metal/build.sh` runs `swift build -c release
  --arch arm64` and copies `libyrmetal.dylib` and `Shaders/*.metal` into
  `engine/bin/` (`yrmetal/` for the shaders). `make` runs it on macOS only.
- **C# platform:** `OpenRA.Platforms.Metal` builds with the mod's other C# projects
  into `engine/bin/`, so `make check` (StyleCop, analyzers) covers it on every host,
  CI included.
- **deps.json:** `OpenRA.Platforms.Metal` lists the Default platform in its deps.json.
  The engine loads a platform in a load context of its own, which resolves only the
  assemblies the game has loaded and those the platform's deps.json lists; a
  `Private=False` reference left the Default platform out, so the first Metal launch
  failed to load the SDL2 window it shares through patch 0001.
- **Engine patches:** applied by `fetch-engine.sh`, see above (D-019).
- **Making Metal the default** (step 7): the dev app's launcher
  (`platform/macos/dev-app.sh`) passes `Game.Platform=Metal` unless its arguments name
  a renderer; `Game.Platform=Default` picks OpenGL. It can't be left to
  `settings.yaml`: the engine leaves out values equal to their default, so a choice of
  OpenGL could not be saved (D-025).

## iOS (M12)

Same Swift sources, same `.metal` files, same C API; SDL's `SDL_Metal_CreateView`
gives a `UIView` with a `CAMetalLayer`. The platform-specific parts are `#if
os(macOS)`: occlusion, `displaySyncEnabled`, and `NSScreen` refresh rates. The iOS
build makes a static library instead of a dylib (M12).

## Testing

- **Swift unit tests (no GPU):**
  - the piece planner (`PieceMapTests`): overlapping writes, segment splits, quad and
    primitive alignment, the fold-now fallback;
  - ring chunk reuse and texture renaming against fake serials (`UploadRingTests`,
    `TextureTests`), and where a vertex write lands: in the base, as a piece, or folded
    back (`VertexBufferTests`);
  - `BlendModeTableTests`: each blend mode's factors and equations against OpenGL's;
  - the small pieces under them: the report queue (`MessagesTests`), GPU progress
    (`GPUProgressTests`), handles (`HandleTests`), the copy of C text (`CopyTextTests`)
    and uniform blocks by reflection (`UniformBlockTests`).
- **Swift GPU tests**, rendering into small offscreen targets and reading pixels back.
  `build.sh test` runs them under Metal's API validation, with its errors and warnings
  set to assert (D-031):
  - `ContextGPUTests`: row order, clear on bind, depth `lessEqual` and depth off, the
    depth clear mid-drawing, clears and draws inside the scissor and its clamping,
    buffer and texture rewrites after draws;
  - `ContextPathGPUTests`: draws split between the base and pieces, with and without
    indices, the early fold, copies into a texture (clipped, after a pending clear, with
    the pass resumed afterwards), and forgetting the bound framebuffer;
  - `BlendGPUTests`: each blend mode drawn and compared with what OpenGL's factors give;
  - `ShaderReflectionTests`: every engine program compiles with the engine's vertex
    layout, declares exactly the engine's uniform names and types and texture names,
    and reads every binding it declares, since a stage is bound all it declares; a
    missing function, an attribute of another type and a folder without
    `common.metal` are refused, each with its own message;
  - `VertexLayoutTests`: every vertex format other than the one a function reads, and
    attributes Metal has no format for, are refused; an attribute no function reads is
    ignored;
  - `FramebufferTests` and `WindowPresenterTests`: a framebuffer's targets, and the
    window's layer set up on a view of SDL's kind, its depth texture and the wait of a
    hidden frame;
  - `WindowPassGPUTests`: the window's passes, drawn into the drawables of a layer in
    no window (`OffscreenPresenter`, through the context's `Presenter` protocol) and
    read back once presented, since no window of a test is ever visible: clip space's
    top in the window's top rows, the scissor's rows counted from the bottom, every
    frame's first pass starting from black on a reused drawable, a window clear still
    pending when a framebuffer is bound, no drawable for a frame that leaves the window
    alone or for a hidden window, VSync reaching the layer, and the frames counted as
    shown;
  - `StatisticsGPUTests` and `GPUReportsTests`: the counters the perf graph and the
    benchmark read, and the GPU's time of the last whole frame, summed over its
    command buffers.
- **Swift C API tests**, called as the engine calls them, on a context of their own
  without a window:
  - `CAPITests`: the refusals of bad buffers, shaders, texture filters, framebuffer
    sizes and draws, and NULL handles reported once, each by its function's name
    (`CAPINullHandleTests`); `CAPINullContextTests`: with a NULL context every call does
    nothing and answers nothing; `CAPIContextTests`: the GPU's name and the counters;
  - `CAPIFrameTests`: whole frames drawn and read back: the scissor, depth, indexed
    draws, refused draws leaving the target as it was, clears before any draw, and
    empty texture slots; `CAPIUniformDrawTests`: both uniform blocks reach their
    stages;
  - within one pass: a resized or disabled scissor and a texture's filter changed
    between draws (`CAPIPassStateTests`), the blend mode changed between draws
    (`CAPIBlendDrawTests`), and the pass constants each stage reads
    (`CAPIPassConstantTests`); quads drawn from the shared index buffer,
    from its middle and refused past its end (`CAPIQuadDrawTests`); the target after
    binding the window or destroying the bound framebuffer (`CAPITargetTests`);
  - the refusals of texture writes, vertex writes and copies, each leaving its
    texture or buffer as it was (`CAPITextureWriteTests`, `CAPIVertexWriteTests`,
    `CAPICopyRefusalTests`), copies reaching past the framebuffer's edges
    (`CAPIPartialCopyTests`), and float textures (`CAPIFloatTextureTests`);
  - `CAPIPoolTests`: every function the header declares runs in an autorelease pool
    of its own (D-030).
- **C# tests:**
  - uniform packing from a reflected layout (`UniformTests`);
  - the scissor's scaling from effective to native pixels (`ScissorTests`);
  - the P/Invoke declarations against `yrmetal.h` (`NativeMethodsTest`): every function
    declared once, with matching parameter counts, one-byte booleans and struct
    layouts;
  - the C text the native layer hands back (`NativeTextTests`), and a frame buffer
    whose constructor threw being finalized without an exception
    (`FrameBufferFinalizerTests`);
  - on a context without a window (`MetalContextFixture`): what each wrapper refuses
    before native code sees it, as OpenGL's would raise an error (`MetalBufferTests`,
    `MetalTextureTests`, `MetalShaderTests`, `MetalGraphicsContextTests`), each
    member's thread check, one program shared per set of bindings
    (`ShaderProgramTests`), and a disposed context, texture, frame buffer or buffer
    refusing every call that would reach native code (`DisposedHandleTests`). On macOS
    a missing `libyrmetal.dylib` fails them, since `make` builds it there.
- **Parity:** the `render-parity` test map stages a fixed scene from Lua;
  `tools/testmaps/render_parity.py` plays it once as a game, which records a replay,
  and plays that replay with each renderer. The `CaptureFrames` trait freezes the
  replay at listed ticks (`ReplayTimestep = 0`) and saves `Renderer.SaveScreenshot`
  captures; not `Game.TakeScreenshot`, whose chat line would change the next frame.
  Engine patch 0002 (`Debug.ReproducibleCosmetics`) seeds the unsynced randomness from
  the game's seed and keeps the timer's status line from blinking, so every playback
  draws the same frames. The games run in a support folder of the tool's own under
  `build/`. A pixel differs when a channel differs by more than 2; a tick fails when
  more than 0.01 % of its pixels differ. `--editor` opens the map in the map editor
  instead (engine patch 0003, `Launch.Editor`), where `CaptureFrames` pauses the
  editor's world. D-022, D-024, D-026.
- **Performance:** `tools/perf/renderer_bench.py` plays one replay with both renderers
  in the engine's benchmark mode in its own support folder, or with `--editor` opens a
  map in the map editor with each. It samples the game's memory and CPU from `ps` and the
  whole GPU's busy share from `ioreg` (OpenGL has no GPU timer of its own), and prints
  both runs' series (`render`, `render_gpu`, ...) with the change against OpenGL. The
  scene is the `perf-skirmish` test map's replay: four AIs build from their corners and
  fight for 12 minutes while the camera tours the map. Its first three minutes are the
  early game and its last three the late game (D-032). In the editor, the
  `render-parity` test map quits by itself after a minute.
- **Validation:** `tools/perf/metal_validation.py` plays the 12-minute replay with
  `MTL_DEBUG_LAYER=1`, an error stopping the game, and fails on any message the layer
  logs. A run passes only if frames reached the window, which the context logs when it
  is disposed, so that the window's pass is validated as well as the framebuffers'.

## Delegation

The local model writes:

- the MSL ports, verified by the parity diffs and the shader tests;
- the C# wrappers and P/Invoke declarations behind `MetalGraphicsContext`'s design;
- the Swift texture and vertex-buffer classes behind the planner and ring I write;
- the parity capture and diff scripts;
- most of the tests' bulk.

I write:

- this design and the engine patches;
- the Swift context, passes and planner, which hold the hazard rules;
- the core GPU tests.

What was delegated in the end, and how much was kept, is in docs/reports/M2b.md.

## Risks

- **Parity of the pixel-art filter.** `dfdx`/`dfdy` and `fract` must match Apple's GL
  bit for bit at the world sprite's edges. Apple's GL runs on Metal itself, so it
  should; if not, the report shows the closest result side by side (PLAN.md's "Ask
  Wenbo" case).
- **Color management.** If GL and Metal windows color-match differently, colors on
  screen could differ while screenshots match. `CAMetalLayer.colorspace` is chosen by
  comparing window captures of both renderers.
- **Engine updates.** The patch must be rebased when `ENGINE_VERSION` moves.
