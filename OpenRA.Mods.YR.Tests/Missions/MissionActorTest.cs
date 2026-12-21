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

using NUnit.Framework;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class MissionActorTest
	{
		[TestCase(true, false, false, true, TestName = "Whom they control is theirs to command.")]
		[TestCase(true, true, false, true, TestName = "So is whom they take from another's control into theirs.")]
		[TestCase(false, true, true, true, TestName = "One that is freed is theirs again if it was.")]
		[TestCase(false, true, false, false, TestName = "And a team's again if it was that.")]
		[TestCase(false, false, true, false, TestName = "What a trigger gives them is a team's to take.")]
		public void WhatThePlayerComesToOwnIsTheirsToCommand(bool isMastered, bool isFreed, bool wasLeft, bool isLeft)
		{
			Assert.That(MissionActor.IsLeftToPerson(isMastered, isFreed, wasLeft), Is.EqualTo(isLeft));
		}
	}
}
