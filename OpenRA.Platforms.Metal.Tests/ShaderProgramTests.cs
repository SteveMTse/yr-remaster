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
using System.Linq;
using NUnit.Framework;
using OpenRA.Graphics;

namespace OpenRA.Platforms.Metal.Tests
{
	// A shader's program is made once per set of bindings and shared, and every program the engine's GLSL has must
	// exist in Metal too.
	[TestFixture]
	public class ShaderProgramTests : MetalContextFixture
	{
		const string TexturedPrefix = "postprocess_textured_";
		const string PostProcessPrefix = "postprocess_";

		// World traits make their shaders again at every map load, so shaders of the same bindings must share one
		// program rather than compile it again each time.
		[Test]
		public void ShadersOfTheSameBindingsShareOneProgram()
		{
			var first = (MetalShader)context.CreateShader(new CombinedShaderBindings());
			var second = (MetalShader)context.CreateShader(new CombinedShaderBindings());

			Assert.That(first.Program, Is.SameAs(second.Program));
		}

		// Post-process passes share their vertex function and attributes and differ only in the fragment function, so
		// each must still get its own program.
		[Test]
		public void ShadersOfOtherBindingsGetTheirOwnProgram()
		{
			var flash = (MetalShader)context.CreateShader(new RenderPostProcessPassShaderBindings("flash"));
			var tint = (MetalShader)context.CreateShader(new RenderPostProcessPassShaderBindings("tint"));

			Assert.That(tint.Program, Is.Not.SameAs(flash.Program));
		}

		// A GLSL fragment program the engine gains without a Metal one has to fail here rather than at map load.
		[TestCaseSource(nameof(EngineFragmentPrograms))]
		public void EveryProgramOfTheEngineIsMade(string program)
		{
			var bindings = BindingsOf(program);

			Assert.That(bindings, Is.Not.Null, $"'{program}' has no bindings in this test.");
			Assert.DoesNotThrow(() => context.CreateShader(bindings));
		}

		// The native layer refuses a program it has no functions for by naming the entry point it looked for.
		[Test]
		public void AMissingProgramIsRefusedWithTheNativeReason()
		{
			var bindings = new MissingProgramBindings();
			var error = Assert.Throws<InvalidProgramException>(() => context.CreateShader(bindings));

			Assert.That(error.Message, Does.Contain("the shaders have no function no_such_program_vertex"));
		}

		// A program that was refused must not be remembered as made, or every later shader of those bindings fails too.
		[Test]
		public void ARefusedProgramIsNotKept()
		{
			var bindings = new MissingProgramBindings();

			Assert.Throws<InvalidProgramException>(() => context.CreateShader(bindings));
			Assert.Throws<InvalidProgramException>(() => context.CreateShader(bindings));
		}

		// The engine asks for every texture its shaders might sample, so a name the program doesn't sample must have no
		// slot, the second time too, when the answer comes from the cache.
		[Test]
		public void AnUnknownTextureHasNoSlot()
		{
			var shader = (MetalShader)context.CreateShader(new CombinedShaderBindings());

			Assert.That(shader.Program.TextureSlot("NoSuchTexture"), Is.EqualTo(-1));
			Assert.That(shader.Program.TextureSlot("NoSuchTexture"), Is.EqualTo(-1));
		}

		// The combined program samples Texture0 by name at every draw.
		[Test]
		public void TheCombinedProgramsTextureHasASlotWithinItsCount()
		{
			var shader = (MetalShader)context.CreateShader(new CombinedShaderBindings());
			var slot = shader.Program.TextureSlot("Texture0");

			Assert.That(slot, Is.GreaterThanOrEqualTo(0));
			Assert.That(slot, Is.LessThan(shader.Program.TextureSlotCount));
		}

		static IEnumerable<string> EngineFragmentPrograms =>
			Directory.GetFiles(Path.Combine(Platform.EngineDir, "glsl"), "*.frag")
				.Select(Path.GetFileNameWithoutExtension)
				.OrderBy(name => name, StringComparer.Ordinal);

		static IShaderBindings BindingsOf(string program)
		{
			if (program == "combined")
				return new CombinedShaderBindings();

			if (program == "model")
				return new ModelShaderBindings();

			if (program.StartsWith(TexturedPrefix, StringComparison.Ordinal))
				return new RenderPostProcessPassTexturedShaderBindings(program[TexturedPrefix.Length..]);

			if (program.StartsWith(PostProcessPrefix, StringComparison.Ordinal))
				return new RenderPostProcessPassShaderBindings(program[PostProcessPrefix.Length..]);

			return null;
		}

		sealed class MissingProgramBindings : IShaderBindings
		{
			public string VertexShaderName => "no_such_program";
			public string VertexShaderCode => "";
			public string FragmentShaderName => "no_such_program";
			public string FragmentShaderCode => "";
			public int Stride => 32;

			public ShaderVertexAttribute[] Attributes => new[]
			{
				new ShaderVertexAttribute("aVertexPosition", ShaderVertexAttributeType.Float, 3, 0)
			};
		}
	}
}
