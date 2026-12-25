// libyrmetal: the native layer of the game's Metal renderer (docs/design/metal-renderer.md).
// The C# platform, OpenRA.Platforms.Metal, declares these functions with [DllImport("yrmetal")].
//
// Every function:
// - runs on the thread that created the context (the game's main thread);
// - drains an autorelease pool of its own before it returns, since nothing drains one
//   around the engine's calls (D-030);
// - takes the context first; handles are opaque, and the caller destroys what it creates;
// - never throws or aborts across this boundary. A call that can fail returns false (or NULL)
//   and copies a NUL-terminated message, cut to fit, into `error` (`error_capacity` bytes).
//   Misuse the engine never commits, such as a draw without vertices, is skipped and reported
//   once per kind through yrm_context_next_message.
//
// Coordinates follow OpenGL's, as the engine uses them: framebuffer pixels count rows from
// the one OpenGL stores first, and scissor rectangles are in the bound target's pixels.

#ifndef YRMETAL_H
#define YRMETAL_H

#include <stdbool.h>
#include <stdint.h>

typedef struct yrm_context yrm_context;
typedef struct yrm_vertex_buffer yrm_vertex_buffer;
typedef struct yrm_index_buffer yrm_index_buffer;
typedef struct yrm_texture yrm_texture;
typedef struct yrm_framebuffer yrm_framebuffer;
typedef struct yrm_shader yrm_shader;

// The engine's BlendMode values.
enum
{
	YRM_BLEND_NONE = 0,
	YRM_BLEND_ALPHA = 1,
	YRM_BLEND_ADDITIVE = 2,
	YRM_BLEND_SUBTRACTIVE = 3,
	YRM_BLEND_MULTIPLY = 4,
	YRM_BLEND_MULTIPLICATIVE = 5,
	YRM_BLEND_DOUBLE_MULTIPLICATIVE = 6,
	YRM_BLEND_LOW_ADDITIVE = 7,
	YRM_BLEND_SCREEN = 8,
	YRM_BLEND_TRANSLUCENT = 9
};

// The engine's PrimitiveType values. The engine draws only triangle lists; the others are
// reported and skipped (points would need a point size from every vertex function).
enum
{
	YRM_PRIMITIVE_POINT_LIST = 0,
	YRM_PRIMITIVE_LINE_LIST = 1,
	YRM_PRIMITIVE_TRIANGLE_LIST = 2
};

// The engine's TextureScaleFilter values.
enum
{
	YRM_FILTER_NEAREST = 0,
	YRM_FILTER_LINEAR = 1
};

// The engine's ShaderVertexAttributeType values, which are OpenGL's type constants.
enum
{
	YRM_ATTRIBUTE_FLOAT = 0x1406,
	YRM_ATTRIBUTE_INT = 0x1404,
	YRM_ATTRIBUTE_UINT = 0x1405
};

enum
{
	YRM_STAGE_VERTEX = 0,
	YRM_STAGE_FRAGMENT = 1
};

// A uniform's type in a stage's block, which decides how many bytes a value takes there.
enum
{
	YRM_UNIFORM_BOOL = 1,      // 1 byte, 0 or 1
	YRM_UNIFORM_FLOAT = 2,     // 4 bytes
	YRM_UNIFORM_FLOAT2 = 3,    // 8 bytes
	YRM_UNIFORM_FLOAT3 = 4,    // 12 bytes written, 16 reserved
	YRM_UNIFORM_FLOAT4 = 5,    // 16 bytes
	YRM_UNIFORM_FLOAT4X4 = 6   // 64 bytes, column-major like OpenGL's
};

typedef struct yrm_vertex_attribute
{
	const char *name;          // as in the engine's shader bindings
	int32_t type;              // YRM_ATTRIBUTE_*
	int32_t components;        // 1 to 4
	int32_t offset;            // bytes from the start of the vertex
} yrm_vertex_attribute;

typedef struct yrm_uniform_info
{
	char name[64];             // NUL-terminated
	int32_t stage;             // YRM_STAGE_*
	int32_t type;              // YRM_UNIFORM_*
	int32_t offset;            // bytes into the stage's block
} yrm_uniform_info;

typedef struct yrm_draw_call
{
	yrm_shader *shader;
	yrm_vertex_buffer *vertices;
	yrm_index_buffer *indices;            // NULL: draw `count` vertices from vertex `first`
	int32_t primitive;                    // YRM_PRIMITIVE_*; an indexed draw is a triangle list
	int32_t first;                        // first vertex, or first index when indexed
	int32_t count;                        // vertices, or indices when indexed
	const void *vertex_uniforms;          // the shader's vertex block
	int32_t vertex_uniforms_size;         // must be yrm_shader_block_size(..., YRM_STAGE_VERTEX)
	const void *fragment_uniforms;        // the shader's fragment block
	int32_t fragment_uniforms_size;       // must be yrm_shader_block_size(..., YRM_STAGE_FRAGMENT)
	yrm_texture *const *textures;         // by texture slot; NULL entries were never set
	int32_t texture_count;                // must be yrm_shader_texture_slot_count(...)
} yrm_draw_call;

typedef struct yrm_stats
{
	uint64_t frames;
	uint64_t shown_frames;                // of which presented a drawable: they drew into a visible window
	uint64_t draws;                       // Metal draw calls, after splitting around pieces
	uint64_t render_passes;
	uint64_t splits;                      // passes ended early for a copy or a readback
	uint64_t folds;                       // vertex-buffer pieces folded back by a blit
	uint64_t upload_bytes;                // vertex and texture data the engine wrote
	uint64_t ring_bytes;                  // of which went to the upload ring: the GPU still read its buffer
	double gpu_milliseconds;              // GPU time of the last completed frame
	double drawable_wait_milliseconds;    // the last frame's wait for a drawable from the window's layer
	double gpu_wait_milliseconds;         // the last frame's wait for an older command buffer to finish
	uint64_t peak_allocated_bytes;        // most memory that Metal held for the process at the end of a frame
} yrm_stats;

// A trackpad's gesture in the game's window, as AppKit gives it (yrm_window_take_gestures). Phases are AppKit's
// NSEventPhase bits.
enum
{
	YRM_GESTURE_SCROLL = 0,     // fingers moving across a trackpad or a Magic Mouse: a distance in points
	YRM_GESTURE_MAGNIFY = 1     // two fingers pinching on a trackpad
};

typedef struct yrm_gesture
{
	int32_t kind;                         // YRM_GESTURE_*
	int32_t phase;                        // of the fingers on the surface; 0 while a scroll glides on after they left
	int32_t momentum_phase;               // of a scroll's glide after the fingers left; 0 while they touch
	float delta_x;                        // a scroll's distance, the way the content moves under the system's setting
	float delta_y;
	float magnification;                  // a pinch's change of scale since its last event, added to the scale
} yrm_gesture;

// Context. `view` is the SDL_MetalView of the game's window (an NSView or UIView whose layer
// is a CAMetalLayer), or NULL for a context that only draws offscreen. `shader_directory`
// holds common.metal and the program files; they are compiled here, once.
yrm_context *yrm_context_create(void *view, const char *shader_directory, char *error, int32_t error_capacity);
void yrm_context_destroy(yrm_context *context);
void yrm_context_set_vsync(yrm_context *context, bool enabled);
int32_t yrm_context_device_name(yrm_context *context, char *buffer, int32_t capacity);
// Fills the first `size` bytes of `stats` at most, so a caller that was built for an older, shorter yrm_stats is
// safe with a newer library.
void yrm_context_stats(yrm_context *context, yrm_stats *stats, int32_t size);
// Copies the oldest unread report into `buffer` and returns its length; 0 when there is none.
int32_t yrm_context_next_message(yrm_context *context, char *buffer, int32_t capacity);

// Targets. Binding a framebuffer clears it to its colour and depth 1, like the engine's
// OpenGL framebuffers; binding the window doesn't. yrm_present ends the frame.
void yrm_bind_framebuffer(yrm_context *context, yrm_framebuffer *framebuffer);
void yrm_bind_window(yrm_context *context);
void yrm_present(yrm_context *context);

// The window's safe area: the edges of the game's view that the system covers, in points. On iOS it is UIKit's
// safeAreaInsets (the Dynamic Island, the rounded corners, the home indicator), read after a layout pass, since the
// engine asks before UIKit's first; zero on a Mac and without a window. NULL out-pointers are skipped.
void yrm_window_safe_area(yrm_context *context, float *top, float *left, float *bottom, float *right);

// Lets a trackpad's glide, the scrolls that go on after the fingers leave it, reach the game on a Mac. SDL 2 turns it
// off for the whole app as it starts, and AppKit reads that setting once, as the app's first scroll comes, which may
// be while SDL makes the window; so this comes before SDL starts. It does nothing on iOS.
void yrm_allow_trackpad_glides(void);

// A trackpad's gestures in the game's window, on a Mac. Watching takes a trackpad's scrolls and pinches as AppKit
// dispatches them, before SDL sees them, and keeps them, the newest 1024 at most, until taking copies the oldest
// `capacity` into `gestures` and returns how many it copied. A mouse wheel's steps, which have no distance, still go
// to SDL. Watching lasts as long as the context; it returns false on iOS and without a window.
bool yrm_window_watch_gestures(yrm_context *context);
int32_t yrm_window_take_gestures(yrm_context *context, yrm_gesture *gestures, int32_t capacity);

// State, kept across targets like OpenGL's.
void yrm_clear(yrm_context *context, bool color, bool depth);   // to (0, 0, 0, 1) and 1, in the scissor
void yrm_set_depth_test(yrm_context *context, bool enabled);     // on: less-or-equal, writing depth
void yrm_set_blend_mode(yrm_context *context, int32_t mode);
void yrm_set_scissor(yrm_context *context, int32_t x, int32_t y, int32_t width, int32_t height);
void yrm_disable_scissor(yrm_context *context);

// Vertex and index buffers. Sizes and offsets count vertices or indices, not bytes. A vertex buffer may hold no
// vertices, as OpenGL's may; an index buffer holds at least one index, since the engine never asks for none.
yrm_vertex_buffer *yrm_vertex_buffer_create(yrm_context *context, int32_t vertex_size, int32_t vertex_count);
void yrm_vertex_buffer_write(yrm_context *context, yrm_vertex_buffer *buffer, int32_t first_vertex,
	const void *data, int32_t vertex_count);
void yrm_vertex_buffer_destroy(yrm_context *context, yrm_vertex_buffer *buffer);
yrm_index_buffer *yrm_index_buffer_create(yrm_context *context, const uint32_t *indices, int32_t count);
void yrm_index_buffer_destroy(yrm_context *context, yrm_index_buffer *buffer);

// Textures. Each write replaces the whole texture and its size. copy_from_target takes a
// rectangle of the bound framebuffer, like glCopyTexImage2D. get_data needs
// width * height * 4 bytes and waits for the GPU, like glGetTexImage.
yrm_texture *yrm_texture_create(yrm_context *context);
void yrm_texture_set_filter(yrm_context *context, yrm_texture *texture, int32_t filter);
void yrm_texture_set_data(yrm_context *context, yrm_texture *texture, const uint8_t *bgra, int32_t width, int32_t height);
void yrm_texture_set_float_data(yrm_context *context, yrm_texture *texture, const float *rgba, int32_t width, int32_t height);
void yrm_texture_copy_from_target(yrm_context *context, yrm_texture *texture, int32_t x, int32_t y, int32_t width, int32_t height);
bool yrm_texture_get_data(yrm_context *context, yrm_texture *texture, uint8_t *bgra, int32_t capacity,
	char *error, int32_t error_capacity);
void yrm_texture_size(yrm_context *context, yrm_texture *texture, int32_t *width, int32_t *height);
void yrm_texture_destroy(yrm_context *context, yrm_texture *texture);

// Framebuffers: a BGRA colour texture and a depth buffer. The colour texture belongs to the
// framebuffer: it can be drawn with, but not written to or destroyed on its own.
yrm_framebuffer *yrm_framebuffer_create(yrm_context *context, int32_t width, int32_t height,
	float red, float green, float blue, float alpha);
yrm_texture *yrm_framebuffer_texture(yrm_context *context, yrm_framebuffer *framebuffer);
void yrm_framebuffer_destroy(yrm_context *context, yrm_framebuffer *framebuffer);

// Shaders: the functions `<vertex_name>_vertex` and `<fragment_name>_fragment`, fed by
// vertices of `stride` bytes laid out as `attributes`. Uniforms are written by the caller
// into one block per stage, at the offsets yrm_shader_uniform reports.
yrm_shader *yrm_shader_create(yrm_context *context, const char *vertex_name, const char *fragment_name,
	int32_t stride, const yrm_vertex_attribute *attributes, int32_t attribute_count,
	char *error, int32_t error_capacity);
int32_t yrm_shader_uniform_count(yrm_context *context, yrm_shader *shader);
bool yrm_shader_uniform(yrm_context *context, yrm_shader *shader, int32_t index, yrm_uniform_info *info);
int32_t yrm_shader_block_size(yrm_context *context, yrm_shader *shader, int32_t stage);
int32_t yrm_shader_texture_slot(yrm_context *context, yrm_shader *shader, const char *name);   // -1: none
int32_t yrm_shader_texture_slot_count(yrm_context *context, yrm_shader *shader);
void yrm_shader_destroy(yrm_context *context, yrm_shader *shader);

void yrm_draw(yrm_context *context, const yrm_draw_call *call);

#endif
