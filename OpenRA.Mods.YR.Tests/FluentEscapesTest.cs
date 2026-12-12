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

using System.Collections.Generic;
using System.IO;
using NUnit.Framework;

namespace OpenRA.Mods.YR.Tests
{
	// tools/import/csf_to_fluent.py writes every imported string with the escapes in
	// tests/fixtures/fluent-escapes.ftl, and its own tests check it writes exactly that
	// file. This test checks the other half: the engine's Fluent library reads each
	// message back as the original string.
	[TestFixture]
	public class FluentEscapesTest
	{
		static readonly Dictionary<string, string> Expected = new()
		{
			{ "csf-plain", "Plain text" },
			{ "csf-empty", "" },
			{ "csf-newline", "Line one\nLine two" },
			{ "csf-blank-line", "Para one\n\nPara two" },
			{ "csf-trailing-newline", "End\n" },
			{ "csf-padded", "  padded  " },
			{ "csf-only-spaces", "   " },
			{ "csf-braces", "a {b} c" },
			{ "csf-control", "bell\u0007end" },
			{ "csf-tab", "a\tb" },
			{ "csf-quotes", "say \"hi\" \\ ok" },
			{ "csf-leading-bracket", "[bracket first" },
			{ "csf-leading-star", "*star first" },
			{ "csf-leading-dot", ".dot first" },
			{ "csf-hash", "# not a comment" },
			{ "csf-unicode", "café — ü" },
		};

		static FluentBundle LoadFixture()
		{
			var path = Path.Combine(TestContext.CurrentContext.TestDirectory, "fixtures", "fluent-escapes.ftl");
			var errors = new List<string>();
			var bundle = new FluentBundle("en", File.ReadAllText(path), e => errors.Add(e.Message));
			Assert.That(errors, Is.Empty);
			return bundle;
		}

		[TestCaseSource(nameof(Keys))]
		public void MessageReadsBackAsTheOriginalString(string key)
		{
			Assert.That(LoadFixture().GetMessage(key), Is.EqualTo(Expected[key]));
		}

		static IEnumerable<string> Keys => Expected.Keys;
	}
}
