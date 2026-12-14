import Metal

/// What the open render pass has bound, so that a draw sets only what changed: Metal's API
/// validation reports every redundant set, and each one costs encoding time on the CPU. It
/// holds what it bound, so an object freed while the pass is open, and another made at its
/// address, can't pass for it.
struct PassBindings {
	private var pipeline: (any MTLRenderPipelineState)?
	private var depthState: (any MTLDepthStencilState)?
	private var scissor: MTLScissorRect?
	private var vertices: (any MTLBuffer)?
	private var verticesOffset = 0
	private var textures: [(any MTLTexture)?] = []
	private var samplers: [(any MTLSamplerState)?] = []
	/// The pass constants. They are bound to a stage at its first draw that declares them, since
	/// validation also reports a binding that no draw of the pass reads.
	private var clipYSign: Float
	private var vertexHasPass = false
	private var fragmentHasPass = false

	/// Nothing bound yet, in a pass whose clip space has `clipYSign` (common.metal's `YRPass`).
	init(clipYSign: Float) {
		self.clipYSign = clipYSign
	}

	mutating func bind(_ pipeline: any MTLRenderPipelineState, on encoder: any MTLRenderCommandEncoder) {
		if self.pipeline !== pipeline {
			encoder.setRenderPipelineState(pipeline)
			self.pipeline = pipeline
		}
	}

	mutating func bind(_ depthState: any MTLDepthStencilState, on encoder: any MTLRenderCommandEncoder) {
		if self.depthState !== depthState {
			encoder.setDepthStencilState(depthState)
			self.depthState = depthState
		}
	}

	mutating func bind(scissor: MTLScissorRect, on encoder: any MTLRenderCommandEncoder) {
		if let bound = self.scissor, bound.x == scissor.x, bound.y == scissor.y, bound.width == scissor.width,
			bound.height == scissor.height {
			return
		}

		encoder.setScissorRect(scissor)
		self.scissor = scissor
	}

	/// Binds the vertices a draw reads, moving only the offset when the buffer is already bound.
	mutating func bind(vertices buffer: any MTLBuffer, offset: Int, on encoder: any MTLRenderCommandEncoder) {
		if vertices !== buffer {
			encoder.setVertexBuffer(buffer, offset: offset, index: Shader.verticesIndex)
			vertices = buffer
			verticesOffset = offset
		} else if verticesOffset != offset {
			encoder.setVertexBufferOffset(offset, index: Shader.verticesIndex)
			verticesOffset = offset
		}
	}

	mutating func bind(_ texture: any MTLTexture, fragmentSlot slot: Int, on encoder: any MTLRenderCommandEncoder) {
		if textures.count <= slot {
			textures.append(contentsOf: repeatElement(nil, count: slot + 1 - textures.count))
		}

		if textures[slot] !== texture {
			encoder.setFragmentTexture(texture, index: slot)
			textures[slot] = texture
		}
	}

	mutating func bind(_ sampler: any MTLSamplerState, fragmentSlot slot: Int, on encoder: any MTLRenderCommandEncoder) {
		if samplers.count <= slot {
			samplers.append(contentsOf: repeatElement(nil, count: slot + 1 - samplers.count))
		}

		if samplers[slot] !== sampler {
			encoder.setFragmentSamplerState(sampler, index: slot)
			samplers[slot] = sampler
		}
	}

	/// Binds the pass constants to the stages of the next draw that read them.
	mutating func bindPass(vertex: Bool, fragment: Bool, on encoder: any MTLRenderCommandEncoder) {
		if vertex, !vertexHasPass {
			encoder.setVertexBytes(&clipYSign, length: MemoryLayout<Float>.size, index: Shader.passIndex)
			vertexHasPass = true
		}

		if fragment, !fragmentHasPass {
			encoder.setFragmentBytes(&clipYSign, length: MemoryLayout<Float>.size, index: Shader.passIndex)
			fragmentHasPass = true
		}
	}
}
