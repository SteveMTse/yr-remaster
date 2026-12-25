#region Copyright & License Information
/*
 * Copyright (c) The OpenRA Developers and Contributors
 * This file is part of OpenRA, which is free software. It is made
 * available to you under the terms of the GNU General Public License
 * as published by the Free Software Foundation, either version 3 of
 * the License, or (at your option) any later version. For more
 * information, see COPYING.
 */
#endregion

using System;
using System.Runtime.InteropServices;
using System.Text;

namespace OpenRA.Platforms.Metal
{
	// The C API of libyrmetal; platform/apple/metal/Sources/CYRMetal/include/yrmetal.h documents each function.
	static class NativeMethods
	{
		const string Library = "yrmetal";

		[StructLayout(LayoutKind.Sequential)]
		public struct VertexAttribute
		{
			public IntPtr Name;
			public int Type;
			public int Components;
			public int Offset;
		}

		[StructLayout(LayoutKind.Sequential)]
		public unsafe struct UniformInfo
		{
			public fixed byte Name[64];
			public int Stage;
			public int Type;
			public int Offset;
		}

		[StructLayout(LayoutKind.Sequential)]
		public struct DrawCall
		{
			public IntPtr Shader;
			public IntPtr Vertices;
			public IntPtr Indices;
			public int Primitive;
			public int First;
			public int Count;
			public IntPtr VertexUniforms;
			public int VertexUniformsSize;
			public IntPtr FragmentUniforms;
			public int FragmentUniformsSize;
			public IntPtr Textures;
			public int TextureCount;
		}

		[StructLayout(LayoutKind.Sequential)]
		public struct Stats
		{
			public ulong Frames;
			public ulong ShownFrames;
			public ulong Draws;
			public ulong RenderPasses;
			public ulong Splits;
			public ulong Folds;
			public ulong UploadBytes;
			public ulong RingBytes;
			public double GpuMilliseconds;
			public double DrawableWaitMilliseconds;
			public double GpuWaitMilliseconds;
			public ulong PeakAllocatedBytes;
		}

		/// <summary>A trackpad's gesture as AppKit gives it: yrm_gesture.</summary>
		[StructLayout(LayoutKind.Sequential)]
		public struct Gesture
		{
			public int Kind;
			public int Phase;
			public int MomentumPhase;
			public float DeltaX;
			public float DeltaY;
			public float Magnification;
		}

		/// <summary>The kinds of a trackpad's gestures: YRM_GESTURE_*.</summary>
		public enum GestureKind
		{
			Scroll = 0,
			Magnify = 1
		}

		public enum UniformType
		{
			Bool = 1,
			Float = 2,
			Float2 = 3,
			Float3 = 4,
			Float4 = 5,
			Float4x4 = 6
		}

		public enum ShaderStage
		{
			Vertex = 0,
			Fragment = 1
		}

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_context_create")]
		public static extern IntPtr ContextCreate(IntPtr view, [MarshalAs(UnmanagedType.LPUTF8Str)] string shaderDirectory,
			[Out] byte[] error, int errorCapacity);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_context_destroy")]
		public static extern void ContextDestroy(IntPtr context);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_context_set_vsync")]
		public static extern void ContextSetVSync(IntPtr context, [MarshalAs(UnmanagedType.U1)] bool enabled);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_window_safe_area")]
		public static extern void WindowSafeArea(IntPtr context, out float top, out float left, out float bottom,
			out float right);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_allow_trackpad_glides")]
		public static extern void AllowTrackpadGlides();

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_window_watch_gestures")]
		[return: MarshalAs(UnmanagedType.U1)]
		public static extern bool WindowWatchGestures(IntPtr context);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_window_take_gestures")]
		public static extern int WindowTakeGestures(IntPtr context, [Out] Gesture[] gestures, int capacity);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_context_device_name")]
		public static extern int ContextDeviceName(IntPtr context, [Out] byte[] buffer, int capacity);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_context_stats")]
		static extern void ContextStats(IntPtr context, out Stats stats, int size);

		public static Stats ContextStats(IntPtr context)
		{
			ContextStats(context, out var stats, Marshal.SizeOf<Stats>());
			return stats;
		}

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_context_next_message")]
		public static extern int ContextNextMessage(IntPtr context, [Out] byte[] buffer, int capacity);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_bind_framebuffer")]
		public static extern void BindFramebuffer(IntPtr context, IntPtr framebuffer);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_bind_window")]
		public static extern void BindWindow(IntPtr context);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_present")]
		public static extern void Present(IntPtr context);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_clear")]
		public static extern void Clear(IntPtr context, [MarshalAs(UnmanagedType.U1)] bool color, [MarshalAs(UnmanagedType.U1)] bool depth);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_set_depth_test")]
		public static extern void SetDepthTest(IntPtr context, [MarshalAs(UnmanagedType.U1)] bool enabled);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_set_blend_mode")]
		public static extern void SetBlendMode(IntPtr context, int mode);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_set_scissor")]
		public static extern void SetScissor(IntPtr context, int x, int y, int width, int height);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_disable_scissor")]
		public static extern void DisableScissor(IntPtr context);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_vertex_buffer_create")]
		public static extern IntPtr VertexBufferCreate(IntPtr context, int vertexSize, int vertexCount);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_vertex_buffer_write")]
		public static extern void VertexBufferWrite(IntPtr context, IntPtr buffer, int firstVertex, IntPtr data, int vertexCount);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_vertex_buffer_destroy")]
		public static extern void VertexBufferDestroy(IntPtr context, IntPtr buffer);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_index_buffer_create")]
		public static extern IntPtr IndexBufferCreate(IntPtr context, uint[] indices, int count);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_index_buffer_destroy")]
		public static extern void IndexBufferDestroy(IntPtr context, IntPtr buffer);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_texture_create")]
		public static extern IntPtr TextureCreate(IntPtr context);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_texture_set_filter")]
		public static extern void TextureSetFilter(IntPtr context, IntPtr texture, int filter);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_texture_set_data")]
		public static extern void TextureSetData(IntPtr context, IntPtr texture, byte[] bgra, int width, int height);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_texture_set_float_data")]
		public static extern void TextureSetFloatData(IntPtr context, IntPtr texture, float[] rgba, int width, int height);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_texture_copy_from_target")]
		public static extern void TextureCopyFromTarget(IntPtr context, IntPtr texture, int x, int y, int width, int height);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_texture_get_data")]
		[return: MarshalAs(UnmanagedType.U1)]
		public static extern bool TextureGetData(IntPtr context, IntPtr texture, [Out] byte[] bgra, int capacity, [Out] byte[] error, int errorCapacity);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_texture_size")]
		public static extern void TextureSize(IntPtr context, IntPtr texture, out int width, out int height);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_texture_destroy")]
		public static extern void TextureDestroy(IntPtr context, IntPtr texture);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_framebuffer_create")]
		public static extern IntPtr FramebufferCreate(IntPtr context, int width, int height, float red, float green, float blue, float alpha);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_framebuffer_texture")]
		public static extern IntPtr FramebufferTexture(IntPtr context, IntPtr framebuffer);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_framebuffer_destroy")]
		public static extern void FramebufferDestroy(IntPtr context, IntPtr framebuffer);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_shader_create")]
		public static extern IntPtr ShaderCreate(IntPtr context,
			[MarshalAs(UnmanagedType.LPUTF8Str)] string vertexName, [MarshalAs(UnmanagedType.LPUTF8Str)] string fragmentName,
			int stride, VertexAttribute[] attributes, int attributeCount, [Out] byte[] error, int errorCapacity);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_shader_uniform_count")]
		public static extern int ShaderUniformCount(IntPtr context, IntPtr shader);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_shader_uniform")]
		[return: MarshalAs(UnmanagedType.U1)]
		public static extern bool ShaderUniform(IntPtr context, IntPtr shader, int index, out UniformInfo info);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_shader_block_size")]
		public static extern int ShaderBlockSize(IntPtr context, IntPtr shader, int stage);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_shader_texture_slot")]
		public static extern int ShaderTextureSlot(IntPtr context, IntPtr shader, [MarshalAs(UnmanagedType.LPUTF8Str)] string name);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_shader_texture_slot_count")]
		public static extern int ShaderTextureSlotCount(IntPtr context, IntPtr shader);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_shader_destroy")]
		public static extern void ShaderDestroy(IntPtr context, IntPtr shader);

		[DllImport(Library, CallingConvention = CallingConvention.Cdecl, EntryPoint = "yrm_draw")]
		public static extern void Draw(IntPtr context, in DrawCall call);

		public static string Text(byte[] buffer)
		{
			var end = Array.IndexOf(buffer, (byte)0);
			return Encoding.UTF8.GetString(buffer, 0, end < 0 ? buffer.Length : end);
		}
	}
}
