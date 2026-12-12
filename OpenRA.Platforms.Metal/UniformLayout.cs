#region Copyright & License Information
/*
 * Copyright (c) The OpenRA Developers and Contributors
 * This file is part of OpenRA, which is free software. It is made
 * available to you under the terms of the GNU General Public License
 * as published by the Free Software Foundation, either version 3 of the
 * License, or (at your option) any later version. For more information, see COPYING.
 */
#endregion

using System.Collections.Generic;
using System.IO;

namespace OpenRA.Platforms.Metal
{
	// One uniform as Metal's reflection placed it in a stage's block.
	readonly struct ReflectedUniform
	{
		public readonly string Name;
		public readonly NativeMethods.ShaderStage Stage;
		public readonly NativeMethods.UniformType Type;
		public readonly int Offset;

		public ReflectedUniform(string name, NativeMethods.ShaderStage stage, NativeMethods.UniformType type, int offset)
		{
			Name = name;
			Stage = stage;
			Type = type;
			Offset = offset;
		}
	}

	// Where one uniform's value goes in each stage's block; -1 where the stage lacks it.
	readonly struct UniformSlot
	{
		public readonly NativeMethods.UniformType Type;
		public readonly int VertexOffset;
		public readonly int FragmentOffset;

		public UniformSlot(NativeMethods.UniformType type, int vertexOffset, int fragmentOffset)
		{
			Type = type;
			VertexOffset = vertexOffset;
			FragmentOffset = fragmentOffset;
		}
	}

	// A program's uniforms by name, checked once so that setting one can never write outside its block.
	sealed class UniformLayout
	{
		readonly Dictionary<string, UniformSlot> slots = new();

		public int VertexBlockSize { get; }
		public int FragmentBlockSize { get; }

		public UniformLayout(int vertexBlockSize, int fragmentBlockSize, IReadOnlyList<ReflectedUniform> uniforms)
		{
			if (vertexBlockSize < 0 || fragmentBlockSize < 0)
				throw new InvalidDataException($"Negative uniform block size: vertex {vertexBlockSize}, fragment {fragmentBlockSize}.");

			VertexBlockSize = vertexBlockSize;
			FragmentBlockSize = fragmentBlockSize;

			foreach (var uniform in uniforms)
			{
				var blockSize = uniform.Stage switch
				{
					NativeMethods.ShaderStage.Vertex => VertexBlockSize,
					NativeMethods.ShaderStage.Fragment => FragmentBlockSize,
					_ => throw new InvalidDataException($"Uniform '{uniform.Name}' has an unknown stage {(int)uniform.Stage}.")
				};

				var size = Size(uniform.Type);

				if (uniform.Offset < 0 || uniform.Offset + size > blockSize)
					throw new InvalidDataException(
						$"Uniform '{uniform.Name}' ({uniform.Type} at {uniform.Offset}) does not fit the {uniform.Stage} block of {blockSize} bytes.");

				var vertexOffset = uniform.Stage == NativeMethods.ShaderStage.Vertex ? uniform.Offset : -1;
				var fragmentOffset = uniform.Stage == NativeMethods.ShaderStage.Fragment ? uniform.Offset : -1;

				if (slots.TryGetValue(uniform.Name, out var other))
				{
					var offsetInThisStage = uniform.Stage == NativeMethods.ShaderStage.Vertex ? other.VertexOffset : other.FragmentOffset;
					if (offsetInThisStage != -1)
						throw new InvalidDataException($"Uniform '{uniform.Name}' appears twice in the {uniform.Stage} block.");

					if (other.Type != uniform.Type)
						throw new InvalidDataException($"Uniform '{uniform.Name}' is {other.Type} in one stage and {uniform.Type} in the other.");

					if (uniform.Stage == NativeMethods.ShaderStage.Vertex)
						fragmentOffset = other.FragmentOffset;
					else
						vertexOffset = other.VertexOffset;
				}

				slots[uniform.Name] = new UniformSlot(uniform.Type, vertexOffset, fragmentOffset);
			}
		}

		public bool TryGetSlot(string name, out UniformSlot slot) => slots.TryGetValue(name, out slot);

		public static int Size(NativeMethods.UniformType type) => type switch
		{
			NativeMethods.UniformType.Bool => 1,
			NativeMethods.UniformType.Float => 4,
			NativeMethods.UniformType.Float2 => 8,
			NativeMethods.UniformType.Float3 => 12,
			NativeMethods.UniformType.Float4 => 16,
			NativeMethods.UniformType.Float4x4 => 64,
			_ => throw new InvalidDataException($"Unknown uniform type {(int)type}.")
		};
	}
}
