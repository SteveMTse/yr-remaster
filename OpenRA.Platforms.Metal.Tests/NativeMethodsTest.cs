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
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text.RegularExpressions;
using NUnit.Framework;

namespace OpenRA.Platforms.Metal.Tests
{
	// Guards the C# half of the Metal boundary: NativeMethods' P/Invoke declarations against the C header they call,
	// platform/apple/metal/Sources/CYRMetal/include/yrmetal.h. Swift compiles against that header, so it is the truth;
	// a declaration that drifts from it (a missing parameter, a bool passed as four bytes, a field at the wrong offset)
	// corrupts memory at run time instead of failing to compile. The fixture is copied next to the test binary.
	[TestFixture]
	public class NativeMethodsTest
	{
		// Read per test: TestContext.CurrentContext belongs to the running test, and a static initializer runs outside one.
		static string HeaderPath => Path.Combine(TestContext.CurrentContext.TestDirectory, "fixtures", "yrmetal.h");

		// Every yrm_ function in the header has exactly one P/Invoke declaration, and vice versa.
		[Test]
		public void EveryHeaderFunctionIsDeclaredOnce()
		{
			var header = Parse();
			var invokes = Invokes();

			Assert.That(invokes.Select(i => i.EntryPoint).Distinct().Count(), Is.EqualTo(invokes.Count), "no entry point is declared twice");
			Assert.That(header.Functions.Keys.OrderBy(n => n), Is.EqualTo(invokes.Select(i => i.EntryPoint).OrderBy(n => n)),
				"every header function is declared and every declaration names a header function");
		}

		// A parameter the C# side forgot or added shifts every argument after it.
		[Test]
		public void ParametersMatchInNumber()
		{
			var header = Parse();
			var declared = Declared();

			foreach (var (name, cFunction) in header.Functions)
				Assert.That(declared[name].GetParameters().Length, Is.EqualTo(cFunction.Parameters.Count),
					$"{name} takes {cFunction.Parameters.Count} parameters");
		}

		// The marshaller's default for a C# bool is the four-byte Win32 BOOL while a C bool is one byte. Arguments travel in registers,
		// so nothing shifts there, but a returned bool carries three bytes of garbage and reads as true; U1 makes it one byte.
		[Test]
		public void BooleansCrossAsOneByte()
		{
			var header = Parse();
			var declared = Declared();

			foreach (var (name, cFunction) in header.Functions)
			{
				var method = declared[name];
				var parameters = method.GetParameters();

				for (var i = 0; i < cFunction.Parameters.Count; i++)
				{
					if (!cFunction.Parameters[i].IsBool)
						continue;

					var marshal = parameters[i].GetCustomAttribute<MarshalAsAttribute>();
					Assert.That(OneByte(marshal), Is.True, $"{name}: `{parameters[i].Name}` is a C bool and marshals as one byte");
				}

				if (!cFunction.ReturnsBool)
					continue;

				var returned = method.ReturnParameter.GetCustomAttribute<MarshalAsAttribute>();
				Assert.That(OneByte(returned), Is.True, $"{name} returns a C bool and marshals it as one byte");
			}
		}

		// The structs are passed by value or by pointer; a field at the wrong offset reads garbage.
		[TestCase("yrm_vertex_attribute", typeof(NativeMethods.VertexAttribute))]
		[TestCase("yrm_uniform_info", typeof(NativeMethods.UniformInfo))]
		[TestCase("yrm_draw_call", typeof(NativeMethods.DrawCall))]
		[TestCase("yrm_stats", typeof(NativeMethods.Stats))]
		[TestCase("yrm_gesture", typeof(NativeMethods.Gesture))]
		public void StructsMatchTheHeaderLayout(string name, Type type)
		{
			var header = Parse();
			var cStruct = header.Structs[name];
			var fields = type.GetFields(BindingFlags.Public | BindingFlags.Instance).OrderBy(f => f.MetadataToken).ToArray();

			Assert.That(fields.Length, Is.EqualTo(cStruct.Fields.Count), $"{name} has {cStruct.Fields.Count} fields");

			for (var i = 0; i < cStruct.Fields.Count; i++)
			{
				var cField = cStruct.Fields[i];
				var field = fields[i];
				Assert.That(field.Name, Is.EqualTo(PascalCase(cField.Name)), $"{name}.{cField.Name} is declared as {PascalCase(cField.Name)}");
				Assert.That(Marshal.OffsetOf(type, field.Name), Is.EqualTo(new IntPtr(cField.Offset)), $"{name}.{field.Name} sits at offset {cField.Offset}");

				// Padding can keep every offset right while a field is too narrow, as a uint in place of a uint64_t.
				Assert.That(Marshal.SizeOf(field.FieldType), Is.EqualTo(cField.Size), $"{name}.{field.Name} is {cField.Size} bytes");
			}

			Assert.That(Marshal.SizeOf(type), Is.EqualTo(cStruct.Size), $"{name} is {cStruct.Size} bytes");
		}

		// Guards the parser below: if it silently finds nothing, every other test would pass vacuously.
		[Test]
		public void TheHeaderParses()
		{
			var header = Parse();

			Assert.That(header.Functions.Count, Is.AtLeast(38), "the header declares at least 38 functions");
			Assert.That(header.Functions.ContainsKey("yrm_context_create"), Is.True, "yrm_context_create, which returns a pointer, was found");
			Assert.That(header.Functions["yrm_shader_uniform"].ReturnsBool, Is.True, "yrm_shader_uniform returns a bool");

			foreach (var name in new[] { "yrm_vertex_attribute", "yrm_uniform_info", "yrm_draw_call", "yrm_stats" })
				Assert.That(header.Structs.ContainsKey(name), Is.True, $"the struct `{name}` was found");

			Assert.That(header.Structs["yrm_draw_call"].Fields.Count, Is.EqualTo(12), "yrm_draw_call has 12 fields");
			Assert.That(header.Structs["yrm_uniform_info"].Size, Is.EqualTo(76), "yrm_uniform_info is 76 bytes");
		}

		static List<(string EntryPoint, MethodInfo Method, DllImportAttribute Import)> Invokes()
		{
			var result = new List<(string EntryPoint, MethodInfo Method, DllImportAttribute Import)>();
			foreach (var method in typeof(NativeMethods).GetMethods(BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static))
			{
				var import = method.GetCustomAttribute<DllImportAttribute>();
				if (import != null)
					result.Add((import.EntryPoint ?? method.Name, method, import));
			}

			return result;
		}

		static Dictionary<string, MethodInfo> Declared()
		{
			var result = new Dictionary<string, MethodInfo>();
			foreach (var (entryPoint, method, _) in Invokes())
				result[entryPoint] = method;

			return result;
		}

		static ParsedHeader Parse() => Parse(File.ReadAllText(HeaderPath));

		static ParsedHeader Parse(string text)
		{
			var header = new ParsedHeader();
			var source = StripComments(text);

			// A declaration is `<return type> yrm_<name>(<parameters>);` starting at the start of a line: the return type may end in `*`,
			// as in `yrm_context *yrm_context_create(...)`, and cannot cross a newline, `;`, `{`, `}` or `#`. The parameters may span lines
			// but hold no parentheses, so the match stops at the closing one; a typedef has none.
			const string Declarations = @"^(?<type>[^\n;{}()#]*?[\s*])(?<name>yrm_[A-Za-z0-9_]+)\s*\((?<parameters>[^)]*)\)\s*;";
			foreach (var match in Regex.Matches(source, Declarations, RegexOptions.Multiline).Cast<Match>())
			{
				var function = new CFunction { ReturnsBool = match.Groups["type"].Value.Trim() == "bool" };

				// The parameters hold no parentheses and the header has no array parameters, so top-level commas separate them.
				var arguments = new List<string>(match.Groups["parameters"].Value.Split(',', StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries));
				if (arguments.Count == 1 && arguments[0] == "void")
					arguments.Clear();

				foreach (var argument in arguments)
					function.Parameters.Add(ParseParameter(argument));

				header.Functions[match.Groups["name"].Value] = function;
			}

			const string Structs = @"typedef\s+struct\s+(?<name>yrm_[A-Za-z0-9_]*)\s*\{(?<body>[^{}]*)\}\s*yrm_[A-Za-z0-9_]*\s*;";
			foreach (var match in Regex.Matches(source, Structs).Cast<Match>())
			{
				var cStruct = new CStruct();
				foreach (var field in match.Groups["body"].Value.Split(';', StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries))
					cStruct.Fields.Add(ParseField(field));

				cStruct.Size = Layout(cStruct);
				header.Structs[match.Groups["name"].Value] = cStruct;
			}

			return header;
		}

		static string StripComments(string text) => Regex.Replace(Regex.Replace(text, @"/\*.*?\*/", "", RegexOptions.Singleline), @"//[^\n]*", "");

		static CParameter ParseParameter(string declaration)
		{
			var match = Regex.Match(declaration.Trim(), @"^(?<type>.*?)\s*(?<name>[A-Za-z_][A-Za-z0-9_]*)$");
			Assert.That(match.Success, Is.True, $"the parameter `{declaration}` is `<type> <name>`");

			return new CParameter { Name = match.Groups["name"].Value, IsBool = match.Groups["type"].Value.Trim() == "bool" };
		}

		static CField ParseField(string declaration)
		{
			var match = Regex.Match(declaration.Trim(), @"^(?<type>.*[\s*])(?<name>[A-Za-z_][A-Za-z0-9_]*)\s*(?:\[(?<count>\d+)\])?$");
			Assert.That(match.Success, Is.True, $"the field `{declaration}` is `<type> <name>;` or `<type> <name>[<n>];`");

			var size = SizeOf(match.Groups["type"].Value.Trim());
			var count = match.Groups["count"].Success ? int.Parse(match.Groups["count"].Value, NumberFormatInfo.InvariantInfo) : 1;

			return new CField { Name = match.Groups["name"].Value, Alignment = size, Offset = 0, Size = size * count };
		}

		static int SizeOf(string type)
		{
			if (type.Contains('*'))
				return IntPtr.Size;

			switch (type)
			{
				case "int32_t":
				case "float":
					return 4;

				case "uint64_t":
				case "int64_t":
				case "double":
					return 8;

				case "bool":
				case "char":
				case "uint8_t":
					return 1;
			}

			throw new InvalidDataException($"unknown C type `{type}`");
		}

		// C's natural alignment: each field starts at a multiple of its own alignment, and the struct is padded to its largest one.
		static int Layout(CStruct cStruct)
		{
			var offset = 0;
			var largest = 1;

			foreach (var field in cStruct.Fields)
			{
				offset = (offset + field.Alignment - 1) / field.Alignment * field.Alignment;
				field.Offset = offset;
				offset += field.Size;
				largest = Math.Max(largest, field.Alignment);
			}

			return (offset + largest - 1) / largest * largest;
		}

		static string PascalCase(string name) => string.Concat(name.Split('_').Select(part => char.ToUpperInvariant(part[0]) + part[1..]));

		static bool OneByte(MarshalAsAttribute marshal) => marshal != null && marshal.Value == UnmanagedType.U1;

		sealed class CParameter
		{
			public string Name;
			public bool IsBool;
		}

		sealed class CFunction
		{
			public List<CParameter> Parameters = new();
			public bool ReturnsBool;
		}

		sealed class CField
		{
			public string Name;
			public int Offset;
			public int Size;
			public int Alignment;
		}

		sealed class CStruct
		{
			public List<CField> Fields = new();
			public int Size;
		}

		sealed class ParsedHeader
		{
			public Dictionary<string, CFunction> Functions = new();
			public Dictionary<string, CStruct> Structs = new();
		}
	}
}
