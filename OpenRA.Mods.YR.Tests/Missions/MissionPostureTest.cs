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
using OpenRA.Mods.YR.Missions;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class MissionPostureTest
	{
		[TestCase(true, true, false, Posture.Hunt)]
		[TestCase(true, false, true, Posture.Hunt)]
		[TestCase(false, true, false, Posture.AreaGuard)]
		[TestCase(false, true, true, Posture.Guard)]
		[TestCase(false, false, false, Posture.Guard)]
		public void WhomAPersonToldHowToStandDoesntGuardTheArea(bool isHunting, bool guardsArea, bool isTold, Posture posture)
		{
			Assert.That(MissionPosture.DefaultOf(isHunting, guardsArea, isTold), Is.EqualTo(posture));
		}
	}
}
