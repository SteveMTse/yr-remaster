#region Copyright & License Information
/*
 * Copyright (c) The OpenRA Developers and Contributors
 * This file is part of OpenRA, which is free software. It is made
 * available to you under the terms of the GNU General Public License
 * as published by the Free Software Foundation, either version 3 of the
 * License, or (at your option) any later version. For more information, see COPYING.
 */
#endregion

using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;

namespace OpenRA.Platforms.Metal
{
	// One shader's uniform values, kept in the byte blocks that each draw passes to Metal.
	sealed class UniformBlocks
	{
		readonly UniformLayout layout;

		public byte[] Vertex { get; }
		public byte[] Fragment { get; }

		public UniformBlocks(UniformLayout layout)
		{
			this.layout = layout;
			Vertex = new byte[layout.VertexBlockSize];
			Fragment = new byte[layout.FragmentBlockSize];
		}

		public void SetBool(string name, bool value)
		{
			var slot = Slot(name, NativeMethods.UniformType.Bool);
			var data = value ? (byte)1 : (byte)0;

			if (slot.VertexOffset != -1)
				Vertex[slot.VertexOffset] = data;

			if (slot.FragmentOffset != -1)
				Fragment[slot.FragmentOffset] = data;
		}

		public void SetFloats(string name, ReadOnlySpan<float> values)
		{
			var type = values.Length switch
			{
				1 => NativeMethods.UniformType.Float,
				2 => NativeMethods.UniformType.Float2,
				3 => NativeMethods.UniformType.Float3,
				4 => NativeMethods.UniformType.Float4,
				16 => NativeMethods.UniformType.Float4x4,
				_ => throw new ArgumentException($"No uniform type holds {values.Length} floats.", nameof(values))
			};

			var slot = Slot(name, type);
			var bytes = MemoryMarshal.AsBytes(values);

			if (slot.VertexOffset != -1)
				bytes.CopyTo(Vertex.AsSpan(slot.VertexOffset));

			if (slot.FragmentOffset != -1)
				bytes.CopyTo(Fragment.AsSpan(slot.FragmentOffset));
		}

		UniformSlot Slot(string name, NativeMethods.UniformType type)
		{
			if (!layout.TryGetSlot(name, out var slot))
				throw new KeyNotFoundException($"The shader has no uniform '{name}'.");

			if (slot.Type != type)
				throw new InvalidOperationException($"Uniform '{name}' is {slot.Type}, not {type}.");

			return slot;
		}
	}
}
