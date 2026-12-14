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
using System.Collections.Generic;
using System.Runtime.InteropServices;

namespace OpenRA.Platforms.Metal
{
	// The native program behind every MetalShader built from the same bindings: libyrmetal compiles and links both stages once,
	// so reflection is read out of it here instead of per shader.
	sealed class ShaderProgram
	{
		readonly MetalGraphicsContext context;

		// A name crosses into native code once; -1 (no such texture) is cached like any other answer.
		readonly Dictionary<string, int> textureSlots = new();

		public IntPtr Handle { get; }
		public UniformLayout Layout { get; }
		public int TextureSlotCount { get; }

		public ShaderProgram(MetalGraphicsContext context, IShaderBindings bindings)
		{
			this.context = context;

			var attributes = new NativeMethods.VertexAttribute[bindings.Attributes.Length];
			for (var i = 0; i < attributes.Length; i++)
			{
				var attribute = bindings.Attributes[i];
				attributes[i] = new NativeMethods.VertexAttribute
				{
					Name = Marshal.StringToCoTaskMemUTF8(attribute.Name),
					Type = (int)attribute.Type, // ShaderVertexAttributeType's values are yrmetal.h's YRM_ATTRIBUTE_*
					Components = attribute.Components,
					Offset = attribute.Offset
				};
			}

			var error = new byte[1024];
			try
			{
				Handle = NativeMethods.ShaderCreate(context.Handle, bindings.VertexShaderName, bindings.FragmentShaderName,
					bindings.Stride, attributes, attributes.Length, error, error.Length);

				// OpenGL throws InvalidProgramException for a link error.
				if (Handle == IntPtr.Zero)
					throw new InvalidProgramException(
						$"Metal shader '{bindings.VertexShaderName}' and '{bindings.FragmentShaderName}': {NativeMethods.Text(error)}");
			}
			finally
			{
				foreach (var attribute in attributes)
					Marshal.FreeCoTaskMem(attribute.Name);
			}

			try
			{
				TextureSlotCount = NativeMethods.ShaderTextureSlotCount(context.Handle, Handle);

				var vertexSize = NativeMethods.ShaderBlockSize(context.Handle, Handle, (int)NativeMethods.ShaderStage.Vertex);
				var fragmentSize = NativeMethods.ShaderBlockSize(context.Handle, Handle, (int)NativeMethods.ShaderStage.Fragment);

				var uniforms = new List<ReflectedUniform>();
				var count = NativeMethods.ShaderUniformCount(context.Handle, Handle);
				for (var i = 0; i < count; i++)
				{
					if (!NativeMethods.ShaderUniform(context.Handle, Handle, i, out var info))
						throw new InvalidProgramException($"Metal shader '{bindings.VertexShaderName}' and " +
							$"'{bindings.FragmentShaderName}': uniform {i} could not be read.");

					string name;
					unsafe
					{
						name = Marshal.PtrToStringUTF8((IntPtr)info.Name);
					}

					uniforms.Add(new ReflectedUniform(name, (NativeMethods.ShaderStage)info.Stage, (NativeMethods.UniformType)info.Type, info.Offset));
				}

				Layout = new UniformLayout(vertexSize, fragmentSize, uniforms);
			}
			catch
			{
				NativeMethods.ShaderDestroy(context.Handle, Handle);
				throw;
			}
		}

		public int TextureSlot(string name)
		{
			if (textureSlots.TryGetValue(name, out var slot))
				return slot;

			slot = NativeMethods.ShaderTextureSlot(context.Handle, Handle, name);
			textureSlots[name] = slot;
			return slot;
		}
	}
}
