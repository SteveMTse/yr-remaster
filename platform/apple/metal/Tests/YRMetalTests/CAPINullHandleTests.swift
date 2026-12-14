import CYRMetal
import Testing

/// One C API function called with a NULL handle, named as its report names it.
struct NullHandleCall: Sendable, CustomTestStringConvertible {
	let name: String
	let call: @Sendable (OpaquePointer) -> Void

	var testDescription: String { name }

	static let all: [NullHandleCall] = [
		NullHandleCall(name: "yrm_bind_framebuffer") { yrm_bind_framebuffer($0, nil) },
		NullHandleCall(name: "yrm_vertex_buffer_write") { yrm_vertex_buffer_write($0, nil, 0, nil, 0) },
		NullHandleCall(name: "yrm_vertex_buffer_destroy") { yrm_vertex_buffer_destroy($0, nil) },
		NullHandleCall(name: "yrm_index_buffer_destroy") { yrm_index_buffer_destroy($0, nil) },
		NullHandleCall(name: "yrm_texture_set_filter") { yrm_texture_set_filter($0, nil, 0) },
		NullHandleCall(name: "yrm_texture_set_data") { yrm_texture_set_data($0, nil, nil, 0, 0) },
		NullHandleCall(name: "yrm_texture_set_float_data") { yrm_texture_set_float_data($0, nil, nil, 0, 0) },
		NullHandleCall(name: "yrm_texture_copy_from_target") { yrm_texture_copy_from_target($0, nil, 0, 0, 0, 0) },
		NullHandleCall(name: "yrm_texture_get_data") { _ = yrm_texture_get_data($0, nil, nil, 0, nil, 0) },
		NullHandleCall(name: "yrm_texture_size") { yrm_texture_size($0, nil, nil, nil) },
		NullHandleCall(name: "yrm_texture_destroy") { yrm_texture_destroy($0, nil) },
		NullHandleCall(name: "yrm_framebuffer_texture") { _ = yrm_framebuffer_texture($0, nil) },
		NullHandleCall(name: "yrm_framebuffer_destroy") { yrm_framebuffer_destroy($0, nil) },
		NullHandleCall(name: "yrm_shader_uniform_count") { _ = yrm_shader_uniform_count($0, nil) },
		NullHandleCall(name: "yrm_shader_uniform") { _ = yrm_shader_uniform($0, nil, 0, nil) },
		NullHandleCall(name: "yrm_shader_block_size") { _ = yrm_shader_block_size($0, nil, 0) },
		NullHandleCall(name: "yrm_shader_texture_slot") { _ = yrm_shader_texture_slot($0, nil, "Texture0") },
		NullHandleCall(name: "yrm_shader_texture_slot_count") { _ = yrm_shader_texture_slot_count($0, nil) },
		NullHandleCall(name: "yrm_shader_destroy") { yrm_shader_destroy($0, nil) },
		NullHandleCall(name: "yrm_draw") { context in
			var call = yrm_draw_call()
			yrm_draw(context, &call)
		},
	]
}

/// A NULL handle the engine passed by mistake must neither crash the game nor go unnoticed, and the report has to
/// name the function so the mistake can be found.
@Test(arguments: NullHandleCall.all)
func aNullHandleIsSkippedAndReportedByName(_ entry: NullHandleCall) throws {
	try withContext { context in
		entry.call(context)
		#expect(nextMessage(context) == "\(entry.name) got a NULL handle; the call was skipped")
	}
}
