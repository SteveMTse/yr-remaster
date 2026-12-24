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
		static readonly Player Neutral = House("Neutral");

		// Damage comes from a unit, from the carrier itself, or from the world's own actor, as a trigger's blast does. The
		// world's actor belongs to a house of nobody's, as does a barrel that blows up as it is destroyed.
		static readonly World Stage = (World)RuntimeHelpers.GetUninitializedObject(typeof(World));
		static readonly Actor Hit = OnStage(1);
		static readonly Actor Shooter = OnStage(2);
		static readonly Actor StageItself = OnStage(3);
		static readonly Actor Barrel = OnStage(4);

		[OneTimeSetUp]
		public void SetUp()
		{
			Blue.AlliedPlayersMask = Ally.PlayerMask;
			Ally.AlliedPlayersMask = Blue.PlayerMask;
			typeof(World).GetField(nameof(World.WorldActor)).SetValue(Stage, StageItself);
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

		static MissionMoment HitBy(Actor source, Player owner, int hp, int maxHP)
		{
			return new MissionMoment(Occurrence.Attacked, Hit, source, owner) { CarrierOwner = Blue, CarrierHP = hp, CarrierMaxHP = maxHP };
		}

		static Actor OnStage(uint id)
		{
			var actor = Carrier(id);
			typeof(Actor).GetField(nameof(Actor.World)).SetValue(actor, Stage);
			return actor;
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

		[Test]
		public void ATakeoverIsAnAttackThatDoesNoHarm()
		{
			MissionEvent[] attacks = { new AttackedByEvent(), new AttackedByAnyoneEvent() };
			foreach (var e in attacks)
				Assert.That(e.ListensTo.HasFlag(Occurrence.Controlled), Is.True, e.GetType().Name);

			MissionEvent[] harms = { new FirstDamagedEvent(), new HalfHealthInCombatEvent(), new QuarterHealthEvent() };
			foreach (var e in harms)
				Assert.That(e.ListensTo.HasFlag(Occurrence.Controlled), Is.False, e.GetType().Name);

			Assert.That(new AttackedByAnyoneEvent().IsMet(null, Moment(Occurrence.Controlled, Red)), Is.True);
		}

		[TestCase(400, 200, true)]
		[TestCase(400, 201, false)]
		[TestCase(401, 200, true)]
		[TestCase(401, 201, false)]
		public void HalfItsHealthIsMeasuredAsItWasHit(int maxHP, int hp, bool isMet)
		{
			Assert.That(new HalfHealthInCombatEvent().IsMet(null, HitBy(Shooter, Red, hp, maxHP)), Is.EqualTo(isMet));
		}

		[TestCase(400, 100, true)]
		[TestCase(400, 101, false)]
		[TestCase(403, 100, true)]
		[TestCase(403, 101, false)]
		public void AQuarterInCombatIsMeasuredAsItWasHit(int maxHP, int hp, bool isMet)
		{
			Assert.That(new QuarterHealthInCombatEvent().IsMet(null, HitBy(Shooter, Red, hp, maxHP)), Is.EqualTo(isMet));
		}

		[Test]
		public void OnlySomebodysFireCountsInCombat()
		{
			MissionEvent[] events = { new HalfHealthInCombatEvent(), new QuarterHealthInCombatEvent() };
			foreach (var e in events)
			{
				Assert.That(e.IsMet(null, HitBy(Shooter, Red, 1, 400)), Is.True, $"{e.GetType().Name}: an enemy's");
				Assert.That(e.IsMet(null, HitBy(Shooter, Ally, 1, 400)), Is.True, $"{e.GetType().Name}: a friend's");
				Assert.That(e.IsMet(null, HitBy(Shooter, Blue, 1, 400)), Is.True, $"{e.GetType().Name}: its own house's");
				Assert.That(e.IsMet(null, HitBy(StageItself, Neutral, 1, 400)), Is.False, $"{e.GetType().Name}: the world's own");
				Assert.That(e.IsMet(null, HitBy(Hit, Blue, 1, 400)), Is.False, $"{e.GetType().Name}: its own to itself");
			}
		}

		[Test]
		public void ABlastAsSomethingIsDestroyedIsItsFire()
		{
			// As a barrel is destroyed, the engine has the barrel fire its blast, unless its rules name the killer instead,
			// and nothing tells that blast from a shot that the barrel fired.
			MissionEvent[] events = { new HalfHealthInCombatEvent(), new QuarterHealthInCombatEvent() };
			foreach (var e in events)
				Assert.That(e.IsMet(null, HitBy(Barrel, Neutral, 1, 400)), Is.True, e.GetType().Name);
		}

		[Test]
		public void AQuarterAtAllIsMetByWhateverDidIt()
		{
			var e = new QuarterHealthEvent();
			Assert.That(e.IsMet(null, HitBy(Shooter, Red, 1, 400)), Is.True, "an enemy's");
			Assert.That(e.IsMet(null, HitBy(StageItself, Neutral, 1, 400)), Is.True, "the world's own");
			Assert.That(e.IsMet(null, HitBy(Hit, Blue, 1, 400)), Is.True, "its own to itself");
		}
	}
}
