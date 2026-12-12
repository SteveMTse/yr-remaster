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
using System.IO;

namespace OpenRA.Platforms.Metal
{
	// One engine shader: its own uniform values and textures, drawn with a program it may share with other shaders.
	sealed class MetalShader : IShader
	{
		readonly MetalGraphicsContext context;
		readonly ITexture[] textures;

		public ShaderProgram Program { get; }
		public UniformBlocks Uniforms { get; }
		public IntPtr[] TextureHandles { get; }

		public MetalShader(MetalGraphicsContext context, ShaderProgram program)
		{
			this.context = context;
			Program = program;
			Uniforms = new UniformBlocks(program.Layout);
			textures = new ITexture[program.TextureSlotCount];
			TextureHandles = new IntPtr[program.TextureSlotCount];
		}

		public void SetBool(string name, bool value)
		{
			context.VerifyThreadAffinity();
			Uniforms.SetBool(name, value);
		}

		public void SetVec(string name, float x)
		{
			context.VerifyThreadAffinity();
			Span<float> values = stackalloc float[] { x };
			Uniforms.SetFloats(name, values);
		}

		public void SetVec(string name, float x, float y)
		{
			context.VerifyThreadAffinity();
			Span<float> values = stackalloc float[] { x, y };
			Uniforms.SetFloats(name, values);
		}

		public void SetVec(string name, float x, float y, float z)
		{
			context.VerifyThreadAffinity();
			Span<float> values = stackalloc float[] { x, y, z };
			Uniforms.SetFloats(name, values);
		}

		public void SetVec(string name, float[] vec, int length)
		{
			context.VerifyThreadAffinity();
			if (length < 1 || length > 4)
				throw new InvalidDataException("Invalid vector length");

			Uniforms.SetFloats(name, vec.AsSpan(0, length));
		}

		public void SetTexture(string param, ITexture texture)
		{
			context.VerifyThreadAffinity();
			if (texture == null)
				return;

			// OpenGL's shader also ignores a null texture and a name that isn't one of its samplers.
			var slot = Program.TextureSlot(param);
			if (slot >= 0)
				textures[slot] = texture;
		}

		public void SetMatrix(string param, float[] mtx)
		{
			context.VerifyThreadAffinity();
			if (mtx.Length != 16)
				throw new InvalidDataException("Invalid 4x4 matrix");

			Uniforms.SetFloats(param, mtx);
		}

		public void PrepareRender()
		{
			// Textures and uniforms travel with each draw, so nothing is bound ahead of it.
			context.VerifyThreadAffinity();
		}

		public void Bind()
		{
			context.VerifyThreadAffinity();
			context.BindShader(this);
		}

		public void PrepareTextures()
		{
			for (var i = 0; i < textures.Length; i++)
			{
				if (textures[i] is MetalTexture texture && !texture.IsDisposed)
				{
					TextureHandles[i] = texture.Handle;
				}
				else
				{
					// A disposed texture is dropped, as OpenGL's shader evicts one, and its handle must never reach native code.
					textures[i] = null;
					TextureHandles[i] = IntPtr.Zero;
				}
			}
		}
	}
}
