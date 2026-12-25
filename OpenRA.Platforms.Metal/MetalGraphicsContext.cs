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
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics.CodeAnalysis;
using System.Text;
using OpenRA.Primitives;
using OpenRA.Support;
using SDL2;

namespace OpenRA.Platforms.Metal
{
	// The engine's IGraphicsContext on libyrmetal: the native layer is single-threaded and holds no per-shader state,
	// so this owns the context, the bound state each draw reads and one program per set of bindings.
	[SuppressMessage("Usage", "CA2216:Disposable types should declare finalizer",
		Justification = "The context, its Metal layer and its SDL view must be released on the thread that made them, " +
			"which a finalizer never runs on: the renderer disposes the context, and one a crash leaks ends with the process.")]
	sealed class MetalGraphicsContext : IGraphicsContext
	{
		const int TriangleList = 2; // yrmetal.h's YRM_PRIMITIVE_TRIANGLE_LIST

		readonly IPlatformWindow window;
		readonly IntPtr view;
		readonly IntPtr handle;
		readonly int threadId;
		readonly Dictionary<string, ShaderProgram> programs = new();
		readonly ConcurrentQueue<Action> releases = new();
		readonly byte[] messageBuffer = new byte[1024];
		readonly PerfItem gpuTime;
		readonly PerfItem drawableWait;
		readonly PerfItem gpuWait;

		IntPtr boundVertices;
		IntPtr boundIndices;
		MetalShader boundShader;

		// Dispose destroys the native context, so a call through its handle from then on would reach freed memory.
		public IntPtr Handle => IsDisposed ? throw new ObjectDisposedException(nameof(MetalGraphicsContext)) : handle;
		public bool IsDisposed { get; private set; }
		public string GLVersion { get; }

		public MetalGraphicsContext(IPlatformWindow window, IntPtr view, string shaderDirectory)
		{
			this.window = window;
			this.view = view;
			threadId = Environment.CurrentManagedThreadId;

			var error = new byte[1024];
			handle = NativeMethods.ContextCreate(view, shaderDirectory, error, error.Length);
			if (handle == IntPtr.Zero)
				throw new InvalidOperationException($"Metal could not start: {NativeMethods.Text(error)}");

			// From here on the context owns the view: Dispose destroys it.
			var name = new byte[256];
			NativeMethods.ContextDeviceName(Handle, name, name.Length);
			GLVersion = $"Metal ({NativeMethods.Text(name)})";

			// Ticked once a frame, as the engine's own render items are, so that the perf graph and the benchmark
			// files hold the GPU's frame time next to the CPU's, along with the two waits inside a flip: one for a
			// drawable from the window's layer, one for an older command buffer.
			gpuTime = PerfHistory.Items["render_gpu"];
			gpuTime.HasNormalTick = false;
			drawableWait = PerfHistory.Items["flip_drawable"];
			drawableWait.HasNormalTick = false;
			gpuWait = PerfHistory.Items["flip_gpu"];
			gpuWait.HasNormalTick = false;
		}

		public void VerifyThreadAffinity()
		{
			if (Environment.CurrentManagedThreadId != threadId)
				throw new InvalidOperationException(
					"Cross-thread operation not valid: Metal must be called from the thread that created the graphics context.");
		}

		// What finalizers have left for the next frame to destroy; the tests read it.
		internal int QueuedReleases => releases.Count;

		public void Release(Action destroy)
		{
			if (IsDisposed)
				return;

			// OpenGL's threaded context takes a Dispose from any thread while the native layer is single-threaded,
			// so a foreign one waits for the next Present.
			if (Environment.CurrentManagedThreadId == threadId)
				destroy();
			else
				releases.Enqueue(destroy);
		}

		public InvalidOperationException Failure(string what)
		{
			var last = LogMessages();
			return new InvalidOperationException(last == null ? what : $"{what}: {last}");
		}

		// What the next draw reads. Only the wrappers call these: from a Bind, which has checked the thread, or from a
		// release, which runs on it.
		public void BindVertices(IntPtr buffer) => boundVertices = buffer;
		public void BindIndices(IntPtr buffer) => boundIndices = buffer;
		public void BindShader(MetalShader shader) => boundShader = shader;

		public void ForgetVertices(IntPtr buffer)
		{
			if (boundVertices == buffer)
				boundVertices = IntPtr.Zero;
		}

		public void ForgetIndices(IntPtr buffer)
		{
			if (boundIndices == buffer)
				boundIndices = IntPtr.Zero;
		}

		public IVertexBuffer<T> CreateVertexBuffer<T>(int size) where T : struct
		{
			VerifyThreadAffinity();
			return new MetalVertexBuffer<T>(this, size);
		}

		public T[] CreateVertices<T>(int size) where T : struct
		{
			VerifyThreadAffinity();

			// No staging array: the native layer reads the engine's own vertices.
			return new T[size];
		}

		public IIndexBuffer CreateIndexBuffer(uint[] indices)
		{
			VerifyThreadAffinity();
			return new MetalIndexBuffer(this, indices);
		}

		public ITexture CreateTexture()
		{
			VerifyThreadAffinity();
			return new MetalTexture(this);
		}

		public IFrameBuffer CreateFrameBuffer(Size s)
		{
			VerifyThreadAffinity();
			return new MetalFrameBuffer(this, s, Color.FromArgb(0));
		}

		public IFrameBuffer CreateFrameBuffer(Size s, Color clearColor)
		{
			VerifyThreadAffinity();
			return new MetalFrameBuffer(this, s, clearColor);
		}

		public IShader CreateShader(IShaderBindings bindings)
		{
			VerifyThreadAffinity();
			return new MetalShader(this, Program(bindings));
		}

		public void EnableScissor(int x, int y, int width, int height)
		{
			VerifyThreadAffinity();
			var scissor = SurfaceScissor(new Rectangle(x, y, width, height),
				window.EffectiveWindowSize, window.SurfaceSize, window.EffectiveWindowScale);

			// The scissor is context-global and clips whatever target is bound, window or framebuffer, as OpenGL's does.
			NativeMethods.SetScissor(Handle, scissor.X, scissor.Y, scissor.Width, scissor.Height);
		}

		// The engine lays its UI out in effective pixels while the drawable is sized in native ones, so a scissor is
		// scaled before it reaches Metal, as the engine's OpenGL context does. Kept pure so tests need no window.
		internal static Rectangle SurfaceScissor(Rectangle scissor, Size windowSize, Size surfaceSize, float scale)
		{
			var width = Math.Max(scissor.Width, 0);
			var height = Math.Max(scissor.Height, 0);
			if (windowSize == surfaceSize)
				return new Rectangle(scissor.X, scissor.Y, width, height);

			return new Rectangle(
				(int)Math.Round(scale * scissor.X),
				(int)Math.Round(scale * scissor.Y),
				(int)Math.Round(scale * width),
				(int)Math.Round(scale * height));
		}

		public void DisableScissor()
		{
			VerifyThreadAffinity();
			NativeMethods.DisableScissor(Handle);
		}

		public void Present()
		{
			VerifyThreadAffinity();

			while (releases.TryDequeue(out var destroy))
				destroy();

			NativeMethods.Present(Handle);

			// The GPU finishes a frame after it is presented, so this is the last frame it has finished.
			var stats = NativeMethods.ContextStats(Handle);
			gpuTime.Val = stats.GpuMilliseconds;
			drawableWait.Val = stats.DrawableWaitMilliseconds;
			gpuWait.Val = stats.GpuWaitMilliseconds;
			gpuTime.Tick();
			drawableWait.Tick();
			gpuWait.Tick();

			LogMessages();
		}

		public void DrawPrimitives(PrimitiveType pt, int firstVertex, int numVertices)
		{
			VerifyThreadAffinity();

			// PrimitiveType's values are yrmetal.h's YRM_PRIMITIVE_*, so the enum casts straight across.
			Draw((int)pt, IntPtr.Zero, firstVertex, numVertices);
		}

		public void DrawElements(int numIndices, int offset)
		{
			VerifyThreadAffinity();

			if (boundIndices == IntPtr.Zero)
				throw new InvalidOperationException("DrawElements needs a bound index buffer.");

			if (offset % sizeof(uint) != 0)
				throw new ArgumentException($"Index offset {offset} is not a multiple of {sizeof(uint)} bytes.", nameof(offset));

			// The engine passes the offset in bytes; yrmetal.h wants an index.
			Draw(TriangleList, boundIndices, offset / sizeof(uint), numIndices);
		}

		public void Clear()
		{
			VerifyThreadAffinity();

			// OpenGL cleared the colour buffer to opaque black along with depth.
			NativeMethods.Clear(Handle, true, true);
		}

		public void EnableDepthBuffer()
		{
			VerifyThreadAffinity();

			// As in OpenGL: depth is cleared before the test that reads it is enabled.
			NativeMethods.Clear(Handle, false, true);
			NativeMethods.SetDepthTest(Handle, true);
		}

		public void DisableDepthBuffer()
		{
			VerifyThreadAffinity();
			NativeMethods.SetDepthTest(Handle, false);
		}

		public void ClearDepthBuffer()
		{
			VerifyThreadAffinity();
			NativeMethods.Clear(Handle, false, true);
		}

		public void SetBlendMode(BlendMode mode)
		{
			VerifyThreadAffinity();

			// BlendMode's values are yrmetal.h's YRM_BLEND_*.
			NativeMethods.SetBlendMode(Handle, (int)mode);
		}

		public void SetVSyncEnabled(bool enabled)
		{
			VerifyThreadAffinity();
			NativeMethods.ContextSetVSync(Handle, enabled);
		}

		/// <summary>UIKit's safe area of the game's view, in points; none on the Mac (D-285).</summary>
		public SafeAreaInsets SafeArea()
		{
			VerifyThreadAffinity();
			NativeMethods.WindowSafeArea(Handle, out var top, out var left, out var bottom, out var right);
			return new SafeAreaInsets(top, left, bottom, right);
		}

		/// <summary>
		/// Starts taking a trackpad's scrolls and pinches in the game's window before SDL sees them, which only a Mac's
		/// window has (D-266), and returns whether it takes them.
		/// </summary>
		public bool WatchGestures()
		{
			VerifyThreadAffinity();
			return NativeMethods.WindowWatchGestures(Handle);
		}

		/// <summary>Copies the oldest gestures that wait into <paramref name="gestures"/> and returns how many it copied.</summary>
		public int TakeGestures(NativeMethods.Gesture[] gestures)
		{
			VerifyThreadAffinity();
			return NativeMethods.WindowTakeGestures(Handle, gestures, gestures.Length);
		}

		public void Dispose()
		{
			VerifyThreadAffinity();
			if (IsDisposed)
				return;

			while (releases.TryDequeue(out var destroy))
				destroy();

			foreach (var program in programs.Values)
				NativeMethods.ShaderDestroy(Handle, program.Handle);

			// Tells a game whose window was never seen, behind a locked screen or on a sleeping display, from one that
			// drew to the screen: a run that measures or validates the window's pass needs the latter.
			var stats = NativeMethods.ContextStats(Handle);
			Log.Write("graphics", $"Metal: {stats.ShownFrames} of {stats.Frames} frames were shown in the window");
			Log.Write("graphics", $"Metal: at most {stats.PeakAllocatedBytes >> 20} MiB were allocated at the end of a frame");

			NativeMethods.ContextDestroy(Handle);

			// A context without a window has no view to destroy.
			if (view != IntPtr.Zero)
				SDL.SDL_Metal_DestroyView(view);

			// Handles the engine still holds are then never destroyed: each wrapper's Dispose goes through Release,
			// which does nothing once the context is gone.
			IsDisposed = true;
		}

		ShaderProgram Program(IShaderBindings bindings)
		{
			var key = new StringBuilder();
			key.Append(bindings.VertexShaderName).Append('|').Append(bindings.FragmentShaderName).Append('|').Append(bindings.Stride);
			foreach (var attribute in bindings.Attributes)
				key.Append(',').Append(attribute.Name).Append('|').Append((int)attribute.Type).Append('|')
					.Append(attribute.Components).Append('|').Append(attribute.Offset);

			var name = key.ToString();
			if (!programs.TryGetValue(name, out var program))
			{
				// World traits build their shaders again at every map load and the program holds no per-shader state,
				// so sharing it stops that growth (uniforms and textures travel with each draw).
				program = new ShaderProgram(this, bindings);
				programs[name] = program;
			}

			return program;
		}

		string LogMessages()
		{
			string last = null;
			while (true)
			{
				var length = NativeMethods.ContextNextMessage(Handle, messageBuffer, messageBuffer.Length);
				if (length == 0)
					break;

				last = NativeMethods.Text(messageBuffer);
				Log.Write("graphics", $"Metal: {last}");
			}

			return last;
		}

		unsafe void Draw(int primitive, IntPtr indices, int first, int count)
		{
			if (boundShader == null)
				throw new InvalidOperationException("Draw call without a bound shader.");

			if (boundVertices == IntPtr.Zero)
				throw new InvalidOperationException("Draw call without a bound vertex buffer.");

			boundShader.PrepareTextures();

			var uniforms = boundShader.Uniforms;
			fixed (byte* vertexUniforms = uniforms.Vertex, fragmentUniforms = uniforms.Fragment)
			{
				// A pinned empty array is a null pointer, which the C API accepts with a size of 0.
				fixed (IntPtr* textures = boundShader.TextureHandles)
				{
					var call = new NativeMethods.DrawCall
					{
						Shader = boundShader.Program.Handle,
						Vertices = boundVertices,
						Indices = indices,
						Primitive = primitive,
						First = first,
						Count = count,
						VertexUniforms = (IntPtr)vertexUniforms,
						VertexUniformsSize = uniforms.Vertex.Length,
						FragmentUniforms = (IntPtr)fragmentUniforms,
						FragmentUniformsSize = uniforms.Fragment.Length,
						Textures = (IntPtr)textures,
						TextureCount = boundShader.TextureHandles.Length
					};

					// The native layer checks the call against the shader and reports a mismatch, which Present logs.
					NativeMethods.Draw(Handle, in call);
				}
			}
		}
	}
}
