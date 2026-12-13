// Shared by every shader. The renderer compiles this file and then every program's file as
// one source, so the programs use these definitions without including them.

#include <metal_stdlib>
using namespace metal;

// Buffer indices. A stage is bound the ones its function declares: the program's uniforms, the pass's
// constants and, at the vertex stage, the vertices.
#define YR_VERTICES 0
#define YR_UNIFORMS 1
#define YR_PASS 2

// Set by the renderer once per render pass, for each stage at the first draw whose function declares it
// (D-031).
struct YRPass
{
	// -1 for a framebuffer, so that its rows are stored where OpenGL stores them and it can be
	// sampled with OpenGL's texture coordinates; +1 for the window, which shows OpenGL's
	// clip space the right way up.
	float clipYSign;
};

// Turns an OpenGL clip-space position into Metal's: the row order above, and OpenGL's depth
// range [-w, w] into Metal's [0, w], so the depth buffer holds what OpenGL's would.
inline float4 yr_clip_position(float4 glPosition, constant YRPass& pass)
{
	return float4(glPosition.x, pass.clipYSign * glPosition.y, 0.5 * (glPosition.z + glPosition.w), glPosition.w);
}

// OpenGL's dFdy. Window y runs up in OpenGL and down in Metal; a framebuffer pass flips its
// clip space, which makes the two agree again, so only the window's pass negates.
inline float yr_dfdy(float value, constant YRPass& pass)
{
	return -pass.clipYSign * dfdy(value);
}

// OpenGL's texelFetch, which reads nothing outside the texture: Metal's read() is undefined there.
// A fragment's position is OpenGL's gl_FragCoord in a framebuffer pass, the only kind that fetches.
inline float4 yr_texel_fetch(texture2d<float> texture, int2 coord)
{
	if (coord.x < 0 || coord.y < 0 || coord.x >= int(texture.get_width()) || coord.y >= int(texture.get_height()))
		return float4(0.0);

	return texture.read(uint2(coord));
}
