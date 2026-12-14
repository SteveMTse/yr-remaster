import Metal

/// The engine's texture filters (TextureScaleFilter; YRM_FILTER_* in yrmetal.h).
enum TextureFilter: Int32 {
	case nearest = 0
	case linear = 1
}

/// A texture the engine draws with: one it writes (sprite sheets, palettes, the world
/// snapshot), or a framebuffer's colour attachment, which only the GPU writes. A write never
/// changes a backing the GPU may still read: it renames instead (docs/design/metal-renderer.md,
/// "Textures: renaming").
final class Texture {
	/// A backing that a newer one replaced, kept for reuse once the GPU is done with it.
	private struct Spare {
		let texture: any MTLTexture
		let lastUse: UInt64
	}

	/// The most spares a texture keeps: it is rewritten at most once a frame, and at most
	/// three frames are in flight.
	static let maxSpares = 3

	/// Whether this is a framebuffer's colour attachment.
	let isAttachment: Bool
	var filter = TextureFilter.nearest
	/// The backing draws read now; nil before the first write and after a write of no texels.
	private(set) var current: (any MTLTexture)?
	/// The last command buffer that may read or write `current`.
	var lastUse: UInt64 = 0

	/// Both nil for an attachment, which never gets a new backing.
	private let device: (any MTLDevice)?
	private let progress: GPUProgress?
	private var spares: [Spare] = []
	/// The texels of the last float write, kept so a palette uploaded every frame converts into
	/// memory it already owns instead of allocating a new buffer each time.
	private var halfFloats: [Float16] = []

	/// A texture the engine writes.
	init(device: any MTLDevice, progress: GPUProgress) {
		isAttachment = false
		self.device = device
		self.progress = progress
	}

	/// A framebuffer's colour attachment.
	init(attachment: any MTLTexture) {
		isAttachment = true
		current = attachment
		device = nil
		progress = nil
	}

	var width: Int {
		current?.width ?? 0
	}

	var height: Int {
		current?.height ?? 0
	}

	/// Replaces the whole texture with `width` × `height` BGRA texels, which may be missing only
	/// for a write of none. False when the device had no memory for a new backing; the texture
	/// is then unchanged.
	func setData(bgra: UnsafePointer<UInt8>?, width: Int, height: Int) -> Bool {
		guard width > 0, height > 0 else {
			empty()
			return true
		}

		guard let bgra else {
			preconditionFailure("a write of texels needs them")
		}

		guard let backing = writableBacking(width: width, height: height, format: .bgra8Unorm) else {
			return false
		}

		backing.replace(region: MTLRegionMake2D(0, 0, width, height), mipmapLevel: 0, withBytes: bgra,
			bytesPerRow: width * 4)
		return true
	}

	/// Replaces the whole texture with `width` × `height` RGBA float texels, stored as
	/// 16-bit floats like the engine's OpenGL renderer stores them. False as for `setData`.
	func setFloatData(rgba: UnsafePointer<Float>?, width: Int, height: Int) -> Bool {
		guard width > 0, height > 0 else {
			empty()
			return true
		}

		guard let rgba else {
			preconditionFailure("a write of texels needs them")
		}

		guard let backing = writableBacking(width: width, height: height, format: .rgba16Float) else {
			return false
		}

		// Never shrunk, so a texture that alternates between two sizes allocates once.
		let count = width * height * 4
		if halfFloats.count < count {
			halfFloats = [Float16](repeating: 0, count: count)
		}

		halfFloats.withUnsafeMutableBufferPointer { texels in
			for index in 0..<count {
				texels[index] = Float16(rgba[index])
			}
		}

		backing.replace(region: MTLRegionMake2D(0, 0, width, height), mipmapLevel: 0, withBytes: halfFloats,
			bytesPerRow: width * 8)
		return true
	}

	/// A BGRA backing of `width` × `height` (both more than 0) for the GPU to copy into, which
	/// becomes current; nil when the device had no memory for it.
	func backingForCopy(width: Int, height: Int) -> (any MTLTexture)? {
		writableBacking(width: width, height: height, format: .bgra8Unorm)
	}

	/// The backing the next write goes into, which becomes current: `current` itself if the GPU
	/// is done with it, otherwise an idle spare or a new backing, so the texels that draws
	/// already encoded will read stay as they are. Nil when the device had no memory for it.
	private func writableBacking(width: Int, height: Int, format: MTLPixelFormat) -> (any MTLTexture)? {
		guard let device, let progress else {
			preconditionFailure("only the GPU writes a framebuffer's colour attachment")
		}

		func fits(_ texture: any MTLTexture) -> Bool {
			texture.width == width && texture.height == height && texture.pixelFormat == format
		}

		if let current, fits(current), progress.isIdle(lastUse: lastUse) {
			return current
		}

		let backing: any MTLTexture
		let backingUse: UInt64
		if let index = spares.firstIndex(where: { fits($0.texture) && progress.isIdle(lastUse: $0.lastUse) }) {
			let spare = spares.remove(at: index)
			(backing, backingUse) = (spare.texture, spare.lastUse)
		} else {
			let descriptor = MTLTextureDescriptor.texture2DDescriptor(
				pixelFormat: format, width: width, height: height, mipmapped: false)
			descriptor.usage = .shaderRead
			descriptor.storageMode = .shared
			guard let made = device.makeTexture(descriptor: descriptor) else {
				return nil
			}

			(backing, backingUse) = (made, 0)
		}

		keepSpare(current, lastUse: lastUse, like: backing)
		current = backing
		lastUse = backingUse
		return backing
	}

	/// Leaves the texture with no texels, as a write of none does.
	private func empty() {
		if let current {
			keepSpare(current, lastUse: lastUse, like: current)
		}

		current = nil
		lastUse = 0
	}

	/// Keeps `retired`, which the GPU may read until `lastUse` completes, for a later write.
	/// Then forgets the spares unlike `model`, which no write like it can use, and the oldest
	/// beyond `maxSpares`.
	private func keepSpare(_ retired: (any MTLTexture)?, lastUse: UInt64, like model: any MTLTexture) {
		if let retired {
			spares.append(Spare(texture: retired, lastUse: lastUse))
		}

		spares.removeAll {
			$0.texture.width != model.width || $0.texture.height != model.height
				|| $0.texture.pixelFormat != model.pixelFormat
		}

		if spares.count > Self.maxSpares {
			spares.removeFirst(spares.count - Self.maxSpares)
		}
	}
}
