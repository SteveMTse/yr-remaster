import CYRMetal
import Metal

// The C API, declared and documented in yrmetal.h. `@c @implementation` makes the compiler check each
// function's signature against its declaration there.

/// Runs one call of the C API in an autorelease pool of its own. The engine's loop, not AppKit's, runs
/// the game thread, so no pool is drained around these calls, and the command buffers, encoders and
/// drawables Metal hands out autoreleased would pile up for as long as the game runs (D-030).
@discardableResult
private func drained<Result>(_ body: () throws -> Result) rethrows -> Result {
	try autoreleasepool(invoking: body)
}

@c @implementation public func yrm_context_create(_ view: UnsafeMutableRawPointer?, _ shaderDirectory: UnsafePointer<CChar>?,
	_ errorBuffer: UnsafeMutablePointer<CChar>?, _ errorCapacity: Int32) -> OpaquePointer? {
	return drained {
		guard let shaderDirectory = shaderDirectory.map(String.init(cString:)) else {
			copyText("no shader directory was given", to: errorBuffer, capacity: errorCapacity)
			return nil
		}

		do {
			return Handle.retain(try Context(view: view, shaderDirectory: shaderDirectory))
		} catch {
			copyText(message(of: error), to: errorBuffer, capacity: errorCapacity)
			return nil
		}
	}
}

@c @implementation public func yrm_context_destroy(_ context: OpaquePointer?) {
	drained {
		Handle.release(context, as: Context.self)
	}
}

@c @implementation public func yrm_context_set_vsync(_ context: OpaquePointer?, _ enabled: Bool) {
	drained {
		Handle.object(context, as: Context.self)?.setVSync(enabled)
	}
}

@c @implementation public func yrm_context_device_name(_ context: OpaquePointer?, _ buffer: UnsafeMutablePointer<CChar>?,
	_ capacity: Int32) -> Int32 {
	return drained {
		guard let context = Handle.object(context, as: Context.self) else {
			return 0
		}

		return copyText(context.deviceName, to: buffer, capacity: capacity)
	}
}

@c @implementation public func yrm_context_stats(_ context: OpaquePointer?, _ stats: UnsafeMutablePointer<yrm_stats>?,
	_ size: Int32) {
	drained {
		guard let context = Handle.object(context, as: Context.self), let stats, size > 0 else {
			return
		}

		withUnsafeBytes(of: context.statistics()) {
			UnsafeMutableRawPointer(stats).copyMemory(from: $0.baseAddress!, byteCount: min(Int(size), $0.count))
		}
	}
}

@c @implementation public func yrm_context_next_message(_ context: OpaquePointer?, _ buffer: UnsafeMutablePointer<CChar>?,
	_ capacity: Int32) -> Int32 {
	return drained {
		guard let context = Handle.object(context, as: Context.self), let message = context.nextMessage() else {
			return 0
		}

		return copyText(message, to: buffer, capacity: capacity)
	}
}

@c @implementation public func yrm_bind_framebuffer(_ context: OpaquePointer?, _ framebuffer: OpaquePointer?) {
	drained {
		guard let context = Handle.object(context, as: Context.self) else {
			return
		}

		guard let target = Handle.object(framebuffer, as: Framebuffer.self) else {
			context.report("null-handle", "yrm_bind_framebuffer got a NULL handle; the call was skipped")
			return
		}

		context.bind(target)
	}
}

@c @implementation public func yrm_bind_window(_ context: OpaquePointer?) {
	drained {
		Handle.object(context, as: Context.self)?.bindWindow()
	}
}

@c @implementation public func yrm_present(_ context: OpaquePointer?) {
	drained {
		Handle.object(context, as: Context.self)?.present()
	}
}

@c @implementation public func yrm_window_safe_area(_ context: OpaquePointer?, _ top: UnsafeMutablePointer<Float>?,
	_ left: UnsafeMutablePointer<Float>?, _ bottom: UnsafeMutablePointer<Float>?,
	_ right: UnsafeMutablePointer<Float>?) {
	drained {
		guard let context = Handle.object(context, as: Context.self) else {
			return
		}

		let insets = context.safeAreaInsets
		top?.pointee = insets.top
		left?.pointee = insets.left
		bottom?.pointee = insets.bottom
		right?.pointee = insets.right
	}
}

@c @implementation public func yrm_allow_trackpad_glides() {
	drained {
		#if os(macOS)
		TrackpadGlide.allow()
		#endif
	}
}

@c @implementation public func yrm_window_watch_gestures(_ context: OpaquePointer?) -> Bool {
	return drained {
		Handle.object(context, as: Context.self)?.watchGestures() ?? false
	}
}

@c @implementation public func yrm_window_take_gestures(_ context: OpaquePointer?,
	_ gestures: UnsafeMutablePointer<yrm_gesture>?, _ capacity: Int32) -> Int32 {
	return drained {
		guard let context = Handle.object(context, as: Context.self), let gestures else {
			return 0
		}

		return Int32(context.takeGestures(into: gestures, capacity: Int(capacity)))
	}
}

@c @implementation public func yrm_clear(_ context: OpaquePointer?, _ color: Bool, _ depth: Bool) {
	drained {
		Handle.object(context, as: Context.self)?.clear(color: color, depth: depth)
	}
}

@c @implementation public func yrm_set_depth_test(_ context: OpaquePointer?, _ enabled: Bool) {
	drained {
		Handle.object(context, as: Context.self)?.setDepthTest(enabled)
	}
}

@c @implementation public func yrm_set_blend_mode(_ context: OpaquePointer?, _ mode: Int32) {
	drained {
		Handle.object(context, as: Context.self)?.setBlendMode(mode)
	}
}

@c @implementation public func yrm_set_scissor(_ context: OpaquePointer?, _ x: Int32, _ y: Int32, _ width: Int32,
	_ height: Int32) {
	drained {
		Handle.object(context, as: Context.self)?.setScissor(x: Int(x), y: Int(y), width: Int(width), height: Int(height))
	}
}

@c @implementation public func yrm_disable_scissor(_ context: OpaquePointer?) {
	drained {
		Handle.object(context, as: Context.self)?.disableScissor()
	}
}

@c @implementation public func yrm_vertex_buffer_create(_ context: OpaquePointer?, _ vertexSize: Int32,
	_ vertexCount: Int32) -> OpaquePointer? {
	return drained {
		guard let context = Handle.object(context, as: Context.self) else {
			return nil
		}

		guard vertexSize > 0, vertexCount >= 0 else {
			context.report("buffer-size", "a vertex buffer of \(vertexSize) × \(vertexCount) vertices was asked for; none was made")
			return nil
		}

		let bytes = Int(vertexSize) * Int(vertexCount)
		guard let buffer = context.makeVertexBuffer(vertexSize: Int(vertexSize), vertexCount: Int(vertexCount)) else {
			context.report("buffer-memory", "there was no memory for a vertex buffer of \(bytes) bytes")
			return nil
		}

		return Handle.retain(buffer)
	}
}

@c @implementation public func yrm_vertex_buffer_write(_ context: OpaquePointer?, _ buffer: OpaquePointer?,
	_ firstVertex: Int32, _ data: UnsafeRawPointer?, _ vertexCount: Int32) {
	drained {
		guard let context = Handle.object(context, as: Context.self) else {
			return
		}

		guard let vertices = Handle.object(buffer, as: VertexBuffer.self) else {
			context.report("null-handle", "yrm_vertex_buffer_write got a NULL handle; the call was skipped")
			return
		}

		context.write(vertices, first: Int(firstVertex), data: data, count: Int(vertexCount))
	}
}

@c @implementation public func yrm_vertex_buffer_destroy(_ context: OpaquePointer?, _ buffer: OpaquePointer?) {
	drained {
		guard let context = Handle.object(context, as: Context.self) else {
			return
		}

		guard let handle = buffer else {
			context.report("null-handle", "yrm_vertex_buffer_destroy got a NULL handle; the call was skipped")
			return
		}

		Handle.release(handle, as: VertexBuffer.self)
	}
}

@c @implementation public func yrm_index_buffer_create(_ context: OpaquePointer?, _ indices: UnsafePointer<UInt32>?,
	_ count: Int32) -> OpaquePointer? {
	return drained {
		guard let context = Handle.object(context, as: Context.self) else {
			return nil
		}

		guard let indices, count > 0 else {
			context.report("index-buffer", "an index buffer of \(count) indices was asked for; none was made")
			return nil
		}

		guard let buffer = context.makeIndexBuffer(indices: indices, count: Int(count)) else {
			context.report("buffer-memory", "there was no memory for an index buffer of \(Int(count) * 4) bytes")
			return nil
		}

		return Handle.retain(buffer)
	}
}

@c @implementation public func yrm_index_buffer_destroy(_ context: OpaquePointer?, _ buffer: OpaquePointer?) {
	drained {
		guard let context = Handle.object(context, as: Context.self) else {
			return
		}

		guard let handle = buffer else {
			context.report("null-handle", "yrm_index_buffer_destroy got a NULL handle; the call was skipped")
			return
		}

		Handle.release(handle, as: IndexBuffer.self)
	}
}

@c @implementation public func yrm_texture_create(_ context: OpaquePointer?) -> OpaquePointer? {
	return drained {
		guard let context = Handle.object(context, as: Context.self) else {
			return nil
		}

		return Handle.retain(context.makeTexture())
	}
}

@c @implementation public func yrm_texture_set_filter(_ context: OpaquePointer?, _ texture: OpaquePointer?, _ filter: Int32) {
	drained {
		guard let context = Handle.object(context, as: Context.self) else {
			return
		}

		guard let handle = Handle.object(texture, as: Texture.self) else {
			context.report("null-handle", "yrm_texture_set_filter got a NULL handle; the call was skipped")
			return
		}

		guard let filter = TextureFilter(rawValue: filter) else {
			context.report("filter", "texture filter \(filter) isn't one of the engine's; it didn't change")
			return
		}

		handle.filter = filter
	}
}

@c @implementation public func yrm_texture_set_data(_ context: OpaquePointer?, _ texture: OpaquePointer?,
	_ bgra: UnsafePointer<UInt8>?, _ width: Int32, _ height: Int32) {
	drained {
		guard let context = Handle.object(context, as: Context.self) else {
			return
		}

		guard let handle = Handle.object(texture, as: Texture.self) else {
			context.report("null-handle", "yrm_texture_set_data got a NULL handle; the call was skipped")
			return
		}

		context.write(handle, bgra: bgra, width: Int(width), height: Int(height))
	}
}

@c @implementation public func yrm_texture_set_float_data(_ context: OpaquePointer?, _ texture: OpaquePointer?,
	_ rgba: UnsafePointer<Float>?, _ width: Int32, _ height: Int32) {
	drained {
		guard let context = Handle.object(context, as: Context.self) else {
			return
		}

		guard let handle = Handle.object(texture, as: Texture.self) else {
			context.report("null-handle", "yrm_texture_set_float_data got a NULL handle; the call was skipped")
			return
		}

		context.write(handle, rgba: rgba, width: Int(width), height: Int(height))
	}
}

@c @implementation public func yrm_texture_copy_from_target(_ context: OpaquePointer?, _ texture: OpaquePointer?, _ x: Int32,
	_ y: Int32, _ width: Int32, _ height: Int32) {
	drained {
		guard let context = Handle.object(context, as: Context.self) else {
			return
		}

		guard let handle = Handle.object(texture, as: Texture.self) else {
			context.report("null-handle", "yrm_texture_copy_from_target got a NULL handle; the call was skipped")
			return
		}

		context.copy(into: handle, x: Int(x), y: Int(y), width: Int(width), height: Int(height))
	}
}

@c @implementation public func yrm_texture_get_data(_ context: OpaquePointer?, _ texture: OpaquePointer?,
	_ bgra: UnsafeMutablePointer<UInt8>?, _ capacity: Int32, _ errorBuffer: UnsafeMutablePointer<CChar>?,
	_ errorCapacity: Int32) -> Bool {
	return drained {
		guard let context = Handle.object(context, as: Context.self) else {
			return false
		}

		guard let handle = Handle.object(texture, as: Texture.self) else {
			context.report("null-handle", "yrm_texture_get_data got a NULL handle; the call was skipped")
			return false
		}

		guard capacity >= 0, bgra != nil || capacity == 0 else {
			copyText("no buffer to read the texture into", to: errorBuffer, capacity: errorCapacity)
			return false
		}

		do {
			try context.read(handle, into: UnsafeMutableRawBufferPointer(start: bgra, count: Int(capacity)))
			return true
		} catch {
			copyText(message(of: error), to: errorBuffer, capacity: errorCapacity)
			return false
		}
	}
}

@c @implementation public func yrm_texture_size(_ context: OpaquePointer?, _ texture: OpaquePointer?,
	_ width: UnsafeMutablePointer<Int32>?, _ height: UnsafeMutablePointer<Int32>?) {
	drained {
		guard let context = Handle.object(context, as: Context.self) else {
			return
		}

		guard let handle = Handle.object(texture, as: Texture.self) else {
			context.report("null-handle", "yrm_texture_size got a NULL handle; the call was skipped")
			return
		}

		width?.pointee = Int32(handle.width)
		height?.pointee = Int32(handle.height)
	}
}

@c @implementation public func yrm_texture_destroy(_ context: OpaquePointer?, _ texture: OpaquePointer?) {
	drained {
		guard let context = Handle.object(context, as: Context.self) else {
			return
		}

		guard let handle = texture else {
			context.report("null-handle", "yrm_texture_destroy got a NULL handle; the call was skipped")
			return
		}

		if let object = Handle.object(handle, as: Texture.self), object.isAttachment {
			context.report("attachment-destroy", "a framebuffer's texture goes with its framebuffer; destroying it was skipped")
			return
		}

		Handle.release(handle, as: Texture.self)
	}
}

@c @implementation public func yrm_framebuffer_create(_ context: OpaquePointer?, _ width: Int32, _ height: Int32,
	_ red: Float, _ green: Float, _ blue: Float, _ alpha: Float) -> OpaquePointer? {
	return drained {
		guard let context = Handle.object(context, as: Context.self) else {
			return nil
		}

		let clearColor = MTLClearColor(red: Double(red), green: Double(green), blue: Double(blue), alpha: Double(alpha))
		guard let framebuffer = context.makeFramebuffer(width: Int(width), height: Int(height), clearColor: clearColor) else {
			context.report("framebuffer", "a \(width)×\(height) framebuffer could not be made")
			return nil
		}

		return Handle.retain(framebuffer)
	}
}

@c @implementation public func yrm_framebuffer_texture(_ context: OpaquePointer?,
	_ framebuffer: OpaquePointer?) -> OpaquePointer? {
	return drained {
		guard let context = Handle.object(context, as: Context.self) else {
			return nil
		}

		guard let handle = Handle.object(framebuffer, as: Framebuffer.self) else {
			context.report("null-handle", "yrm_framebuffer_texture got a NULL handle; the call was skipped")
			return nil
		}

		return Handle.borrow(handle.color)
	}
}

@c @implementation public func yrm_framebuffer_destroy(_ context: OpaquePointer?, _ framebuffer: OpaquePointer?) {
	drained {
		guard let context = Handle.object(context, as: Context.self) else {
			return
		}

		guard let handle = framebuffer else {
			context.report("null-handle", "yrm_framebuffer_destroy got a NULL handle; the call was skipped")
			return
		}

		if let target = Handle.object(handle, as: Framebuffer.self) {
			context.forget(target)
		}

		Handle.release(handle, as: Framebuffer.self)
	}
}

@c @implementation public func yrm_shader_create(_ context: OpaquePointer?, _ vertexName: UnsafePointer<CChar>?,
	_ fragmentName: UnsafePointer<CChar>?, _ stride: Int32, _ attributes: UnsafePointer<yrm_vertex_attribute>?,
	_ attributeCount: Int32, _ errorBuffer: UnsafeMutablePointer<CChar>?, _ errorCapacity: Int32) -> OpaquePointer? {
	return drained {
		guard let context = Handle.object(context, as: Context.self) else {
			return nil
		}

		guard let vertexName = vertexName.map(String.init(cString:)), let fragmentName = fragmentName.map(String.init(cString:)),
			stride > 0, attributeCount >= 0, attributeCount == 0 || attributes != nil else {
			copyText("the shader's names, stride or attributes are missing", to: errorBuffer, capacity: errorCapacity)
			return nil
		}

		var layout = [VertexAttribute]()
		for attribute in UnsafeBufferPointer(start: attributes, count: Int(attributeCount)) {
			guard let name = attribute.name.map(String.init(cString:)) else {
				copyText("the shader's names, stride or attributes are missing", to: errorBuffer, capacity: errorCapacity)
				return nil
			}

			layout.append(VertexAttribute(name: name, type: attribute.type, components: Int(attribute.components),
				offset: Int(attribute.offset)))
		}

		do {
			return Handle.retain(try context.makeShader(vertexName: vertexName, fragmentName: fragmentName, stride: Int(stride),
				attributes: layout))
		} catch {
			copyText(message(of: error), to: errorBuffer, capacity: errorCapacity)
			return nil
		}
	}
}

@c @implementation public func yrm_shader_uniform_count(_ context: OpaquePointer?, _ shader: OpaquePointer?) -> Int32 {
	return drained {
		guard let context = Handle.object(context, as: Context.self) else {
			return 0
		}

		guard let program = Handle.object(shader, as: Shader.self) else {
			context.report("null-handle", "yrm_shader_uniform_count got a NULL handle; the call was skipped")
			return 0
		}

		return Int32(program.uniforms.count)
	}
}

@c @implementation public func yrm_shader_uniform(_ context: OpaquePointer?, _ shader: OpaquePointer?, _ index: Int32,
	_ info: UnsafeMutablePointer<yrm_uniform_info>?) -> Bool {
	return drained {
		guard let context = Handle.object(context, as: Context.self) else {
			return false
		}

		guard let program = Handle.object(shader, as: Shader.self) else {
			context.report("null-handle", "yrm_shader_uniform got a NULL handle; the call was skipped")
			return false
		}

		guard index >= 0, Int(index) < program.uniforms.count, let info else {
			return false
		}

		let uniform = program.uniforms[Int(index)]
		var result = yrm_uniform_info()
		withUnsafeMutableBytes(of: &result.name) { bytes in
			_ = copyText(uniform.name, to: bytes.baseAddress?.assumingMemoryBound(to: CChar.self), capacity: Int32(bytes.count))
		}

		result.stage = uniform.stage
		result.type = uniform.type
		result.offset = Int32(uniform.offset)
		info.pointee = result
		return true
	}
}

@c @implementation public func yrm_shader_block_size(_ context: OpaquePointer?, _ shader: OpaquePointer?,
	_ stage: Int32) -> Int32 {
	return drained {
		guard let context = Handle.object(context, as: Context.self) else {
			return 0
		}

		guard let program = Handle.object(shader, as: Shader.self) else {
			context.report("null-handle", "yrm_shader_block_size got a NULL handle; the call was skipped")
			return 0
		}

		switch stage {
		case Int32(YRM_STAGE_VERTEX):
			return Int32(program.vertexBlockSize)
		case Int32(YRM_STAGE_FRAGMENT):
			return Int32(program.fragmentBlockSize)
		default:
			context.report("stage", "block size \(stage) isn't one of the engine's stages; it wasn't answered")
			return 0
		}
	}
}

@c @implementation public func yrm_shader_texture_slot(_ context: OpaquePointer?, _ shader: OpaquePointer?,
	_ name: UnsafePointer<CChar>?) -> Int32 {
	return drained {
		guard let context = Handle.object(context, as: Context.self) else {
			return -1
		}

		guard let program = Handle.object(shader, as: Shader.self) else {
			context.report("null-handle", "yrm_shader_texture_slot got a NULL handle; the call was skipped")
			return -1
		}

		guard let name = name.map(String.init(cString:)) else {
			return -1
		}

		return Int32(program.textureSlot(named: name) ?? -1)
	}
}

@c @implementation public func yrm_shader_texture_slot_count(_ context: OpaquePointer?, _ shader: OpaquePointer?) -> Int32 {
	return drained {
		guard let context = Handle.object(context, as: Context.self) else {
			return 0
		}

		guard let program = Handle.object(shader, as: Shader.self) else {
			context.report("null-handle", "yrm_shader_texture_slot_count got a NULL handle; the call was skipped")
			return 0
		}

		return Int32(program.textureSlots.count)
	}
}

@c @implementation public func yrm_shader_destroy(_ context: OpaquePointer?, _ shader: OpaquePointer?) {
	drained {
		guard let context = Handle.object(context, as: Context.self) else {
			return
		}

		guard let handle = shader else {
			context.report("null-handle", "yrm_shader_destroy got a NULL handle; the call was skipped")
			return
		}

		Handle.release(handle, as: Shader.self)
	}
}

@c @implementation public func yrm_draw(_ context: OpaquePointer?, _ call: UnsafePointer<yrm_draw_call>?) {
	drained {
		guard let context = Handle.object(context, as: Context.self) else {
			return
		}

		guard let call = call.map({ $0.pointee }) else {
			context.report("draw-call", "yrm_draw got a NULL draw call; the draw was skipped")
			return
		}

		guard let shader = Handle.object(call.shader, as: Shader.self),
			let vertices = Handle.object(call.vertices, as: VertexBuffer.self) else {
			context.report("null-handle", "yrm_draw got a NULL handle; the call was skipped")
			return
		}

		guard call.vertex_uniforms_size >= 0, call.fragment_uniforms_size >= 0, call.texture_count >= 0,
			call.vertex_uniforms != nil || call.vertex_uniforms_size == 0,
			call.fragment_uniforms != nil || call.fragment_uniforms_size == 0,
			call.textures != nil || call.texture_count == 0 else {
			context.report("draw-call", "a draw with missing uniforms or textures was skipped")
			return
		}

		let vertexUniforms = UnsafeRawBufferPointer(start: call.vertex_uniforms, count: Int(call.vertex_uniforms_size))
		let fragmentUniforms = UnsafeRawBufferPointer(start: call.fragment_uniforms, count: Int(call.fragment_uniforms_size))
		let draw = DrawCall(shader: shader, vertices: vertices, indices: Handle.object(call.indices, as: IndexBuffer.self),
			primitive: call.primitive, first: Int(call.first), count: Int(call.count), vertexUniforms: vertexUniforms,
			fragmentUniforms: fragmentUniforms, textureCount: Int(call.texture_count))

		context.draw(draw) { slot in Handle.object(call.textures?[slot], as: Texture.self) }
	}
}

/// The engine's message for an error that crossed this boundary.
private func message(of error: any Error) -> String {
	(error as? RendererError)?.description ?? error.localizedDescription
}
