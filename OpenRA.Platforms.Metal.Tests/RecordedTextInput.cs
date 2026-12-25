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
using OpenRA.Primitives;

namespace OpenRA.Platforms.Metal.Tests
{
	/// <summary>
	/// Text input that writes down what it is asked, as "start 100,500 300x25" for a field at 100,500 that is 300 wide and
	/// 25 high, or "stop".
	/// </summary>
	sealed class RecordedTextInput : ITextInput
	{
		readonly List<string> calls = new();

		public string[] Take()
		{
			var taken = calls.ToArray();
			calls.Clear();
			return taken;
		}

		void ITextInput.Start(Rectangle field) =>
			calls.Add($"start {field.X},{field.Y} {field.Width}x{field.Height}");

		void ITextInput.Stop() => calls.Add("stop");
	}
}
