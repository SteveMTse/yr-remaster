import CYRMetal
import Testing
@testable import YRMetal

// The engine describes its vertices with OpenGL's types, and a vertex function must read each attribute in exactly
// the Metal format they give: any other would feed it reinterpreted bits, where OpenGL would have refused to link.

private let floatType = Int32(YRM_ATTRIBUTE_FLOAT)
private let intType = Int32(YRM_ATTRIBUTE_INT)
private let uintType = Int32(YRM_ATTRIBUTE_UINT)
private let positionRefusal = "test_vertex declares position differently from the engine's vertices"

/// The test program's layout with its `position` given as `type` and `components`.
private func layout(positionType type: Int32, components: Int) -> [VertexAttribute] {
	TestShaders.attributes.map { attribute in
		guard attribute.name == "position" else {
			return attribute
		}

		return VertexAttribute(name: attribute.name, type: type, components: components, offset: attribute.offset)
	}
}

/// Why the test program was refused for `attributes`, or nil when it was made.
private func refusal(of attributes: [VertexAttribute]) throws -> String? {
	let rig = try GPURig()
	do {
		_ = try rig.context.makeShader(vertexName: "test", fragmentName: "test_solid", stride: TestShaders.stride,
			attributes: attributes)
		return nil
	} catch let error as RendererError {
		return error.description
	}
}

/// A float4 the engine stores in any other format would reach the shader as reinterpreted bits.
@Test(arguments: [
	(floatType, 1), (floatType, 2), (floatType, 3),
	(intType, 1), (intType, 2), (intType, 3), (intType, 4),
	(uintType, 1), (uintType, 2), (uintType, 3), (uintType, 4),
])
func everyOtherFormatOfAFloat4IsRefused(type: Int32, components: Int) throws {
	let refused = try refusal(of: layout(positionType: type, components: components))
	#expect(refused == positionRefusal)
}

/// An attribute Metal has no format for, such as OpenGL's GL_BYTE or a count outside 1 to 4, can't be read at all.
@Test(arguments: [(Int32(0x1400), 4), (floatType, 0), (floatType, 5)])
func anAttributeWithNoMetalFormatIsRefused(type: Int32, components: Int) throws {
	let refused = try refusal(of: layout(positionType: type, components: components))
	#expect(refused == positionRefusal)
}

/// The engine's vertices carry attributes some of its shaders never read, which OpenGL ignores too.
@Test func anAttributeTheShaderDoesNotReadIsIgnored() throws {
	let unused = VertexAttribute(name: "unused", type: floatType, components: 4, offset: 0)
	let refused = try refusal(of: TestShaders.attributes + [unused])
	#expect(refused == nil)
}
