import CYRMetal
import Metal
import QuartzCore

/// One of the engine's draws, as yrm_draw_call gives it, with its handles resolved. The
/// textures in the shader's slots come with the call to `Context.draw`.
struct DrawCall {
	let shader: Shader
	let vertices: VertexBuffer
	/// Nil for a draw of `count` vertices from vertex `first`.
	let indices: IndexBuffer?
	let primitive: Int32
	/// The first vertex, or the first index when indexed.
	let first: Int
	/// Vertices, or indices when indexed.
	let count: Int
	let vertexUniforms: UnsafeRawBufferPointer
	let fragmentUniforms: UnsafeRawBufferPointer
	let textureCount: Int
}

/// The renderer: the engine's OpenGL-like state, and the command buffer and render pass that
/// its calls are encoded into (docs/design/metal-renderer.md). Only the thread that made it
/// uses it, as the engine's graphics context is only used by the game's thread.
final class Context {
	/// The committed command buffers the GPU may still be running before the CPU waits for the
	/// oldest, which bounds the upload ring and the texture spares.
	static let maxCommandBuffersInFlight = 3

	private static let black = MTLClearColor(red: 0, green: 0, blue: 0, alpha: 1)

	private enum Target {
		case window
		case framebuffer(Framebuffer)
	}

	/// Clears asked for on a target and not done yet. The next pass on the target does them as
	/// its load actions, which cost nothing.
	private struct PendingClear {
		var color: MTLClearColor?
		var depth = false

		var isEmpty: Bool {
			color == nil && !depth
		}

		mutating func add(color: Bool, depth: Bool) {
			if color {
				self.color = Context.black
			}

			self.depth = self.depth || depth
		}
	}

	/// Where a draw's vertices are read from.
	private enum VertexRuns {
		/// All from the base buffer, as the engine asked for them.
		case base
		/// Runs from the base and from pieces, each drawn from its own first vertex: `splitRuns`.
		case runs
	}

	/// The time the frame being encoded has spent waiting, reported in `stats` when it is
	/// presented: once for a drawable from the window's layer, once for an older command buffer.
	private var drawableWait: Duration = .zero
	private var gpuWait: Duration = .zero

	/// The runs of the draw being encoded; every split draw reuses it, so splitting allocates nothing.
	private var splitRuns: [PieceMap<any MTLBuffer>.Source] = []

	let device: any MTLDevice
	private let queue: any MTLCommandQueue
	private let library: any MTLLibrary
	private let progress = GPUProgress()
	private let reports = GPUReports()
	private let ring: UploadRing
	private let presenter: (any Presenter)?
	/// By `TextureFilter` raw value; clamped to the edge and without mipmaps, as the engine's
	/// OpenGL textures are.
	private let samplers: [any MTLSamplerState]
	private let testDepth: any MTLDepthStencilState
	private let ignoreDepth: any MTLDepthStencilState
	private let overwriteDepth: any MTLDepthStencilState
	private let clearColorPipeline: any MTLRenderPipelineState
	private let clearDepthPipeline: any MTLRenderPipelineState
	/// Bound in a slot the engine left empty, which OpenGL samples as opaque black.
	private let missingTexture: any MTLTexture

	private var target = Target.window
	/// The window's clears wait for its pass at the end of the frame, so that the drawable is
	/// acquired as late as possible; nothing can see the window before then.
	private var windowClear = PendingClear()
	private var framebufferClear = PendingClear()
	private var isDepthTestEnabled = false
	private var blendMode = BlendMode.none
	private var scissor: Scissor?
	/// The drawable's insets that the window target keeps out of, as the engine set them.
	private var windowInsets = WindowInsets.zero

	private var commandBuffer: (any MTLCommandBuffer)?
	private var encoder: (any MTLRenderCommandEncoder)?
	private var passBindings = PassBindings(clipYSign: 1)
	private var drawable: (any CAMetalDrawable)?
	/// Whether no pass has drawn into `drawable` yet; until one does, its texels are undefined.
	private var drawableIsFresh = false
	/// The serial of the open command buffer, or of the next one.
	private var serial: UInt64 = 1
	private var inFlight: [(buffer: any MTLCommandBuffer, serial: UInt64)] = []
	/// Vertex buffers that got pieces in the open command buffer. They must be folded before it
	/// is committed: the ring reuses the pieces' memory once it completes.
	private var unfolded: [VertexBuffer] = []
	private var messages = Messages()
	private var stats = yrm_stats()

	/// Compiles the shaders in `shaderDirectory`. Given the game window's view (an
	/// SDL_MetalView), presents to its layer; without one, it only draws offscreen.
	convenience init(view: UnsafeMutableRawPointer?, shaderDirectory: String) throws {
		try self.init(shaderDirectory: shaderDirectory) { device in
			try view.map { try WindowPresenter(view: $0, device: device) }
		}
	}

	/// Compiles the shaders in `shaderDirectory`, and presents through what `makePresenter`
	/// returns for the context's device; with nil, it only draws offscreen.
	init(shaderDirectory: String, makePresenter: (any MTLDevice) throws -> (any Presenter)?) throws {
		guard let device = MTLCreateSystemDefaultDevice() else {
			throw RendererError("this computer has no Metal device")
		}

		guard let queue = device.makeCommandQueue() else {
			throw RendererError("Metal gave no command queue")
		}

		self.device = device
		self.queue = queue
		library = try Shader.makeLibrary(device: device, directory: shaderDirectory)
		ring = UploadRing(device: device, progress: progress)
		presenter = try makePresenter(device)
		samplers = try [MTLSamplerMinMagFilter.nearest, .linear].map { try Self.makeSampler(device: device, filter: $0) }
		testDepth = try Self.makeDepthState(device: device, compare: .lessEqual, write: true)
		ignoreDepth = try Self.makeDepthState(device: device, compare: .always, write: false)
		overwriteDepth = try Self.makeDepthState(device: device, compare: .always, write: true)
		clearColorPipeline = try Self.makeClearPipeline(device: device, library: library, writesColor: true)
		clearDepthPipeline = try Self.makeClearPipeline(device: device, library: library, writesColor: false)
		missingTexture = try Self.makeMissingTexture(device: device)
	}

	deinit {
		// Metal requires an encoder to end before it goes, with every store action chosen; the
		// unfinished frame is dropped.
		if case .framebuffer = target {
			encoder?.setDepthStoreAction(.dontCare)
		}

		encoder?.endEncoding()
	}

	// MARK: Context

	var deviceName: String {
		device.name
	}

	func setVSync(_ enabled: Bool) {
		presenter?.vsync = enabled
	}

	/// The edges of the window's view that the system covers, in points; none without a window.
	var safeAreaInsets: SafeAreaInsets {
		presenter?.safeAreaInsets ?? .zero
	}

	func statistics() -> yrm_stats {
		var statistics = stats
		statistics.ring_bytes = ring.uploadedBytes
		statistics.gpu_milliseconds = reports.lastFrameMilliseconds
		return statistics
	}

	/// Reports a misuse of the C API once per kind, as the context's own reports are.
	func report(_ kind: String, _ message: String) {
		messages.report(kind, message)
	}

	/// The oldest report the engine hasn't read.
	func nextMessage() -> String? {
		if let error = reports.takeError() {
			messages.report("gpu-error", "the GPU failed a command buffer: \(error)")
		}

		return messages.next()
	}

	// MARK: Resources

	func makeVertexBuffer(vertexSize: Int, vertexCount: Int) -> VertexBuffer? {
		VertexBuffer(device: device, vertexSize: vertexSize, vertexCount: vertexCount)
	}

	func makeIndexBuffer(indices: UnsafePointer<UInt32>, count: Int) -> IndexBuffer? {
		IndexBuffer(device: device, indices: indices, count: count)
	}

	func makeTexture() -> Texture {
		Texture(device: device, progress: progress)
	}

	func makeFramebuffer(width: Int, height: Int, clearColor: MTLClearColor) -> Framebuffer? {
		guard width > 0, height > 0 else {
			return nil
		}

		return Framebuffer(device: device, width: width, height: height, clearColor: clearColor)
	}

	func makeShader(vertexName: String, fragmentName: String, stride: Int, attributes: [VertexAttribute]) throws -> Shader {
		try Shader(device: device, library: library, vertexName: vertexName, fragmentName: fragmentName,
			stride: stride, attributes: attributes)
	}

	/// Writes `count` vertices of `buffer` from vertex `first`, without changing what the draws
	/// encoded before read.
	func write(_ buffer: VertexBuffer, first: Int, data: UnsafeRawPointer?, count: Int) {
		guard first >= 0, count >= 0, count <= buffer.vertexCount - first else {
			messages.report("vertex-write", "a vertex write reaching past the end of its buffer was skipped")
			return
		}

		guard count > 0 else {
			return
		}

		guard let data else {
			messages.report("vertex-data", "a vertex write without vertices was skipped")
			return
		}

		let hadPieces = !buffer.pieces.isEmpty
		if buffer.write(first: first, data: data, count: count, ring: ring, progress: progress, serial: serial),
			!hadPieces {
			unfolded.append(buffer)
		}

		stats.upload_bytes += UInt64(count * buffer.vertexSize)
	}

	func write(_ texture: Texture, bgra: UnsafePointer<UInt8>?, width: Int, height: Int) {
		guard canWrite(texture, width: width, height: height, hasTexels: bgra != nil) else {
			return
		}

		if texture.setData(bgra: bgra, width: width, height: height) {
			stats.upload_bytes += UInt64(width * height * 4)
		} else {
			reportNoMemory(width: width, height: height)
		}
	}

	func write(_ texture: Texture, rgba: UnsafePointer<Float>?, width: Int, height: Int) {
		guard canWrite(texture, width: width, height: height, hasTexels: rgba != nil) else {
			return
		}

		if texture.setFloatData(rgba: rgba, width: width, height: height) {
			stats.upload_bytes += UInt64(width * height * 8)
		} else {
			reportNoMemory(width: width, height: height)
		}
	}

	/// Copies a rectangle of the bound framebuffer into `texture`, which becomes that size, as
	/// glCopyTexImage2D does.
	func copy(into texture: Texture, x: Int, y: Int, width: Int, height: Int) {
		guard case .framebuffer(let framebuffer) = target, let source = framebuffer.color.current else {
			messages.report("window-copy", "copies come from framebuffers; one from the window was skipped")
			return
		}

		guard !texture.isAttachment, width > 0, height > 0 else {
			messages.report("copy-into", "a copy into a framebuffer's texture, or of no pixels, was skipped")
			return
		}

		let left = max(x, 0)
		let firstRow = max(y, 0)
		let right = min(x + width, source.width)
		let endRow = min(y + height, source.height)
		guard left < right, firstRow < endRow else {
			messages.report("copy-outside", "a copy from outside the framebuffer was skipped")
			return
		}

		flushPendingClear()
		split()
		guard let blit = encodingCommandBuffer()?.makeBlitCommandEncoder() else {
			messages.report("copy-blit", "Metal gave no blit encoder, so a copy into a texture was skipped")
			return
		}

		// The texture takes its new backing only once the copy is sure to be encoded, so a
		// skipped copy leaves it as it was.
		guard let destination = texture.backingForCopy(width: width, height: height) else {
			blit.endEncoding()
			reportNoMemory(width: width, height: height)
			return
		}

		blit.copy(from: source, sourceSlice: 0, sourceLevel: 0, sourceOrigin: MTLOrigin(x: left, y: firstRow, z: 0),
			sourceSize: MTLSize(width: right - left, height: endRow - firstRow, depth: 1), to: destination,
			destinationSlice: 0, destinationLevel: 0, destinationOrigin: MTLOrigin(x: left - x, y: firstRow - y, z: 0))
		blit.endEncoding()
		texture.lastUse = serial
		framebuffer.color.lastUse = serial
	}

	/// Copies `texture`'s texels into `bytes` once the GPU has done every write before this
	/// call, as glGetTexImage does. It waits for the GPU, so the engine only reads back for
	/// screenshots.
	func read(_ texture: Texture, into bytes: UnsafeMutableRawBufferPointer) throws {
		guard let backing = texture.current else {
			return
		}

		guard backing.pixelFormat == .bgra8Unorm else {
			throw RendererError("only BGRA textures can be read back")
		}

		let bytesPerRow = backing.width * 4
		let length = bytesPerRow * backing.height
		guard bytes.count >= length, let destination = bytes.baseAddress else {
			throw RendererError("reading back a \(backing.width)×\(backing.height) texture needs \(length) bytes, not \(bytes.count)")
		}

		guard let staging = device.makeBuffer(length: length, options: .storageModeShared) else {
			throw RendererError("no memory to read back a \(backing.width)×\(backing.height) texture")
		}

		if case .framebuffer(let bound) = target, bound.color === texture {
			flushPendingClear()
		}

		split()
		guard let blit = encodingCommandBuffer()?.makeBlitCommandEncoder() else {
			throw RendererError("Metal gave no blit encoder to read back a texture")
		}

		blit.copy(from: backing, sourceSlice: 0, sourceLevel: 0, sourceOrigin: MTLOrigin(x: 0, y: 0, z: 0),
			sourceSize: MTLSize(width: backing.width, height: backing.height, depth: 1), to: staging,
			destinationOffset: 0, destinationBytesPerRow: bytesPerRow, destinationBytesPerImage: length)
		blit.endEncoding()
		texture.lastUse = serial
		guard let committed = commit(endsFrame: false) else {
			throw RendererError("Metal gave no command buffer to read back a texture")
		}

		committed.buffer.waitUntilCompleted()
		progress.complete(committed.serial)
		if let error = committed.buffer.error {
			throw RendererError("the GPU failed to read back a texture: \(error.localizedDescription)")
		}

		destination.copyMemory(from: staging.contents(), byteCount: length)
	}

	// MARK: Targets and state

	/// Makes `framebuffer` the target, cleared to its colour and depth 1, as binding one of the
	/// engine's OpenGL framebuffers does.
	func bind(_ framebuffer: Framebuffer) {
		leaveTarget()
		target = .framebuffer(framebuffer)
		framebufferClear = PendingClear(color: framebuffer.clearColor, depth: true)
	}

	func bindWindow() {
		guard case .framebuffer = target else {
			return
		}

		leaveTarget()
		target = .window
	}

	/// Forgets `framebuffer`, which the engine destroyed; if it is bound, the window becomes the
	/// target, as when OpenGL deletes the bound framebuffer.
	func forget(_ framebuffer: Framebuffer) {
		guard case .framebuffer(let bound) = target, bound === framebuffer else {
			return
		}

		endPass(keepingDepth: false)
		target = .window
	}

	/// Clears the bound target inside the scissor to (0, 0, 0, 1) and depth 1, as the engine's
	/// OpenGL clears do. A whole-target clear before any draw becomes the pass's load action,
	/// which clears the window's bands with it; any other clear is a quad, since a Metal pass
	/// can't be cleared partway.
	func clear(color: Bool, depth: Bool) {
		guard color || depth, let rect = scissorRect() else {
			return
		}

		if encoder == nil, targetArea.isWhole(rect) {
			switch target {
			case .window:
				windowClear.add(color: color, depth: depth)
			case .framebuffer:
				framebufferClear.add(color: color, depth: depth)
			}

			return
		}

		guard let encoder = renderEncoder() else {
			return
		}

		passBindings.bind(color ? clearColorPipeline : clearDepthPipeline, on: encoder)
		passBindings.bind(depth ? overwriteDepth : ignoreDepth, on: encoder)
		passBindings.bind(scissor: rect, on: encoder)
		encoder.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3)
		stats.draws += 1
	}

	/// On: less-or-equal, writing depth. Off: every fragment passes and depth stays, as with
	/// OpenGL's depth test disabled.
	func setDepthTest(_ enabled: Bool) {
		isDepthTestEnabled = enabled
	}

	func setBlendMode(_ value: Int32) {
		guard let mode = BlendMode(rawValue: value) else {
			messages.report("blend-mode", "blend mode \(value) isn't one of the engine's; the mode didn't change")
			return
		}

		blendMode = mode
	}

	func setScissor(x: Int, y: Int, width: Int, height: Int) {
		scissor = Scissor(x: x, y: y, width: max(width, 0), height: max(height, 0))
	}

	func disableScissor() {
		scissor = nil
	}

	/// Keeps the window target out of `insets` of the drawable, in pixels: the window the engine
	/// draws into, clears and scissors is the drawable's rectangle inside them, and the bands
	/// around it stay black (docs/design/adaptive-ui.md, "The safe area"). An open window pass
	/// moves its later draws there at once, as a new OpenGL viewport would.
	func setWindowInsets(_ insets: WindowInsets) {
		let before = windowArea
		windowInsets = insets
		let after = windowArea
		if case .window = target, let encoder, after != before {
			encoder.setViewport(after.viewport)
		}
	}

	// MARK: Drawing

	/// Draws `call` with the current state; `texture(slot)` is the texture the engine set in each
	/// of the shader's slots.
	func draw(_ call: DrawCall, texture: (Int) -> Texture?) {
		guard isDrawable(call), call.count > 0, let scissorRect = scissorRect() else {
			return
		}

		let pipeline: any MTLRenderPipelineState
		do {
			pipeline = try call.shader.pipeline(device: device, blendMode: blendMode)
		} catch {
			messages.report("pipeline", "a render pipeline failed to build, so its draws are skipped: \(error)")
			return
		}

		let runs = vertexRuns(of: call)
		guard let encoder = renderEncoder() else {
			return
		}

		passBindings.bind(pipeline, on: encoder)
		passBindings.bind(isDepthTestEnabled ? testDepth : ignoreDepth, on: encoder)
		passBindings.bind(scissor: scissorRect, on: encoder)
		passBindings.bindPass(vertex: call.shader.vertexReadsPass, fragment: call.shader.fragmentReadsPass, on: encoder)
		if let bytes = call.vertexUniforms.baseAddress, !call.vertexUniforms.isEmpty {
			encoder.setVertexBytes(bytes, length: call.vertexUniforms.count, index: Shader.uniformsIndex)
		}

		if let bytes = call.fragmentUniforms.baseAddress, !call.fragmentUniforms.isEmpty {
			encoder.setFragmentBytes(bytes, length: call.fragmentUniforms.count, index: Shader.uniformsIndex)
		}

		setTextures(of: call.shader, texture: texture, on: encoder)
		encode(runs, of: call, on: encoder)
	}

	/// Ends the frame: the window shows what was drawn to it, and the GPU gets the frame's work.
	func present() {
		flushPendingClear()
		endPass(keepingDepth: true)
		if case .framebuffer = target, !windowClear.isEmpty {
			// OpenGL clears the window when asked, whatever is bound when the frame is presented.
			let bound = target
			target = .window
			flushPendingClear()
			endPass(keepingDepth: true)
			target = bound
		}

		let shown = drawable
		if let shown, let buffer = encodingCommandBuffer() {
			#if targetEnvironment(simulator)
			// The simulator's Metal can't hold a frame back, so there frames come at the pace of the Mac's display.
			buffer.present(shown)
			#else
			if let duration = presenter?.minimumFrameDuration() {
				buffer.present(shown, afterMinimumDuration: duration)
			} else {
				buffer.present(shown)
			}
			#endif

			stats.shown_frames += 1
		}

		drawable = nil
		windowClear = PendingClear()
		commit(endsFrame: true)
		stats.drawable_wait_milliseconds = Self.milliseconds(drawableWait)
		stats.gpu_wait_milliseconds = Self.milliseconds(gpuWait)
		drawableWait = .zero
		gpuWait = .zero
		stats.frames += 1
		stats.peak_allocated_bytes = max(stats.peak_allocated_bytes, UInt64(device.currentAllocatedSize))
		presenter?.endFrame(visible: shown != nil)
	}

	/// `duration` in milliseconds, as the stats report times.
	private static func milliseconds(_ duration: Duration) -> Double {
		let components = duration.components
		return Double(components.seconds) * 1000 + Double(components.attoseconds) / 1e15
	}

	private func isDrawable(_ call: DrawCall) -> Bool {
		let shader = call.shader
		let limit = call.indices?.count ?? call.vertices.vertexCount
		if call.primitive != Int32(YRM_PRIMITIVE_TRIANGLE_LIST) {
			messages.report("primitive", "only triangle lists, the engine's only primitive, are drawn; a draw was skipped")
		} else if call.vertexUniforms.count != shader.vertexBlockSize || call.fragmentUniforms.count != shader.fragmentBlockSize {
			messages.report("uniforms", "a draw whose uniform blocks aren't its shader's size was skipped")
		} else if call.textureCount != shader.textureSlots.count {
			messages.report("textures", "a draw whose texture slots aren't its shader's was skipped")
		} else if call.vertices.vertexSize != shader.stride {
			messages.report("stride", "a draw whose vertices aren't the size its shader reads was skipped")
		} else if call.first < 0 || call.count < 0 || call.count > limit - call.first {
			messages.report("range", "a draw reaching past the end of its buffer was skipped")
		} else if let indices = call.indices, indices.isQuads,
			(call.first + call.count + 5) / 6 * 4 > call.vertices.vertexCount {
			messages.report("range", "a draw reaching past the end of its buffer was skipped")
		} else {
			return true
		}

		return false
	}

	/// Splits a draw by where its vertices are: the base, or pieces written while the GPU read
	/// the base. A quad draw splits between quads and a triangle draw between triangles. A draw
	/// that can't be split that way (the engine has none) folds the pieces first.
	private func vertexRuns(of call: DrawCall) -> VertexRuns {
		let pieces = call.vertices.pieces
		guard !pieces.isEmpty else {
			return .base
		}

		if let indices = call.indices {
			if indices.isQuads, call.first % 6 == 0, call.count % 6 == 0,
				pieces.sources(of: call.first / 6 * 4..<(call.first + call.count) / 6 * 4, verticesPerPrimitive: 4, into: &splitRuns) {
				return .runs
			}
		} else if pieces.sources(of: call.first..<call.first + call.count, verticesPerPrimitive: 3, into: &splitRuns) {
			return .runs
		}

		messages.report("early-fold", "a draw that pieces would split mid-primitive folded its vertex buffer first")
		split()
		fold([call.vertices])
		return .base
	}

	private func encode(_ runs: VertexRuns, of call: DrawCall, on encoder: any MTLRenderCommandEncoder) {
		let vertices = call.vertices
		switch runs {
		case .base:
			passBindings.bind(vertices: vertices.base, offset: 0, on: encoder)
			vertices.lastUse = serial
			if let indices = call.indices {
				encoder.drawIndexedPrimitives(type: .triangle, indexCount: call.count, indexType: .uint32,
					indexBuffer: indices.buffer, indexBufferOffset: call.first * MemoryLayout<UInt32>.size)
			} else {
				encoder.drawPrimitives(type: .triangle, vertexStart: call.first, vertexCount: call.count)
			}

			stats.draws += 1
		case .runs:
			for source in splitRuns {
				switch source.location {
				case .base:
					passBindings.bind(vertices: vertices.base, offset: source.vertices.lowerBound * vertices.vertexSize,
						on: encoder)
					vertices.lastUse = serial
				case .piece(let storage, let offset):
					passBindings.bind(vertices: storage, offset: offset, on: encoder)
				}

				// Each run is bound from its first vertex, so it draws from index (or vertex) 0.
				if let indices = call.indices {
					encoder.drawIndexedPrimitives(type: .triangle, indexCount: source.vertices.count / 4 * 6,
						indexType: .uint32, indexBuffer: indices.buffer, indexBufferOffset: 0)
				} else {
					encoder.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: source.vertices.count)
				}
			}

			stats.draws += UInt64(splitRuns.count)
		}
	}

	private func setTextures(of shader: Shader, texture: (Int) -> Texture?, on encoder: any MTLRenderCommandEncoder) {
		for slot in shader.textureSlots.indices {
			let bound = texture(slot)
			if shader.textureSlots[slot] != nil {
				if let bound, let backing = bound.current {
					passBindings.bind(backing, fragmentSlot: slot, on: encoder)
					bound.lastUse = serial
				} else {
					passBindings.bind(missingTexture, fragmentSlot: slot, on: encoder)
				}
			}

			if shader.samplerSlots[slot] {
				passBindings.bind(samplers[Int((bound?.filter ?? .nearest).rawValue)], fragmentSlot: slot, on: encoder)
			}
		}
	}

	// MARK: Passes and command buffers

	private var targetArea: TargetArea {
		switch target {
		case .framebuffer(let framebuffer):
			.framebuffer(width: framebuffer.color.width, height: framebuffer.color.height)
		case .window:
			windowArea
		}
	}

	private var windowArea: TargetArea {
		let size = drawableSize
		return .window(drawableWidth: size.width, height: size.height, insets: windowInsets)
	}

	/// The size of the frame's drawable or, before the frame has one, of the layer's drawables.
	private var drawableSize: (width: Int, height: Int) {
		drawable.map { ($0.texture.width, $0.texture.height) } ?? presenter?.drawableSize ?? (0, 0)
	}

	/// The scissor as Metal takes it for the bound target; nil when no pixel is inside it.
	private func scissorRect() -> MTLScissorRect? {
		targetArea.scissorRect(scissor)
	}

	/// The open render pass on the bound target, opened if needed with the pending clears as its
	/// load actions; nil when there is nothing to draw into, such as a hidden window.
	private func renderEncoder() -> (any MTLRenderCommandEncoder)? {
		if let encoder {
			return encoder
		}

		let descriptor = MTLRenderPassDescriptor()
		let clipYSign: Float
		switch target {
		case .framebuffer(let framebuffer):
			guard let color = framebuffer.color.current else {
				return nil
			}

			configure(descriptor.colorAttachments[0], texture: color, clear: framebufferClear.color)
			descriptor.depthAttachment.texture = framebuffer.depth
			descriptor.depthAttachment.loadAction = framebufferClear.depth ? .clear : .load
			// Chosen when the pass ends: stored only if the pass resumes after a split.
			descriptor.depthAttachment.storeAction = .unknown
			clipYSign = -1
		case .window:
			guard let attachments = windowAttachments() else {
				return nil
			}

			if !drawableIsFresh, !windowClear.depth {
				messages.report("window-depth", "the window's depth can't outlive a split pass; it was cleared")
			}

			configure(descriptor.colorAttachments[0], texture: attachments.color,
				clear: windowClear.color ?? (drawableIsFresh ? Self.black : nil))
			descriptor.depthAttachment.texture = attachments.depth
			descriptor.depthAttachment.loadAction = .clear
			descriptor.depthAttachment.storeAction = .dontCare
			clipYSign = 1
		}

		descriptor.depthAttachment.clearDepth = 1
		guard let encoder = encodingCommandBuffer()?.makeRenderCommandEncoder(descriptor: descriptor) else {
			messages.report("render-pass", "Metal gave no render pass encoder; draws were skipped")
			return nil
		}

		// Spent only once a pass will apply them, so a pass that fails to open leaves them to the next.
		switch target {
		case .framebuffer(let framebuffer):
			framebufferClear = PendingClear()
			framebuffer.color.lastUse = serial
		case .window:
			windowClear = PendingClear()
			drawableIsFresh = false
			placeWindow(on: encoder)
		}

		passBindings = PassBindings(clipYSign: clipYSign)
		stats.render_passes += 1
		self.encoder = encoder
		return encoder
	}

	/// Spreads a new window pass's clip space over the window target alone, where a pass by
	/// itself spreads it over the whole drawable. The bands outside keep the black that each
	/// frame's first window pass clears the drawable to, as its load action. Insets that had to
	/// be cut to fit the drawable are reported once.
	private func placeWindow(on encoder: any MTLRenderCommandEncoder) {
		let size = drawableSize
		let fitted = windowInsets.fitted(width: size.width, height: size.height)
		if fitted != windowInsets {
			messages.report("window-insets", "the window's insets (\(windowInsets)) don't fit its "
				+ "\(size.width)×\(size.height) drawable; it was drawn inside (\(fitted))")
		}

		let area = windowArea
		if !area.coversTexture {
			encoder.setViewport(area.viewport)
		}
	}

	private func configure(_ attachment: MTLRenderPassColorAttachmentDescriptor, texture: any MTLTexture,
		clear: MTLClearColor?) {
		attachment.texture = texture
		attachment.loadAction = clear == nil ? .load : .clear
		attachment.clearColor = clear ?? Self.black
		attachment.storeAction = .store
	}

	/// The window's drawable and depth, acquiring the drawable at the frame's first window pass,
	/// as late as possible; nil while the window can't be seen.
	private func windowAttachments() -> (color: any MTLTexture, depth: any MTLTexture)? {
		// Without a presenter the window is 0×0, so no draw or clear gets this far.
		guard let presenter else {
			return nil
		}

		if drawable == nil {
			guard presenter.isVisible else {
				return nil
			}

			// Timed before the check: a drawable that never comes is the longest wait of all.
			let start = ContinuousClock.now
			let next = presenter.nextDrawable()
			drawableWait += ContinuousClock.now - start
			guard let next else {
				return nil
			}

			drawable = next
			drawableIsFresh = true
		}

		guard let drawable, let depth = presenter.depthTexture(width: drawable.texture.width, height: drawable.texture.height) else {
			return nil
		}

		return (drawable.texture, depth)
	}

	/// Opens a pass on the bound target if a clear is pending, so that the clear happens even
	/// when nothing is drawn.
	private func flushPendingClear() {
		guard encoder == nil else {
			return
		}

		switch target {
		case .window where !windowClear.isEmpty, .framebuffer where !framebufferClear.isEmpty:
			_ = renderEncoder()
		default:
			break
		}
	}

	/// Ends work on the bound target before another is bound. A framebuffer still gets its
	/// pending clear, because its texture may be drawn with later.
	private func leaveTarget() {
		if case .framebuffer = target {
			flushPendingClear()
		}

		endPass(keepingDepth: false)
	}

	/// Ends the open pass for work a render pass can't do. The pass resumes at the next draw
	/// with everything drawn so far.
	private func split() {
		guard encoder != nil else {
			return
		}

		stats.splits += 1
		endPass(keepingDepth: true)
	}

	/// Ends the open pass and folds the pieces written during it. A framebuffer keeps its depth
	/// only when the pass will resume: binding it again clears the depth anyway.
	private func endPass(keepingDepth: Bool) {
		guard let encoder else {
			return
		}

		if case .framebuffer = target {
			encoder.setDepthStoreAction(keepingDepth ? .store : .dontCare)
		}

		encoder.endEncoding()
		self.encoder = nil
		// Lets go of what the pass bound, which the GPU holds on to as long as it needs it.
		passBindings = PassBindings(clipYSign: 1)
		foldUnfolded()
	}

	private func foldUnfolded() {
		fold(unfolded)
		unfolded.removeAll(keepingCapacity: true)
	}

	/// Copies `buffers`' pieces into their bases in one blit pass. Metal orders it after every
	/// earlier read of those bases.
	private func fold(_ buffers: [VertexBuffer]) {
		guard buffers.contains(where: { !$0.pieces.isEmpty }) else {
			return
		}

		guard let blit = encodingCommandBuffer()?.makeBlitCommandEncoder() else {
			messages.report("fold", "Metal gave no blit encoder; vertices written while drawing may be lost")
			return
		}

		for buffer in buffers {
			stats.folds += UInt64(buffer.fold(with: blit, serial: serial))
		}

		blit.endEncoding()
	}

	/// The command buffer work is encoded into now, made on first use.
	private func encodingCommandBuffer() -> (any MTLCommandBuffer)? {
		if let commandBuffer {
			return commandBuffer
		}

		guard let made = queue.makeCommandBuffer() else {
			messages.report("command-buffer", "Metal gave no command buffer; work was skipped")
			return nil
		}

		commandBuffer = made
		return made
	}

	/// Commits the open command buffer, its pieces folded first, and then, with
	/// `maxCommandBuffersInFlight` still running, waits for the oldest. Nil when nothing was
	/// encoded since the last commit.
	@discardableResult
	private func commit(endsFrame: Bool) -> (buffer: any MTLCommandBuffer, serial: UInt64)? {
		assert(encoder == nil, "a pass must end before its command buffer is committed")
		foldUnfolded()
		guard let buffer = commandBuffer else {
			return nil
		}

		let committed = serial
		buffer.addCompletedHandler { [progress, reports] buffer in
			reports.completed(buffer, endsFrame: endsFrame)
			progress.complete(committed)
		}

		buffer.commit()
		commandBuffer = nil
		serial += 1
		inFlight.append((buffer, committed))
		throttle()
		return (buffer, committed)
	}

	private func throttle() {
		inFlight.removeAll { progress.isIdle(lastUse: $0.serial) }
		while inFlight.count >= Self.maxCommandBuffersInFlight {
			let oldest = inFlight.removeFirst()
			let start = ContinuousClock.now
			oldest.buffer.waitUntilCompleted()
			gpuWait += ContinuousClock.now - start
			// The completion handler may not have run yet, and the ring must see the chunk free.
			progress.complete(oldest.serial)
		}
	}

	/// Whether a write of `width` × `height` texels can go into `texture`. C# pins an empty
	/// array as NULL, so texels may be missing when there are none to write.
	private func canWrite(_ texture: Texture, width: Int, height: Int, hasTexels: Bool) -> Bool {
		if texture.isAttachment {
			messages.report("attachment-write", "a write to a framebuffer's texture was skipped; only the GPU draws into it")
		} else if width < 0 || height < 0 {
			messages.report("texture-size", "a texture write with a negative size was skipped")
		} else if !hasTexels, width > 0, height > 0 {
			messages.report("texture-data", "a texture write without texels was skipped")
		} else {
			return true
		}

		return false
	}

	private func reportNoMemory(width: Int, height: Int) {
		messages.report("texture-memory", "there was no memory for a \(width)×\(height) texture; it kept its old texels")
	}

	// MARK: Fixed objects

	private static func makeSampler(device: any MTLDevice, filter: MTLSamplerMinMagFilter) throws -> any MTLSamplerState {
		let descriptor = MTLSamplerDescriptor()
		descriptor.minFilter = filter
		descriptor.magFilter = filter
		descriptor.sAddressMode = .clampToEdge
		descriptor.tAddressMode = .clampToEdge
		guard let sampler = device.makeSamplerState(descriptor: descriptor) else {
			throw RendererError("Metal gave no sampler")
		}

		return sampler
	}

	private static func makeDepthState(device: any MTLDevice, compare: MTLCompareFunction, write: Bool) throws
		-> any MTLDepthStencilState {
		let descriptor = MTLDepthStencilDescriptor()
		descriptor.depthCompareFunction = compare
		descriptor.isDepthWriteEnabled = write
		guard let state = device.makeDepthStencilState(descriptor: descriptor) else {
			throw RendererError("Metal gave no depth state")
		}

		return state
	}

	/// The pipeline of the clear quad, which writes depth 1 and, with `writesColor`, opaque black.
	private static func makeClearPipeline(device: any MTLDevice, library: any MTLLibrary, writesColor: Bool) throws
		-> any MTLRenderPipelineState {
		guard let vertex = library.makeFunction(name: "yr_clear_vertex"),
			let fragment = library.makeFunction(name: "yr_clear_fragment")
		else {
			throw RendererError("the shaders have no yr_clear_vertex and yr_clear_fragment")
		}

		let descriptor = MTLRenderPipelineDescriptor()
		descriptor.vertexFunction = vertex
		descriptor.fragmentFunction = fragment
		descriptor.colorAttachments[0].pixelFormat = .bgra8Unorm
		descriptor.colorAttachments[0].writeMask = writesColor ? .all : []
		descriptor.depthAttachmentPixelFormat = .depth32Float
		return try device.makeRenderPipelineState(descriptor: descriptor)
	}

	private static func makeMissingTexture(device: any MTLDevice) throws -> any MTLTexture {
		let descriptor = MTLTextureDescriptor.texture2DDescriptor(
			pixelFormat: .bgra8Unorm, width: 1, height: 1, mipmapped: false)
		descriptor.usage = .shaderRead
		descriptor.storageMode = .shared
		guard let texture = device.makeTexture(descriptor: descriptor) else {
			throw RendererError("Metal gave no texture for empty texture slots")
		}

		let opaqueBlack: [UInt8] = [0, 0, 0, 255]
		texture.replace(region: MTLRegionMake2D(0, 0, 1, 1), mipmapLevel: 0, withBytes: opaqueBlack, bytesPerRow: 4)
		return texture
	}
}
