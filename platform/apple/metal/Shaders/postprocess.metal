// The engine's post-processing programs (glsl/postprocess*.vert and postprocess_*.frag), in
// MSL. Keep them in step: the parity test compares frames drawn with each
// (docs/design/metal-renderer.md, "Shaders").

struct PostProcessVertexIn
{
	float2 aVertexPosition [[attribute(0)]];
};

struct PostProcessVaryings
{
	float4 position [[position]];
};

vertex PostProcessVaryings postprocess_vertex(PostProcessVertexIn in [[stage_in]], constant YRPass& pass [[buffer(YR_PASS)]])
{
	PostProcessVaryings out;
	out.position = yr_clip_position(float4(in.aVertexPosition, 0.0, 1.0), pass);
	return out;
}

struct PostProcessTexturedVertexIn
{
	float2 aVertexPosition [[attribute(0)]];
	float2 aVertexTexCoord [[attribute(1)]];
};

struct PostProcessTexturedVertexUniforms
{
	float2 Pos;
	float2 Scroll;
	float2 p1;
	float2 p2;
};

struct PostProcessTexturedVaryings
{
	float4 position [[position]];
	float2 vTexCoord;
};

vertex PostProcessTexturedVaryings postprocess_textured_vertex(PostProcessTexturedVertexIn in [[stage_in]], constant PostProcessTexturedVertexUniforms& uniforms [[buffer(YR_UNIFORMS)]], constant YRPass& pass [[buffer(YR_PASS)]])
{
	PostProcessTexturedVaryings out;
	out.position = yr_clip_position(float4((in.aVertexPosition + uniforms.Pos - uniforms.Scroll) * uniforms.p1 + uniforms.p2, 0.0, 1.0), pass);
	out.vTexCoord = in.aVertexTexCoord;
	return out;
}

struct PostProcessChronoshiftUniforms
{
	float Blend;
};

fragment float4 postprocess_chronoshift_fragment(PostProcessVaryings in [[stage_in]], texture2d<float> WorldTexture [[texture(0)]], constant PostProcessChronoshiftUniforms& uniforms [[buffer(YR_UNIFORMS)]])
{
	float4 c = yr_texel_fetch(WorldTexture, int2(in.position.xy));
	float lum = 0.5 * (min(c.r, min(c.g, c.b)) + max(c.r, max(c.g, c.b)));
	return mix(c, float4(lum, lum, lum, c.a), uniforms.Blend);
}

struct PostProcessFlashUniforms
{
	float Blend;
	float3 Color;
};

fragment float4 postprocess_flash_fragment(PostProcessVaryings in [[stage_in]], texture2d<float> WorldTexture [[texture(0)]], constant PostProcessFlashUniforms& uniforms [[buffer(YR_UNIFORMS)]])
{
	float4 c = yr_texel_fetch(WorldTexture, int2(in.position.xy));
	return mix(c, float4(uniforms.Color, c.a), uniforms.Blend);
}

struct PostProcessMenufadeUniforms
{
	float From;
	float To;
	float Blend;
};

float4 ColorForEffect(float effect, float4 c)
{
	if (effect > 1.5)
	{
		float lum = 0.5 * (min(c.r, min(c.g, c.b)) + max(c.r, max(c.g, c.b)));
		return float4(lum, lum, lum, c.a);
	}

	if (effect > 0.5)
	{
		return float4(0.0, 0.0, 0.0, c.a);
	}

	return c;
}

fragment float4 postprocess_menufade_fragment(PostProcessVaryings in [[stage_in]], texture2d<float> WorldTexture [[texture(0)]], constant PostProcessMenufadeUniforms& uniforms [[buffer(YR_UNIFORMS)]])
{
	float4 c = yr_texel_fetch(WorldTexture, int2(in.position.xy));
	return mix(ColorForEffect(uniforms.To, c), ColorForEffect(uniforms.From, c), uniforms.Blend);
}

struct PostProcessTintUniforms
{
	float3 Tint;
};

fragment float4 postprocess_tint_fragment(PostProcessVaryings in [[stage_in]], texture2d<float> WorldTexture [[texture(0)]], constant PostProcessTintUniforms& uniforms [[buffer(YR_UNIFORMS)]])
{
	float4 c = yr_texel_fetch(WorldTexture, int2(in.position.xy));
	return float4(uniforms.Tint, c.a) * c;
}

struct PostProcessTexturedVortexUniforms
{
	float RenderScale;
};

fragment float4 postprocess_textured_vortex_fragment(PostProcessTexturedVaryings in [[stage_in]], texture2d<float> VortexTexture [[texture(0)]], sampler VortexTextureSampler [[sampler(0)]], texture2d<float> WorldTexture [[texture(1)]], constant PostProcessTexturedVortexUniforms& uniforms [[buffer(YR_UNIFORMS)]])
{
	float4 vtx = VortexTexture.sample(VortexTextureSampler, in.vTexCoord.xy);

	float2 delta = (vtx.zy - 0.5) * 256.0 * uniforms.RenderScale;
	float frac = 16.0 * vtx.r + 0.0625;
	if (vtx.r > 0.055)
		discard_fragment();

	return yr_texel_fetch(WorldTexture, int2(in.position.xy + delta)) * float4(frac, frac, frac, 1.0);
}
