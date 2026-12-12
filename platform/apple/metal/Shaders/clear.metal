// The renderer's own shader. It clears all or part of a target inside a render pass, which
// a load action can't (docs/design/metal-renderer.md, "Clears inside an open pass").

struct YRClearVaryings
{
	float4 position [[position]];
};

// One triangle that covers the whole target, at depth 1.
vertex YRClearVaryings yr_clear_vertex(uint vertexID [[vertex_id]])
{
	float2 corner = float2((vertexID << 1) & 2, vertexID & 2);
	YRClearVaryings out;
	out.position = float4(corner * 2.0 - 1.0, 1.0, 1.0);
	return out;
}

fragment float4 yr_clear_fragment()
{
	return float4(0.0, 0.0, 0.0, 1.0);
}
