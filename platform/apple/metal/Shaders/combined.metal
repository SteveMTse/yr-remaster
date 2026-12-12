// The engine's glsl/combined.vert and glsl/combined.frag, in MSL. Keep them in step: the
// parity test compares frames drawn with each (docs/design/metal-renderer.md, "Shaders").

struct CombinedVertexIn
{
	float3 aVertexPosition [[attribute(0)]];
	float4 aVertexTexCoord [[attribute(1)]];
	uint aVertexAttributes [[attribute(2)]];
	float4 aVertexTint [[attribute(3)]];
};

struct CombinedVertexUniforms
{
	float3 Scroll;
	float3 p1;
	float3 p2;
	float PaletteRows;
};

struct CombinedVaryings
{
	float4 position [[position]];
	float4 vTexCoord;
	float vTexPalette [[flat]];
	float4 vChannelMask [[flat]];
	uint vChannelSampler [[flat]];
	uint vChannelType [[flat]];
	float4 vDepthMask [[flat]];
	uint vDepthSampler [[flat]];
	float4 vTint;
};

float4 SelectChannelMask(uint x)
{
	switch (x)
	{
		case 7u:
			return float4(0.0, 0.0, 0.0, 1.0);
		case 5u:
			return float4(0.0, 0.0, 1.0, 0.0);
		case 3u:
			return float4(0, 1.0, 0.0, 0.0);
		case 2u:
			return float4(1.0, 1.0, 1.0, 1.0);
		case 1u:
			return float4(1.0, 0.0, 0.0, 0.0);
		default:
			return float4(0.0, 0.0, 0.0, 0.0);
	}
}

vertex CombinedVaryings combined_vertex(CombinedVertexIn input [[stage_in]], constant CombinedVertexUniforms& uniforms [[buffer(YR_UNIFORMS)]], constant YRPass& pass [[buffer(YR_PASS)]])
{
	CombinedVaryings out;

	out.position = yr_clip_position(float4((input.aVertexPosition - uniforms.Scroll) * uniforms.p1 + uniforms.p2, 1), pass);
	out.vTexCoord = input.aVertexTexCoord;

	// aVertexAttributes is a packed bitfield, where:
	// Bits 0-2 define the behaviour of the primary texture channel:
	//    000: Channel is not used (aVertexTexCoord instead defines a color value)
	//    010: Sample RGBA sprite from all four channels
	//    001, 011, 101, 111: Sample paletted sprite from channel R,G,B,A
	// Bits 3-5 define the behaviour of the secondary texture channel:
	//    000: Channel is not used
	//    001, 011, 101, 111: Sample depth sprite from channel R,G,B,A
	// Bits 6-8 define the sampler index (0-7) that the primary texture is bound to
	// Bits 9-11 define the sampler index (0-7) that the secondary texture is bound to
	// Bits 16-31 define the palette row for paletted sprites
	out.vChannelType = input.aVertexAttributes & 0x07u;
	out.vChannelMask = SelectChannelMask(out.vChannelType);
	out.vDepthMask = SelectChannelMask((input.aVertexAttributes >> 3) & 0x07u);
	out.vChannelSampler = (input.aVertexAttributes >> 6) & 0x07u;
	out.vDepthSampler = (input.aVertexAttributes >> 9) & 0x07u;
	out.vTexPalette = float(input.aVertexAttributes >> 16) / uniforms.PaletteRows;

	out.vTint = input.aVertexTint;

	return out;
}

struct CombinedFragmentUniforms
{
	bool EnableDepthPreview;
	float2 DepthPreviewParams;
	float DepthTextureScale;
	bool EnablePixelArtScaling;
};

// The fragment function's textures, for its helpers.
struct CombinedTextures
{
	texture2d<float> Texture0;
	sampler Texture0Sampler;
	texture2d<float> Texture1;
	sampler Texture1Sampler;
	texture2d<float> Texture2;
	sampler Texture2Sampler;
	texture2d<float> Texture3;
	sampler Texture3Sampler;
	texture2d<float> Texture4;
	sampler Texture4Sampler;
	texture2d<float> Texture5;
	sampler Texture5Sampler;
	texture2d<float> Texture6;
	sampler Texture6Sampler;
	texture2d<float> Texture7;
	sampler Texture7Sampler;
	texture2d<float> Palette;
	sampler PaletteSampler;
	texture2d<float> ColorShifts;
	sampler ColorShiftsSampler;
};

struct CombinedFragmentOut
{
	float4 color [[color(0)]];
	float depth [[depth(any)]];
};

float3 rgb2hsv(float3 c)
{
	// From http://lolengine.net/blog/2013/07/27/rgb-to-hsv-in-glsl
	float4 K = float4(0.0, -1.0 / 3.0, 2.0 / 3.0, -1.0);
	float4 p = c.g < c.b ? float4(c.zy, K.wz) : float4(c.yz, K.xy);
	float4 q = c.r < p.x ? float4(p.xyw, c.r) : float4(c.r, p.yzx);
	float d = q.x - min(q.w, q.y);
	float e = 1.0e-10;
	return float3(abs(q.z + (q.w - q.y) / (6.0 * d + e)), d / (q.x + e), q.x);
}

float3 hsv2rgb(float3 c)
{
	// From http://lolengine.net/blog/2013/07/27/rgb-to-hsv-in-glsl
	float4 K = float4(1.0, 2.0 / 3.0, 1.0 / 3.0, 3.0);
	float3 p = abs(fract(c.xxx + K.xyz) * 6.0 - K.www);
	return c.z * mix(K.xxx, clamp(p - K.xxx, 0.0, 1.0), c.y);
}

float srgb2linear(float c)
{
	// Standard gamma conversion equation: see e.g. https://entropymine.com/imageworsener/srgbformula/
	return c <= 0.04045f ? c / 12.92f : pow((c + 0.055f) / 1.055f, 2.4f);
}

float4 srgb2linear(float4 c)
{
	// The SRGB color has pre-multiplied alpha which we must undo before removing the the gamma correction
	return c.a * float4(srgb2linear(c.r / c.a), srgb2linear(c.g / c.a), srgb2linear(c.b / c.a), 1.0f);
}

float linear2srgb(float c)
{
	// Standard gamma conversion equation: see e.g. https://entropymine.com/imageworsener/srgbformula/
	return c <= 0.0031308 ? c * 12.92f : 1.055f * pow(c, 1.0f / 2.4f) - 0.055f;
}

float4 linear2srgb(float4 c)
{
	// The linear color has pre-multiplied alpha which we must undo before applying the the gamma correction
	return c.a * float4(linear2srgb(c.r / c.a), linear2srgb(c.g / c.a), linear2srgb(c.b / c.a), 1.0f);
}

float2 Size(uint samplerIndex, thread const CombinedTextures& textures)
{
	switch (samplerIndex)
	{
		case 7u:
			return float2(textures.Texture7.get_width(), textures.Texture7.get_height());
		case 6u:
			return float2(textures.Texture6.get_width(), textures.Texture6.get_height());
		case 5u:
			return float2(textures.Texture5.get_width(), textures.Texture5.get_height());
		case 4u:
			return float2(textures.Texture4.get_width(), textures.Texture4.get_height());
		case 3u:
			return float2(textures.Texture3.get_width(), textures.Texture3.get_height());
		case 2u:
			return float2(textures.Texture2.get_width(), textures.Texture2.get_height());
		case 1u:
			return float2(textures.Texture1.get_width(), textures.Texture1.get_height());
		default:
			return float2(textures.Texture0.get_width(), textures.Texture0.get_height());
	}
}

float4 Sample(uint samplerIndex, float2 pos, thread const CombinedTextures& textures)
{
	switch (samplerIndex)
	{
		case 7u:
			return textures.Texture7.sample(textures.Texture7Sampler, pos);
		case 6u:
			return textures.Texture6.sample(textures.Texture6Sampler, pos);
		case 5u:
			return textures.Texture5.sample(textures.Texture5Sampler, pos);
		case 4u:
			return textures.Texture4.sample(textures.Texture4Sampler, pos);
		case 3u:
			return textures.Texture3.sample(textures.Texture3Sampler, pos);
		case 2u:
			return textures.Texture2.sample(textures.Texture2Sampler, pos);
		case 1u:
			return textures.Texture1.sample(textures.Texture1Sampler, pos);
		default:
			return textures.Texture0.sample(textures.Texture0Sampler, pos);
	}
}

float4 SamplePalettedBilinear(uint samplerIndex, float2 coords, float2 textureSize, float4 vChannelMask, float vTexPalette, thread const CombinedTextures& textures)
{
	float2 texPos = (coords * textureSize) - float2(0.5);
	float2 interp = fract(texPos);
	float2 tl = (floor(texPos) + float2(0.5)) / textureSize;
	float2 px = 1.0 / textureSize;

	float4 x1 = Sample(samplerIndex, tl, textures);
	float4 x2 = Sample(samplerIndex, tl + float2(px.x, 0.), textures);
	float4 x3 = Sample(samplerIndex, tl + float2(0., px.y), textures);
	float4 x4 = Sample(samplerIndex, tl + px, textures);

	float4 c1 = textures.Palette.sample(textures.PaletteSampler, float2(dot(x1, vChannelMask), vTexPalette));
	float4 c2 = textures.Palette.sample(textures.PaletteSampler, float2(dot(x2, vChannelMask), vTexPalette));
	float4 c3 = textures.Palette.sample(textures.PaletteSampler, float2(dot(x3, vChannelMask), vTexPalette));
	float4 c4 = textures.Palette.sample(textures.PaletteSampler, float2(dot(x4, vChannelMask), vTexPalette));

	return mix(mix(c1, c2, interp.x), mix(c3, c4, interp.x), interp.y);
}

float4 ColorShift(float4 c, float p, thread const CombinedTextures& textures)
{
	float4 range = textures.ColorShifts.sample(textures.ColorShiftsSampler, float2(0.25, p));
	float4 shift = textures.ColorShifts.sample(textures.ColorShiftsSampler, float2(0.75, p));

	float3 hsv = rgb2hsv(srgb2linear(c).rgb);
	if (hsv.r > range.r && range.g >= hsv.r)
		c = linear2srgb(float4(hsv2rgb(float3(hsv.r + shift.r, clamp(hsv.g + shift.g, 0.0, 1.0), hsv.b * clamp(shift.b, 0.0, 1.0))), c.a));

	return c;
}

fragment CombinedFragmentOut combined_fragment(CombinedVaryings input [[stage_in]],
	constant CombinedFragmentUniforms& uniforms [[buffer(YR_UNIFORMS)]], constant YRPass& pass [[buffer(YR_PASS)]],
	texture2d<float> Texture0 [[texture(0)]], sampler Texture0Sampler [[sampler(0)]],
	texture2d<float> Texture1 [[texture(1)]], sampler Texture1Sampler [[sampler(1)]],
	texture2d<float> Texture2 [[texture(2)]], sampler Texture2Sampler [[sampler(2)]],
	texture2d<float> Texture3 [[texture(3)]], sampler Texture3Sampler [[sampler(3)]],
	texture2d<float> Texture4 [[texture(4)]], sampler Texture4Sampler [[sampler(4)]],
	texture2d<float> Texture5 [[texture(5)]], sampler Texture5Sampler [[sampler(5)]],
	texture2d<float> Texture6 [[texture(6)]], sampler Texture6Sampler [[sampler(6)]],
	texture2d<float> Texture7 [[texture(7)]], sampler Texture7Sampler [[sampler(7)]],
	texture2d<float> Palette [[texture(8)]], sampler PaletteSampler [[sampler(8)]],
	texture2d<float> ColorShifts [[texture(9)]], sampler ColorShiftsSampler [[sampler(9)]])
{
	CombinedTextures textures = { Texture0, Texture0Sampler, Texture1, Texture1Sampler, Texture2, Texture2Sampler, Texture3, Texture3Sampler, Texture4, Texture4Sampler, Texture5, Texture5Sampler, Texture6, Texture6Sampler, Texture7, Texture7Sampler, Palette, PaletteSampler, ColorShifts, ColorShiftsSampler };

	float2 coords = input.vTexCoord.xy;
	bool isPaletted = (input.vChannelType & 0x01u) != 0u;
	bool isColor = input.vChannelType == 0u;

	float4 c = float4(0.0);
	if (uniforms.EnablePixelArtScaling)
	{
		float2 textureSize = Size(input.vChannelSampler, textures);
		float2 vUv = coords.xy * textureSize;
		float2 offset = fract(vUv);
		float2 pixelsPerTexel = float2(1.0 / dfdx(vUv.x), 1.0 / yr_dfdy(vUv.y, pass));

		// Offset the sampling point to simulate bilinear intepolation in window coordinates instead of texture coordinates
		// https://csantosbh.wordpress.com/2014/01/25/manual-texture-filtering-for-pixelated-games-in-webgl/
		// https://csantosbh.wordpress.com/2014/02/05/automatically-detecting-the-texture-filter-threshold-for-pixelated-magnifications/
		// ik is defined as 1/k from the articles, set to 1/0.7 because it looks good
		float ik = 1.43;
		float2 interp = clamp(offset * ik * pixelsPerTexel, 0.0, .5) + clamp((offset - 1.0) * ik * pixelsPerTexel + .5, 0.0, .5);
		coords = (floor(coords.xy * textureSize) + interp) / textureSize;

		if (isPaletted)
			c = SamplePalettedBilinear(input.vChannelSampler, coords, textureSize, input.vChannelMask, input.vTexPalette, textures);
	}

	if (!(uniforms.EnablePixelArtScaling && isPaletted))
	{
		float4 x = Sample(input.vChannelSampler, coords, textures);
		float2 p = float2(dot(x, input.vChannelMask), input.vTexPalette);
		if (isPaletted)
			c = textures.Palette.sample(textures.PaletteSampler, p);
		else if (isColor)
			c = input.vTexCoord;
		else
			c = x;
	}

	// Discard any transparent fragments (both color and depth)
	if (c.a == 0.0)
		discard_fragment();

	if (!isPaletted && input.vTexPalette > 0.0)
		c = ColorShift(c, input.vTexPalette, textures);

	float depth = input.position.z;
	if (length(input.vDepthMask) > 0.0)
	{
		float4 y = Sample(input.vDepthSampler, input.vTexCoord.zw, textures);
		depth = depth + uniforms.DepthTextureScale * dot(y, input.vDepthMask);
	}

	CombinedFragmentOut out;
	out.depth = depth;

	if (uniforms.EnableDepthPreview)
	{
		float intensity = 1.0 - clamp(uniforms.DepthPreviewParams.x * depth - 0.5 * uniforms.DepthPreviewParams.x - uniforms.DepthPreviewParams.y + 0.5, 0.0, 1.0);
		out.color = float4(float3(intensity), 1.0);
	}
	else
	{
		// A negative tint alpha indicates that the tint should replace the colour instead of multiplying it
		if (input.vTint.a < 0.0)
			c = float4(input.vTint.rgb, -input.vTint.a);
		else
			c *= input.vTint;

		out.color = c;
	}

	return out;
}
