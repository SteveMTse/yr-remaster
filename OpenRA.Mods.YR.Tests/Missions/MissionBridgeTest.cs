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
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class MissionBridgeTest
	{
		// Nothing of a bridge's footprint is occupied, or nobody could cross it.
		[Test]
		public void ABridgeLiesOverTheCellsThatItIsCrossedOn()
		{
			var building = TraitYaml.Load<BuildingInfo>(("Dimensions", "3,1"), ("Footprint", "___"));
			var bridge = new ActorInfo("bridge", building, new MissionBridgeInfo());

			Assert.That(MissionBridgeInfo.Cells(bridge, new CPos(50, -22)),
				Is.EqualTo(new[] { new CPos(50, -22), new CPos(51, -22), new CPos(52, -22) }));
		}
	}
}
