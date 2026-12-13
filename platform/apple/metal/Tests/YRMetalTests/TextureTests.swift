import Metal
import Testing

@testable import YRMetal

/// The writes a `Texture` makes and the backings they land in: which object draws read now, when
/// a write renames to a new backing instead of overwriting one the GPU may still sample, and what
/// the texels hold once written.
struct TextureTests {
	/// A texture with no backing yet must come out as plain BGRA8 at exactly the size written, so
	/// draws that sample it see the sprite sheet's pixels rather than a stale or padded region.
	@Test func theFirstWriteMakesABGRA8BackingOfThatSize() throws {
		let (texture, _) = try makeTexture()
		let texels = pattern(3 * 2 * 4)

		#expect(texture.setData(bgra: texels, width: 3, height: 2))

		let backing = try #require(texture.current)
		#expect(backing.pixelFormat == .bgra8Unorm)
		#expect(backing.width == 3)
		#expect(backing.height == 2)
		#expect(bytes(of: backing) == texels)
	}

	/// Rewriting the same size in place is what keeps a per-frame update cheap: while no command
	/// buffer may read the backing, there is nothing to protect and nothing to allocate.
	@Test func aSecondWriteOfTheSameSizeWhileIdleWritesIntoTheSameBacking() throws {
		let (texture, _) = try makeTexture()

		#expect(texture.setData(bgra: pattern(2 * 2 * 4), width: 2, height: 2))

		let first = try #require(texture.current)
		let second = pattern(2 * 2 * 4, startingAt: 64)
		#expect(texture.setData(bgra: second, width: 2, height: 2))

		let current = try #require(texture.current)
		#expect((current as AnyObject) === (first as AnyObject))
		#expect(bytes(of: current) == second)
	}

	/// A write while command buffer 1 may still read the backing must rename instead, or a draw
	/// already encoded would sample half of one frame and half of the next.
	@Test func aWriteWhileBusyRenamesToANewBackingAndLeavesTheOldTexels() throws {
		let (texture, _) = try makeTexture()

		let first = pattern(2 * 2 * 4)
		#expect(texture.setData(bgra: first, width: 2, height: 2))

		let drawn = try #require(texture.current)
		texture.lastUse = 1

		let second = pattern(2 * 2 * 4, startingAt: 64)
		#expect(texture.setData(bgra: second, width: 2, height: 2))

		let current = try #require(texture.current)
		#expect((current as AnyObject) !== (drawn as AnyObject))
		#expect(bytes(of: current) == second)
		// The encoded draw still reads the old backing, so its texels must be untouched.
		#expect(bytes(of: drawn) == first)
	}

	/// Renaming forever would allocate a backing every frame; once the GPU has completed the buffer
	/// that read the spare, the next write of the same size takes it back.
	@Test func aBusyBackingIsReusedOnceTheGPUHasCompletedIt() throws {
		let (texture, progress) = try makeTexture()

		#expect(texture.setData(bgra: pattern(2 * 2 * 4), width: 2, height: 2))

		let first = try #require(texture.current)
		texture.lastUse = 1
		#expect(texture.setData(bgra: pattern(2 * 2 * 4, startingAt: 64), width: 2, height: 2))

		let second = try #require(texture.current)
		#expect((second as AnyObject) !== (first as AnyObject))

		progress.complete(1)
		texture.lastUse = 2

		let third = pattern(2 * 2 * 4, startingAt: 128)
		#expect(texture.setData(bgra: third, width: 2, height: 2))

		let current = try #require(texture.current)
		#expect((current as AnyObject) === (first as AnyObject))
		#expect(bytes(of: current) == third)
	}

	/// A size change cannot reuse the backing — the texels no longer fit — so the new one is made at
	/// the requested size even while the old one is idle.
	@Test func aWriteOfAnotherSizeMakesABackingOfTheNewSize() throws {
		let (texture, _) = try makeTexture()

		#expect(texture.setData(bgra: pattern(2 * 3 * 4), width: 2, height: 3))

		let first = try #require(texture.current)
		let second = pattern(4 * 1 * 4, startingAt: 64)
		#expect(texture.setData(bgra: second, width: 4, height: 1))

		let current = try #require(texture.current)
		#expect((current as AnyObject) !== (first as AnyObject))
		#expect(current.pixelFormat == .bgra8Unorm)
		#expect(current.width == 4)
		#expect(current.height == 1)
		#expect(bytes(of: current) == second)
	}

	/// The engine's OpenGL renderer stores float data as 16-bit floats (`GL_RGBA16F`), so the
	/// texels must be exactly the `Float16` bit patterns of the values written.
	@Test func setFloatDataStoresTheHalfFloatBitPatterns() throws {
		let (texture, _) = try makeTexture()
		let values: [Float] = [0, 0.5, 1, -2, 65504, 3, -0.25, 8]

		#expect(texture.setFloatData(rgba: values, width: 2, height: 1))

		let backing = try #require(texture.current)
		#expect(backing.pixelFormat == .rgba16Float)
		#expect(backing.width == 2)
		#expect(backing.height == 1)
		let expected = values.map { Float16($0).bitPattern }
		#expect(halfTexels(of: backing) == expected)
	}

	/// The scratch the halves are converted into outlives each write, so a smaller write must not
	/// upload what a larger one left in it.
	@Test func aSmallerFloatWriteAfterALargerOneStoresOnlyItsOwnTexels() throws {
		let (texture, _) = try makeTexture()
		let large: [Float] = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16]
		let small: [Float] = [0.5, -0.5, 2, -2]

		#expect(texture.setFloatData(rgba: large, width: 2, height: 2))
		#expect(texture.setFloatData(rgba: small, width: 1, height: 1))

		let backing = try #require(texture.current)
		#expect(backing.width == 1)
		#expect(backing.height == 1)
		#expect(halfTexels(of: backing) == small.map { Float16($0).bitPattern })
	}

	/// A write of no texels empties the texture, as in OpenGL, instead of failing and leaving the
	/// old texels in place.
	@Test func aWriteOfNoTexelsClearsTheTexture() throws {
		let (texture, _) = try makeTexture()

		#expect(texture.setData(bgra: pattern(1 * 1 * 4), width: 1, height: 1))

		#expect(texture.setData(bgra: pattern(1 * 1 * 4), width: 0, height: 0))

		#expect(texture.current == nil)
		#expect(texture.width == 0)
		#expect(texture.height == 0)
	}

	/// A float write of no texels empties the texture too, as in OpenGL, instead of leaving the
	/// old texels in place.
	@Test func aFloatWriteOfNoTexelsEmptiesTheTexture() throws {
		let (texture, _) = try makeTexture()
		let texels: [Float] = [0, 0.5, 1, 1, 1, 0.5, 0, 1]

		#expect(texture.setFloatData(rgba: texels, width: 2, height: 1))
		#expect(texture.setFloatData(rgba: texels, width: 2, height: 0))

		#expect(texture.current == nil)
		#expect(texture.width == 0)
		#expect(texture.height == 0)
	}

	/// A copy destination has to exist before the GPU writes into it and be reused across frames at
	/// a fixed size, or every frame allocates a new attachment-sized texture.
	@Test func backingForCopyMakesABGRA8BackingAndReusesItWhileIdle() throws {
		let (texture, _) = try makeTexture()

		let first = try #require(texture.backingForCopy(width: 3, height: 2))
		#expect(first.pixelFormat == .bgra8Unorm)
		#expect(first.width == 3)
		#expect(first.height == 2)
		#expect((texture.current as AnyObject?) === (first as AnyObject))

		let second = try #require(texture.backingForCopy(width: 3, height: 2))
		#expect((second as AnyObject) === (first as AnyObject))
	}

	/// A framebuffer's colour attachment is only ever written by the GPU, so it keeps the texture it
	/// was given and never renames; a data texture must not claim to be one.
	@Test func anAttachmentIsCurrentAndADataTextureIsNotAnAttachment() throws {
		let device = try #require(MTLCreateSystemDefaultDevice())
		let attachment = try #require(device.makeTexture(descriptor: MTLTextureDescriptor.texture2DDescriptor(
			pixelFormat: .bgra8Unorm, width: 4, height: 3, mipmapped: false)))

		let texture = Texture(attachment: attachment)
		#expect(texture.isAttachment)
		#expect((texture.current as AnyObject?) === (attachment as AnyObject))
		#expect(texture.width == 4)
		#expect(texture.height == 3)

		let dataTexture = Texture(device: device, progress: GPUProgress())
		#expect(!dataTexture.isAttachment)
	}

	/// A spare of a size the texture no longer has can't take a write of its new size, so keeping it would only hold
	/// GPU memory.
	@Test func sparesOfTheOldSizeAreForgottenWhenTheSizeChanges() throws {
		let (texture, progress) = try makeTexture()
		#expect(texture.setData(bgra: pattern(16), width: 2, height: 2))
		let first = try #require(texture.current)
		texture.lastUse = 1
		#expect(texture.setData(bgra: pattern(16), width: 2, height: 2))
		let second = try #require(texture.current)
		texture.lastUse = 2

		// Both 2 × 2 backings are spares unlike the 4 × 1 one this write makes, so it forgets them.
		#expect(texture.setData(bgra: pattern(16), width: 4, height: 1))
		progress.complete(2)

		#expect(texture.setData(bgra: pattern(16), width: 2, height: 2))
		let third = try #require(texture.current)
		#expect((third as AnyObject) !== (first as AnyObject))
		#expect((third as AnyObject) !== (second as AnyObject))
	}

	/// A texture rewritten every frame needs one spare per frame in flight; any more would only hold GPU memory.
	@Test func onlyTheNewestSparesAreKept() throws {
		let (texture, progress) = try makeTexture()
		var made: [any MTLTexture] = []
		for _ in 0..<5 {
			#expect(texture.setData(bgra: pattern(16), width: 2, height: 2))
			made.append(try #require(texture.current))
			texture.lastUse = UInt64(made.count)
		}

		progress.complete(5)
		var reused: [any MTLTexture] = []
		for round in 1...3 {
			texture.lastUse = 5 + UInt64(round)
			#expect(texture.setData(bgra: pattern(16), width: 2, height: 2))
			reused.append(try #require(texture.current))
		}

		for kept in made[1...3] {
			#expect(reused.contains { ($0 as AnyObject) === (kept as AnyObject) })
		}

		#expect(!reused.contains { ($0 as AnyObject) === (made[0] as AnyObject) })
	}

	/// A data texture on the real device, and the progress that says when the GPU is done.
	private func makeTexture() throws -> (Texture, GPUProgress) {
		let progress = GPUProgress()
		return (Texture(device: try #require(MTLCreateSystemDefaultDevice()), progress: progress), progress)
	}

	/// A backing's texels read back through the shared storage, so a test checks what draws would
	/// sample rather than only which object holds them.
	private func bytes(of texture: any MTLTexture) -> [UInt8] {
		var result = [UInt8](repeating: 0, count: texture.width * texture.height * 4)
		texture.getBytes(&result, bytesPerRow: texture.width * 4,
			from: MTLRegionMake2D(0, 0, texture.width, texture.height), mipmapLevel: 0)
		return result
	}

	/// The same read for 16-bit-float texels, which a test compares as bit patterns.
	private func halfTexels(of texture: any MTLTexture) -> [UInt16] {
		var result = [UInt16](repeating: 0, count: texture.width * texture.height * 4)
		texture.getBytes(&result, bytesPerRow: texture.width * 8,
			from: MTLRegionMake2D(0, 0, texture.width, texture.height), mipmapLevel: 0)
		return result
	}

	/// Texels in which no two neighbouring bytes are equal and each write's data differs from the
	/// others', so a test cannot pass by reading the wrong backing.
	private func pattern(_ count: Int, startingAt first: UInt8 = 1) -> [UInt8] {
		(0..<count).map { index in
			first &+ UInt8(truncatingIfNeeded: index)
		}
	}
}
