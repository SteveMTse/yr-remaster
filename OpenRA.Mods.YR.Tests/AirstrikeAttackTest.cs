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
using NUnit.Framework;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Activities;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// Which relationships hold a strike: the strike ends once its target leaves them, whoever it comes to belong to.
	[TestFixture]
	public class AirstrikeAttackTest
	{
		const PlayerRelationship Anyone = PlayerRelationship.Enemy | PlayerRelationship.Neutral | PlayerRelationship.Ally;

		static ArmamentInfo Designator(params (string Key, string Value)[] fields)
		{
			var nodes = new List<MiniYamlNode> { new("Weapon", "Flare") };
			foreach (var (key, value) in fields)
				nodes.Add(new MiniYamlNode(key, value));

			return FieldLoader.Load<ArmamentInfo>(new MiniYaml("", nodes));
		}

		[Test]
		public void AMarkOnAnEnemyHoldsTheStrikeToEnemies()
		{
			Assert.That(AirstrikeAttack.HeldRelationships(PlayerRelationship.Enemy, Designator()),
				Is.EqualTo(PlayerRelationship.Enemy));
		}

		[TestCase(PlayerRelationship.Neutral)]
		[TestCase(PlayerRelationship.Ally)]
		[TestCase(PlayerRelationship.None)]
		public void AForcedMarkHoldsTheStrikeToWhatAForcedAttackMayHit(PlayerRelationship atMark)
		{
			Assert.That(AirstrikeAttack.HeldRelationships(atMark, Designator()), Is.EqualTo(Anyone));
		}

		[Test]
		public void AMarkTheDesignatorMayMakeWithoutForceHoldsTheStrikeToItsOwnRelationships()
		{
			var designator = Designator(("TargetRelationships", "Enemy, Neutral"));
			Assert.That(AirstrikeAttack.HeldRelationships(PlayerRelationship.Neutral, designator),
				Is.EqualTo(PlayerRelationship.Enemy | PlayerRelationship.Neutral));
		}

		[Test]
		public void AForcedMarkIsHeldToTheDesignatorsOwnForcedRelationships()
		{
			var designator = Designator(("ForceTargetRelationships", "Enemy, Neutral"));
			Assert.That(AirstrikeAttack.HeldRelationships(PlayerRelationship.Neutral, designator),
				Is.EqualTo(PlayerRelationship.Enemy | PlayerRelationship.Neutral));
		}
	}
}
