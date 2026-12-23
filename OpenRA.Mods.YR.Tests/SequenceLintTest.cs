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
using OpenRA.Mods.Common.Lint;
using OpenRA.Mods.YR.Lint;

namespace OpenRA.Mods.YR.Tests
{
	// The engine runs a sequences pass once for each tileset, but these lints check sequences' names, which every tileset
	// shares: as sequences passes, they would report each finding once for each tileset (SequenceLint).
	[TestFixture]
	public class SequenceLintTest
	{
		[TestCase(typeof(CheckDeathAnimations))]
		[TestCase(typeof(CheckFootprintSequences))]
		public void ALintOfSequenceNamesChecksTheModOnceNotOnceForEachTileset(Type lint)
		{
			Assert.That(lint.GetInterfaces(),
				Does.Contain(typeof(ILintPass)).And.Contain(typeof(ILintMapPass)).And.Not.Contain(typeof(ILintSequencesPass)));
		}
	}
}
