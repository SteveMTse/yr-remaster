import CYRMetal
import Testing

// The engine copies a rectangle of the framebuffer into a texture as glCopyTexImage2D does, and a rectangle reaching
// outside the framebuffer must still bring the part inside to where that part lies in the rectangle. What the texture
// holds for the part outside is undefined, as in OpenGL, so these tests never look at it.

/// Copies a side × side rectangle at (x, y) of the bound framebuffer into a new texture and reads the texture back.
private func copied(_ context: OpaquePointer, x: Int32, y: Int32) throws -> [[[UInt8]]] {
	let texture = try #require(yrm_texture_create(context))
	defer { yrm_texture_destroy(context, texture) }

	yrm_texture_copy_from_target(context, texture, x, y, Int32(side), Int32(side))
	#expect(nextMessage(context) == nil)
	return try pixels(context, of: texture)
}

/// The part inside starts each of the rectangle's rows, so a copy past the right edge must not shift it.
@Test func aCopyPastTheRightEdgeKeepsThePartInside() throws {
	try withFrame { context, shader, _ in
		let left = GPURig.quad(left: -1, bottom: -1, right: 0, top: 1, color: red)
		let right = GPURig.quad(left: 0, bottom: -1, right: 1, top: 1, color: blue)
		try draw(context, shader, left + right)

		let texels = try copied(context, x: 2, y: 0)
		#expect(texels.map { Array($0.prefix(2)) } == Array(repeating: [bluePixel, bluePixel], count: side))
	}
}

/// Rows count from the bottom as in OpenGL, so a copy past the top must start with the framebuffer's top rows.
@Test func aCopyPastTheTopKeepsTheRowsInside() throws {
	try withFrame { context, shader, _ in
		let bottom = GPURig.quad(left: -1, bottom: -1, right: 1, top: 0, color: red)
		let top = GPURig.quad(left: -1, bottom: 0, right: 1, top: 1, color: blue)
		try draw(context, shader, bottom + top)

		let texels = try copied(context, x: 0, y: 2)
		#expect(Array(texels.prefix(2)) == Array(repeating: Array(repeating: bluePixel, count: side), count: 2))
	}
}
