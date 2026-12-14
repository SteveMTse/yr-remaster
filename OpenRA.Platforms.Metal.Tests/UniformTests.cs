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
using System.IO;
using System.Runtime.InteropServices;
using NUnit.Framework;

namespace OpenRA.Platforms.Metal.Tests
{
	// Guards the reflected uniform layout and the CPU-side block buffers that feed Metal's setVertexBytes/setFragmentBytes.
	[TestFixture]
	public class UniformTests
	{
		static UniformLayout Layout(int vertexBlockSize, int fragmentBlockSize, params ReflectedUniform[] uniforms) =>
			new(vertexBlockSize, fragmentBlockSize, uniforms);

		static ReflectedUniform Uniform(string name, NativeMethods.ShaderStage stage, NativeMethods.UniformType type, int offset) =>
			new(name, stage, type, offset);

		static byte[] Bytes(params float[] values) => MemoryMarshal.AsBytes(values.AsSpan()).ToArray();

		[TestCase((int)NativeMethods.UniformType.Bool, 1)]
		[TestCase((int)NativeMethods.UniformType.Float, 4)]
		[TestCase((int)NativeMethods.UniformType.Float2, 8)]
		[TestCase((int)NativeMethods.UniformType.Float3, 12)]
		[TestCase((int)NativeMethods.UniformType.Float4, 16)]
		[TestCase((int)NativeMethods.UniformType.Float4x4, 64)]
		public void SizeMatchesTheMetalEncodingOfEachUniformType(int type, int expected) =>
			Assert.That(UniformLayout.Size((NativeMethods.UniformType)type), Is.EqualTo(expected));

		[Test]
		public void SizeThrowsForAnUnknownUniformType() =>
			Assert.Throws<InvalidDataException>(() => UniformLayout.Size((NativeMethods.UniformType)99));

		[Test]
		public void TheLayoutKeepsBothBlockSizes()
		{
			var layout = Layout(128, 256);

			Assert.That(layout.VertexBlockSize, Is.EqualTo(128));
			Assert.That(layout.FragmentBlockSize, Is.EqualTo(256));
		}

		[Test]
		public void ANegativeVertexBlockSizeIsRejected() =>
			Assert.Throws<InvalidDataException>(() => Layout(-4, 64));

		[Test]
		public void ANegativeFragmentBlockSizeIsRejected() =>
			Assert.Throws<InvalidDataException>(() => Layout(64, -4));

		[Test]
		public void AShaderStageThatIsNeitherVertexNorFragmentIsRejected()
		{
			// Vertex is 0 and Fragment is 1, so 2 belongs to neither stage.
			var uniform = Uniform("u", (NativeMethods.ShaderStage)2, NativeMethods.UniformType.Float, 0);

			Assert.Throws<InvalidDataException>(() => Layout(64, 64, uniform));
		}

		[Test]
		public void ANegativeOffsetIsRejected()
		{
			var uniform = Uniform("u", NativeMethods.ShaderStage.Vertex, NativeMethods.UniformType.Float, -4);

			Assert.Throws<InvalidDataException>(() => Layout(64, 64, uniform));
		}

		[Test]
		public void AUniformEndingExactlyAtTheEndOfItsBlockFits()
		{
			var layout = Layout(64, 64,
				Uniform("v", NativeMethods.ShaderStage.Vertex, NativeMethods.UniformType.Float4, 48),
				Uniform("f", NativeMethods.ShaderStage.Fragment, NativeMethods.UniformType.Float3, 52));

			Assert.That(layout.TryGetSlot("v", out var vertexSlot), Is.True);
			Assert.That(vertexSlot.VertexOffset, Is.EqualTo(48));

			Assert.That(layout.TryGetSlot("f", out var fragmentSlot), Is.True);
			Assert.That(fragmentSlot.FragmentOffset, Is.EqualTo(52));
		}

		[Test]
		public void AFloat3NeedsOnlyTwelveBytesOfItsBlock()
		{
			var layout = Layout(12, 0, Uniform("u", NativeMethods.ShaderStage.Vertex, NativeMethods.UniformType.Float3, 0));

			Assert.That(layout.TryGetSlot("u", out var slot), Is.True);
			Assert.That(slot.Type, Is.EqualTo(NativeMethods.UniformType.Float3));
		}

		[Test]
		public void AFloat4EndingOneBytePastTheEndOfItsVertexBlockIsRejected()
		{
			var uniform = Uniform("u", NativeMethods.ShaderStage.Vertex, NativeMethods.UniformType.Float4, 49);

			Assert.Throws<InvalidDataException>(() => Layout(64, 64, uniform));
		}

		[Test]
		public void AFloat3EndingOneBytePastTheEndOfItsFragmentBlockIsRejected()
		{
			var uniform = Uniform("u", NativeMethods.ShaderStage.Fragment, NativeMethods.UniformType.Float3, 53);

			Assert.Throws<InvalidDataException>(() => Layout(64, 64, uniform));
		}

		[Test]
		public void ANameRepeatedInOneStageIsRejected()
		{
			var uniforms = new[]
			{
				Uniform("u", NativeMethods.ShaderStage.Vertex, NativeMethods.UniformType.Float2, 0),
				Uniform("u", NativeMethods.ShaderStage.Vertex, NativeMethods.UniformType.Float2, 8)
			};

			Assert.Throws<InvalidDataException>(() => Layout(64, 64, uniforms));
		}

		[Test]
		public void TheSameNameWithADifferentTypeInTheTwoStagesIsRejected()
		{
			var uniforms = new[]
			{
				Uniform("u", NativeMethods.ShaderStage.Vertex, NativeMethods.UniformType.Float4, 0),
				Uniform("u", NativeMethods.ShaderStage.Fragment, NativeMethods.UniformType.Float2, 0)
			};

			Assert.Throws<InvalidDataException>(() => Layout(64, 64, uniforms));
		}

		[Test]
		public void AVertexOnlyUniformGetsTheVertexOffsetAndMinusOneForFragment()
		{
			var layout = Layout(64, 64, Uniform("u", NativeMethods.ShaderStage.Vertex, NativeMethods.UniformType.Float2, 8));

			Assert.That(layout.TryGetSlot("u", out var slot), Is.True);
			Assert.That(slot.Type, Is.EqualTo(NativeMethods.UniformType.Float2));
			Assert.That(slot.VertexOffset, Is.EqualTo(8));
			Assert.That(slot.FragmentOffset, Is.EqualTo(-1));
		}

		[Test]
		public void AFragmentOnlyUniformGetsTheFragmentOffsetAndMinusOneForVertex()
		{
			var layout = Layout(64, 64, Uniform("u", NativeMethods.ShaderStage.Fragment, NativeMethods.UniformType.Float2, 16));

			Assert.That(layout.TryGetSlot("u", out var slot), Is.True);
			Assert.That(slot.Type, Is.EqualTo(NativeMethods.UniformType.Float2));
			Assert.That(slot.VertexOffset, Is.EqualTo(-1));
			Assert.That(slot.FragmentOffset, Is.EqualTo(16));
		}

		[Test]
		public void ANameInBothStagesGetsBothOffsets()
		{
			var layout = Layout(64, 64,
				Uniform("u", NativeMethods.ShaderStage.Vertex, NativeMethods.UniformType.Float2, 8),
				Uniform("u", NativeMethods.ShaderStage.Fragment, NativeMethods.UniformType.Float2, 16));

			Assert.That(layout.TryGetSlot("u", out var slot), Is.True);
			Assert.That(slot.Type, Is.EqualTo(NativeMethods.UniformType.Float2));
			Assert.That(slot.VertexOffset, Is.EqualTo(8));
			Assert.That(slot.FragmentOffset, Is.EqualTo(16));
		}

		[Test]
		public void ANameInBothStagesGetsBothOffsetsWhicheverStageComesFirst()
		{
			var layout = Layout(64, 64,
				Uniform("u", NativeMethods.ShaderStage.Fragment, NativeMethods.UniformType.Float2, 16),
				Uniform("u", NativeMethods.ShaderStage.Vertex, NativeMethods.UniformType.Float2, 8));

			Assert.That(layout.TryGetSlot("u", out var slot), Is.True);
			Assert.That(slot.Type, Is.EqualTo(NativeMethods.UniformType.Float2));
			Assert.That(slot.VertexOffset, Is.EqualTo(8));
			Assert.That(slot.FragmentOffset, Is.EqualTo(16));
		}

		[Test]
		public void TryGetSlotIsFalseForAnUnknownName() =>
			Assert.That(Layout(64, 64).TryGetSlot("nope", out _), Is.False);

		[Test]
		public void FreshBlocksAreSizedAndZeroed()
		{
			var blocks = new UniformBlocks(Layout(64, 128));

			Assert.That(blocks.Vertex.Length, Is.EqualTo(64));
			Assert.That(blocks.Fragment.Length, Is.EqualTo(128));
			Assert.That(blocks.Vertex, Is.All.EqualTo((byte)0));
			Assert.That(blocks.Fragment, Is.All.EqualTo((byte)0));
		}

		[Test]
		public void SetBoolWritesOneAtEveryOffsetAndLeavesTheRestOfBothBlocksAlone()
		{
			var layout = Layout(16, 16,
				Uniform("flag", NativeMethods.ShaderStage.Vertex, NativeMethods.UniformType.Bool, 4),
				Uniform("flag", NativeMethods.ShaderStage.Fragment, NativeMethods.UniformType.Bool, 8));

			var blocks = new UniformBlocks(layout);
			blocks.SetBool("flag", true);

			Assert.That(blocks.Vertex, Is.EqualTo(new byte[] { 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 }));
			Assert.That(blocks.Fragment, Is.EqualTo(new byte[] { 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0 }));

			blocks.SetBool("flag", false);

			Assert.That(blocks.Vertex, Is.All.EqualTo((byte)0));
			Assert.That(blocks.Fragment, Is.All.EqualTo((byte)0));
		}

		[Test]
		public void SetBoolOnAUniformInBothStagesDoesNotDisturbANeighbouringFloat()
		{
			var layout = Layout(32, 32,
				Uniform("other", NativeMethods.ShaderStage.Vertex, NativeMethods.UniformType.Float2, 0),
				Uniform("other", NativeMethods.ShaderStage.Fragment, NativeMethods.UniformType.Float2, 4),
				Uniform("flag", NativeMethods.ShaderStage.Vertex, NativeMethods.UniformType.Bool, 16),
				Uniform("flag", NativeMethods.ShaderStage.Fragment, NativeMethods.UniformType.Bool, 20));

			var blocks = new UniformBlocks(layout);
			blocks.SetFloats("other", new[] { 1f, -2.5f });
			blocks.SetBool("flag", true);

			Assert.That(blocks.Vertex[0..8], Is.EqualTo(Bytes(1f, -2.5f)));
			Assert.That(blocks.Fragment[4..12], Is.EqualTo(Bytes(1f, -2.5f)));
			Assert.That(blocks.Vertex[16], Is.EqualTo((byte)1));
			Assert.That(blocks.Fragment[20], Is.EqualTo((byte)1));
		}

		[TestCase(1, (int)NativeMethods.UniformType.Float)]
		[TestCase(2, (int)NativeMethods.UniformType.Float2)]
		[TestCase(3, (int)NativeMethods.UniformType.Float3)]
		[TestCase(4, (int)NativeMethods.UniformType.Float4)]
		public void SetFloatsCopiesTheBytesOfEachVectorSizeToEveryOffset(int count, int type)
		{
			var values = new float[count];
			for (var i = 0; i < count; i++)
				values[i] = i + 1f;

			var layout = Layout(128, 128,
				Uniform("u", NativeMethods.ShaderStage.Vertex, (NativeMethods.UniformType)type, 8),
				Uniform("u", NativeMethods.ShaderStage.Fragment, (NativeMethods.UniformType)type, 32));

			var blocks = new UniformBlocks(layout);
			blocks.SetFloats("u", values);

			var expected = Bytes(values);
			var length = expected.Length;

			Assert.That(blocks.Vertex[8..(8 + length)], Is.EqualTo(expected));
			Assert.That(blocks.Fragment[32..(32 + length)], Is.EqualTo(expected));

			// The bytes before and after the uniform are untouched.
			Assert.That(blocks.Vertex[7], Is.EqualTo((byte)0));
			Assert.That(blocks.Vertex[8 + length], Is.EqualTo((byte)0));
			Assert.That(blocks.Fragment[31], Is.EqualTo((byte)0));
			Assert.That(blocks.Fragment[32 + length], Is.EqualTo((byte)0));
		}

		[Test]
		public void SetFloatsCopiesSixteenFloatsForAFloat4x4()
		{
			var values = new float[16];
			for (var i = 0; i < values.Length; i++)
				values[i] = i + 1f;

			var layout = Layout(128, 128, Uniform("m", NativeMethods.ShaderStage.Vertex, NativeMethods.UniformType.Float4x4, 16));
			var blocks = new UniformBlocks(layout);

			blocks.SetFloats("m", values);

			Assert.That(blocks.Vertex[16..80], Is.EqualTo(Bytes(values)));
			Assert.That(blocks.Vertex[15], Is.EqualTo((byte)0));
			Assert.That(blocks.Vertex[80], Is.EqualTo((byte)0));
		}

		[Test]
		public void SetFloatsOnAFragmentOnlyUniformLeavesTheVertexBlockZeroed()
		{
			var layout = Layout(64, 64, Uniform("u", NativeMethods.ShaderStage.Fragment, NativeMethods.UniformType.Float2, 8));
			var blocks = new UniformBlocks(layout);

			blocks.SetFloats("u", new[] { 1f, 2f });

			Assert.That(blocks.Vertex, Is.All.EqualTo((byte)0));
			Assert.That(blocks.Fragment[8..16], Is.EqualTo(Bytes(1f, 2f)));
		}

		[Test]
		public void ASecondWriteReplacesTheFirst()
		{
			var layout = Layout(64, 64, Uniform("u", NativeMethods.ShaderStage.Vertex, NativeMethods.UniformType.Float2, 8));
			var blocks = new UniformBlocks(layout);

			blocks.SetFloats("u", new[] { 1f, 2f });
			blocks.SetFloats("u", new[] { -3f, 0.5f });

			Assert.That(blocks.Vertex[8..16], Is.EqualTo(Bytes(-3f, 0.5f)));
		}

		[Test]
		public void SetBoolWithAnUnknownNameThrowsKeyNotFoundException()
		{
			var blocks = new UniformBlocks(Layout(64, 64));

			Assert.Throws<KeyNotFoundException>(() => blocks.SetBool("nope", true));
		}

		[Test]
		public void SetFloatsWithAnUnknownNameThrowsKeyNotFoundException()
		{
			var blocks = new UniformBlocks(Layout(64, 64));

			Assert.Throws<KeyNotFoundException>(() => blocks.SetFloats("nope", new[] { 1f }));
		}

		[Test]
		public void SetBoolOnANonBoolSlotThrowsInvalidOperationException()
		{
			var layout = Layout(64, 64, Uniform("u", NativeMethods.ShaderStage.Vertex, NativeMethods.UniformType.Float, 0));
			var blocks = new UniformBlocks(layout);

			Assert.Throws<InvalidOperationException>(() => blocks.SetBool("u", true));
		}

		[Test]
		public void SetFloatsOfTwoIntoAFloatSlotThrowsInvalidOperationException()
		{
			var layout = Layout(64, 64, Uniform("u", NativeMethods.ShaderStage.Vertex, NativeMethods.UniformType.Float, 0));
			var blocks = new UniformBlocks(layout);

			Assert.Throws<InvalidOperationException>(() => blocks.SetFloats("u", new[] { 1f, 2f }));
		}

		[Test]
		public void SetFloatsOfFourIntoAFloat4x4SlotThrowsInvalidOperationException()
		{
			var layout = Layout(64, 64, Uniform("m", NativeMethods.ShaderStage.Vertex, NativeMethods.UniformType.Float4x4, 0));
			var blocks = new UniformBlocks(layout);

			Assert.Throws<InvalidOperationException>(() => blocks.SetFloats("m", new[] { 1f, 2f, 3f, 4f }));
		}

		[TestCase(0)]
		[TestCase(5)]
		[TestCase(6)]
		public void SetFloatsWithAnyOtherCountThrowsArgumentException(int count)
		{
			var layout = Layout(64, 64, Uniform("u", NativeMethods.ShaderStage.Vertex, NativeMethods.UniformType.Float4, 8));
			var blocks = new UniformBlocks(layout);

			Assert.Throws<ArgumentException>(() => blocks.SetFloats("u", new float[count]));
		}
	}
}
