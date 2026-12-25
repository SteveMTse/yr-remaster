import CYRMetal
import Testing

/// The engine's handles can be NULL while it shuts down, and without a context there is nothing to report to, so every
/// call must do nothing, leave its out-parameters alone and answer nothing.
@Test func everyCallWithoutAContextIsIgnored() {
	yrm_context_destroy(nil)
	yrm_context_set_vsync(nil, true)
	yrm_bind_framebuffer(nil, nil)
	yrm_bind_window(nil)
	yrm_present(nil)
	yrm_clear(nil, true, true)
	yrm_set_depth_test(nil, true)
	yrm_set_blend_mode(nil, Int32(YRM_BLEND_ALPHA))
	yrm_set_scissor(nil, 0, 0, 1, 1)
	yrm_disable_scissor(nil)
	yrm_vertex_buffer_write(nil, nil, 0, nil, 0)
	yrm_vertex_buffer_destroy(nil, nil)
	yrm_index_buffer_destroy(nil, nil)
	yrm_texture_set_filter(nil, nil, Int32(YRM_FILTER_LINEAR))
	yrm_texture_set_data(nil, nil, nil, 0, 0)
	yrm_texture_set_float_data(nil, nil, nil, 0, 0)
	yrm_texture_copy_from_target(nil, nil, 0, 0, 1, 1)
	yrm_texture_destroy(nil, nil)
	yrm_framebuffer_destroy(nil, nil)
	yrm_shader_destroy(nil, nil)
	yrm_draw(nil, nil)

	let indices: [UInt32] = [0, 1, 2]
	#expect(yrm_vertex_buffer_create(nil, Int32(TestShaders.stride), 4) == nil)
	#expect(yrm_index_buffer_create(nil, indices, Int32(indices.count)) == nil)
	#expect(yrm_texture_create(nil) == nil)
	#expect(yrm_framebuffer_create(nil, 4, 4, 0, 0, 0, 1) == nil)
	#expect(yrm_framebuffer_texture(nil, nil) == nil)
	#expect(yrm_shader_uniform_count(nil, nil) == 0)
	#expect(yrm_shader_block_size(nil, nil, Int32(YRM_STAGE_VERTEX)) == 0)
	#expect(yrm_shader_texture_slot(nil, nil, "Image") == -1)
	#expect(yrm_shader_texture_slot_count(nil, nil) == 0)
	#expect(yrm_context_next_message(nil, nil, 0) == 0)

	var text = [CChar](repeating: 0, count: 64)
	let nameLength = yrm_context_device_name(nil, &text, Int32(text.count))
	let stride = Int32(TestShaders.stride)
	let shader = yrm_shader_create(nil, "test", "test_solid", stride, nil, 0, &text, Int32(text.count))
	var bgra = [UInt8](repeating: 0, count: 16)
	let read = yrm_texture_get_data(nil, nil, &bgra, Int32(bgra.count), &text, Int32(text.count))
	#expect(nameLength == 0)
	#expect(shader == nil)
	#expect(!read)
	#expect(text.allSatisfy { $0 == 0 })

	var stats = yrm_stats()
	stats.frames = 7
	yrm_context_stats(nil, &stats, Int32(MemoryLayout<yrm_stats>.size))
	var width: Int32 = 7
	var height: Int32 = 7
	yrm_texture_size(nil, nil, &width, &height)
	var info = yrm_uniform_info()
	info.stage = 7
	let found = yrm_shader_uniform(nil, nil, 0, &info)
	var top: Float = 7
	var left: Float = 7
	var bottom: Float = 7
	var right: Float = 7
	yrm_window_safe_area(nil, &top, &left, &bottom, &right)
	var gesture = yrm_gesture()
	gesture.kind = 7
	let watches = yrm_window_watch_gestures(nil)
	let taken = yrm_window_take_gestures(nil, &gesture, 1)
	#expect(stats.frames == 7)
	#expect(width == 7 && height == 7)
	#expect(!found)
	#expect(info.stage == 7)
	#expect([top, left, bottom, right] == [7, 7, 7, 7])
	#expect(!watches)
	#expect(taken == 0 && gesture.kind == 7)
}
