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
using NUnit.Framework;

namespace OpenRA.Platforms.Metal.Tests
{
	// The native layer's text ends at its first NUL, and a full buffer has none.
	[TestFixture]
	public class NativeTextTests
	{
		[Test]
		public void TextEndsAtTheFirstNul() =>
			Assert.That(NativeMethods.Text(new byte[] { 0x61, 0x62, 0, 0x63 }), Is.EqualTo("ab"));

		[Test]
		public void ABufferWithoutANulIsReadWhole() =>
			Assert.That(NativeMethods.Text(new byte[] { 0x61, 0x62, 0x63 }), Is.EqualTo("abc"));

		[Test]
		public void ANulFirstReadsAsEmpty() =>
			Assert.That(NativeMethods.Text(new byte[] { 0, 0x61 }), Is.Empty);

		[Test]
		public void AnEmptyBufferReadsAsEmpty() =>
			Assert.That(NativeMethods.Text(Array.Empty<byte>()), Is.Empty);

		[Test]
		public void TextIsDecodedAsUtf8() =>
			Assert.That(NativeMethods.Text(new byte[] { 0x63, 0x61, 0x66, 0xC3, 0xA9, 0 }), Is.EqualTo("café"));
	}
}
