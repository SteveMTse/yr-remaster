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
using System.Linq;
using System.Runtime.CompilerServices;
using NUnit.Framework;
using OpenRA.Mods.YR.Missions;
using OpenRA.Mods.YR.Traits;
using OpenRA.Primitives;
using static OpenRA.Mods.YR.Tests.MissionRules;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class CarrierEventsTest
	{
		static readonly Player Blue = House("Blue");
		static readonly Player Ally = House("Ally");
		static readonly Player Red = House("Red");

		[OneTimeSetUp]
		public void SetUp()
		{
			Blue.AlliedPlayersMask = Ally.PlayerMask;
			Ally.AlliedPlayersMask = Blue.PlayerMask;
		}

		// By the time that a trigger looks, the carrier may be out of the world and so without traits or owner, as here.
		static MissionMoment Moment(Occurrence occurrence, Player by, int hp = 0)
		{
			return new MissionMoment(occurrence, MissionRules.Carrier(1), sourceOwner: by)
			{
				CarrierOwner = Blue,
				CarrierHP = hp,
				CarrierMaxHP = 410
			};
		}

		static Player House(string name)
		{
			var player = (Player)RuntimeHelpers.GetUninitializedObject(typeof(Player));
			player.PlayerMask = new LongBitSet<PlayerBitMask>(name);
			typeof(Player).GetField(nameof(Player.InternalName)).SetValue(player, name);
			return player;
		}

		[TestCase(410, false)]
		[TestCase(103, false)]
		[TestCase(102, true)]
		[TestCase(0, true)]
		public void AQuarterOfItsHealthIsMeasuredAsItWasHit(int hp, bool isMet)
		{
			Assert.That(new QuarterHealthEvent().IsMet(null, Moment(Occurrence.Attacked, Red, hp)), Is.EqualTo(isMet));
		}

		[TestCase(Occurrence.Destroyed, "Destroyed, DestroyedNotInfiltrated, DestroyedByAnyone")]
		[TestCase(Occurrence.Taken, "Destroyed, DestroyedNotInfiltrated")]
		[TestCase(Occurrence.UsedUp, "Destroyed")]
		public void EachKindOfLossSpringsWhatCountsIt(Occurrence loss, string springs)
		{
			var events = new[] { "Destroyed", "DestroyedNotInfiltrated", "DestroyedByAnyone" };
			var mission = Play(Tag("t", "Always", events.Select(e => Trigger(e, e, "Nothing")).ToArray()));
			var sprung = new List<string>();
			mission.Sprung += t => sprung.Add(t.Info.Id);
			mission.Raise(mission.Tags[0], Moment(loss, Red));
			mission.Tick();
			Assert.That(string.Join(", ", sprung), Is.EqualTo(springs));
		}

		[Test]
		public void AnAircraftOverACellIsForTheOneThatAsksForIt()
		{
			Assert.That(new EnteredByEvent().ListensTo, Is.EqualTo(Occurrence.Entered));
			Assert.That(new EnteredOrOverflownByEvent().ListensTo, Is.EqualTo(Occurrence.Entered | Occurrence.Overflown));
		}

		[Test]
		public void ALineAcrossTheMapIsARowAndOneDownItAColumn()
		{
			Assert.That(new CrossesHorizontalLineEvent().ListensTo, Is.EqualTo(Occurrence.RowCrossed));
			Assert.That(new CrossesVerticalLineEvent().ListensTo, Is.EqualTo(Occurrence.ColumnCrossed));
		}

		[Test]
		public void AFieldForAHouseMeansThatHouseOrAnyThatThereIs()
		{
			Assert.That(MissionTriggers.Means("Blue", Blue), Is.True);
			Assert.That(MissionTriggers.Means("Blue", Red), Is.False);
			Assert.That(MissionTriggers.Means(MissionTriggers.Anyone, Red), Is.True);
			Assert.That(MissionTriggers.Means(MissionTriggers.Anyone, null), Is.False, "it was nobody's doing");
		}

		[Test]
		public void OnlyAStrangerCounts()
		{
			Assert.That(new AttackedByAnyoneEvent().IsMet(null, Moment(Occurrence.Attacked, Red)), Is.True);
			Assert.That(new AttackedByAnyoneEvent().IsMet(null, Moment(Occurrence.Attacked, Ally)), Is.False);
			Assert.That(new AttackedByAnyoneEvent().IsMet(null, Moment(Occurrence.Attacked, Blue)), Is.False);
			Assert.That(new DestroyedByAnyoneEvent().IsMet(null, Moment(Occurrence.Destroyed, Red)), Is.True);
			Assert.That(new DestroyedByAnyoneEvent().IsMet(null, Moment(Occurrence.Destroyed, Ally)), Is.False);
			Assert.That(new DestroyedByAnyoneEvent().IsMet(null, Moment(Occurrence.Destroyed, null)), Is.False, "it was sold");
		}
	}
}
