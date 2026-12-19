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
using NUnit.Framework;
using OpenRA.GameRules;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Lint;
using OpenRA.Mods.YR.Traits;
using OpenRA.Mods.YR.Warheads;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// A berserk unit that takes an order is the player's again: these rules catch every way the engine's RejectsOrders
	// would let one through.
	[TestFixture]
	public class CheckBerserkActorsTest
	{
		static readonly Dictionary<string, WeaponInfo> NoWeapons = new();

		[Test]
		public void AnActorThatCantGoBerserkIsLeftAlone()
		{
			Assert.That(Check(Actor(Rejects("deployed", reject: "Move"))), Is.Empty);
		}

		[Test]
		public void ABerserkActorThatRefusesEveryOrderWhileBerserkIsLeftAlone()
		{
			Assert.That(Check(Actor(Berserkable("berserk"), Rejects("berserk"))), Is.Empty);
		}

		[TestCase("berserk || deployed")]
		[TestCase(null)]
		public void ARefusalThatHoldsWheneverTheActorIsBerserkIsEnough(string gate)
		{
			Assert.That(Check(Actor(Berserkable("berserk"), Rejects(gate))), Is.Empty);
		}

		[Test]
		public void ABerserkableThatNeedsNoConditionIsReported()
		{
			var errors = Check(Actor(Berserkable(null), Rejects("berserk")));

			Assert.That(errors, Has.Count.EqualTo(1));
			Assert.That(errors[0], Does.Contain("unit").And.Contain("Berserkable"));
		}

		[TestCase("berserk && !chronodisable")]
		[TestCase("!berserk")]
		public void ABerserkableThatNeedsMoreOrOtherThanOneConditionIsReported(string gate)
		{
			var errors = Check(Actor(Berserkable(gate), Rejects("berserk")));

			Assert.That(errors, Has.Count.EqualTo(1));
			Assert.That(errors[0], Does.Contain("unit").And.Contain("Berserkable"));
		}

		[Test]
		public void ABerserkActorThatRefusesNothingIsReported()
		{
			var errors = Check(Actor(Berserkable("berserk")));

			Assert.That(errors, Has.Count.EqualTo(1));
			Assert.That(errors[0], Does.Contain("unit").And.Contain("'berserk'"));
		}

		[TestCase("deployed")]
		[TestCase("berserk && deployed")]
		public void ARefusalThatMayBeOffWhileBerserkIsReported(string gate)
		{
			var errors = Check(Actor(Berserkable("berserk"), Rejects(gate)));

			Assert.That(errors, Has.Count.EqualTo(1));
			Assert.That(errors[0], Does.Contain("unit").And.Contain("'berserk'"));
		}

		[Test]
		public void ARefusalThatLetsOrdersThroughIsNoRefusalOfEveryOrder()
		{
			var errors = Check(Actor(Berserkable("berserk"), Rejects("berserk", except: "Stop")));

			Assert.That(errors, Has.Count.EqualTo(2), "it refuses less than every order, and it lets Stop through");
		}

		// Once any enabled RejectsOrders names orders, the engine accepts every order that none of them names, so a
		// list enabled while berserk opens what the refusal of every order closed.
		[TestCase("deployed", "Move", null)]
		[TestCase("deployed", null, "Stop")]
		[TestCase(null, "Move", null)]
		[TestCase("deployed || berserk", "Move", null)]
		public void AListOfOrdersThatMayBeEnabledWhileBerserkIsReported(string gate, string reject, string except)
		{
			var errors = Check(Actor(Berserkable("berserk"), Rejects("berserk"), Rejects(gate, reject, except)));

			Assert.That(errors, Has.Count.EqualTo(1));
			Assert.That(errors[0], Does.Contain("unit").And.Contain("'berserk'"));
		}

		[TestCase("deployed && !berserk")]
		[TestCase("!berserk")]
		public void AListOfOrdersThatIsOffWhileBerserkIsLeftAlone(string gate)
		{
			var actor = Actor(Berserkable("berserk"), Rejects("berserk"), Rejects(gate, reject: "Move, EnterTransport"));

			Assert.That(Check(actor), Is.Empty);
		}

		[TestCase("1")]
		[TestCase("250")]
		public void AWarheadThatGrantsTimeIsLeftAlone(string damage)
		{
			var unit = Actor(Berserkable("berserk"), Rejects("berserk"));

			Assert.That(Check(Weapons(("ChaosGas", Gas(damage))), unit), Is.Empty);
		}

		[TestCase("0")]
		[TestCase("-40")]
		public void AWarheadThatGrantsNoTimeIsReportedByItsWeapon(string damage)
		{
			var unit = Actor(Berserkable("berserk"), Rejects("berserk"));
			var errors = Check(Weapons(("ChaosGas", Gas("100")), ("FaultyGas", Gas(damage))), unit);

			Assert.That(errors, Has.Count.EqualTo(1));
			Assert.That(errors[0], Does.Contain("FaultyGas").And.Contain("Damage"));
		}

		// A typo in a warhead's condition leaves it valid against nothing, which nothing else would show.
		[Test]
		public void AWarheadThatGrantsAConditionNoBerserkableNeedsIsReportedByItsWeapon()
		{
			var unit = Actor(Berserkable("berserk"), Rejects("berserk"));
			var errors = Check(Weapons(("ChaosGas", Gas("100", "bersek"))), unit);

			Assert.That(errors, Has.Count.EqualTo(1));
			Assert.That(errors[0], Does.Contain("ChaosGas").And.Contain("'bersek'"));
		}

		[Test]
		public void AWarheadWithNoBerserkActorAtAllIsReported()
		{
			var errors = Check(Weapons(("ChaosGas", Gas("100"))));

			Assert.That(errors, Has.Count.EqualTo(1));
			Assert.That(errors[0], Does.Contain("ChaosGas"));
		}

		[Test]
		public void EachWarheadIsCheckedAgainstEveryActorsCondition()
		{
			var errors = Check(Weapons(("ChaosGas", Gas("100")), ("FrenzyGas", Gas("100", "frenzy"))),
				Actor(Berserkable("berserk"), Rejects("berserk")),
				new ActorInfo("tank", new TraitInfo[] { Berserkable("frenzy"), Rejects("frenzy") }));

			Assert.That(errors, Is.Empty);
		}

		[Test]
		public void AGasThatAimsOnlyAtWhatCanGoBerserkIsLeftAlone()
		{
			var errors = Check(Weapons(("ChaosGas", Gas("100"))),
				Actor(Berserkable("berserk"), Rejects("berserk"), Targetable("Ground")),
				new ActorInfo("bunker", Targetable("Building")));

			Assert.That(errors, Is.Empty);
		}

		// The engine fires a weapon at whatever its target types take, whether or not one of its warheads does anything there.
		[Test]
		public void AGasThatAimsAtWhatCantGoBerserkIsReportedOnce()
		{
			var errors = Check(Weapons(("ChaosGas", Gas("100"))),
				Actor(Berserkable("berserk"), Rejects("berserk"), Targetable("Ground")),
				new ActorInfo("bunker", Targetable("Building"), Targetable("Ground")),
				new ActorInfo("turret", Targetable("Ground")),
				new ActorInfo("cloud", Targetable("Air")));

			Assert.That(errors, Is.EqualTo(new[]
			{
				"ChaosGas: it aims at bunker, which has no Berserkable, and at 1 more such actors; a weapon with a "
					+ "BerserkWarhead must aim only at what it can send berserk."
			}));
		}

		[Test]
		public void AnOrdinaryWeaponMayAimAtWhatCantGoBerserk()
		{
			var weapons = new Dictionary<string, WeaponInfo> { ["Shell"] = TraitYaml.Weapon(null) };

			Assert.That(Check(weapons, new ActorInfo("bunker", Targetable("Ground"))), Is.Empty);
		}

		[Test]
		public void AConditionNamedOnlyByAGateTheLintReportsDoesNotCount()
		{
			var unit = Actor(Berserkable("berserk && !chronodisable"), Rejects("berserk"));
			var errors = Check(Weapons(("ChaosGas", Gas("100"))), unit);

			Assert.That(errors, Has.Count.EqualTo(2));
			Assert.That(errors[0], Does.Contain("Berserkable"));
			Assert.That(errors[1], Does.Contain("ChaosGas"));
		}

		[Test]
		public void EachBerserkActorIsCheckedOnItsOwn()
		{
			var errors = Check(NoWeapons,
				Actor(Berserkable("berserk"), Rejects("berserk")),
				new ActorInfo("tank", new TraitInfo[] { Berserkable("berserk") }));

			Assert.That(errors, Has.Count.EqualTo(1));
			Assert.That(errors[0], Does.Contain("tank"));
		}

		// The lint tries every combination of a gate's other conditions, so it checks a gate that names sixteen of them at
		// most and reports one that names more.
		[Test]
		public void AGateWithSixteenOtherConditionsIsChecked()
		{
			var errors = Check(Actor(Berserkable("berserk"), Rejects("berserk"), Rejects(Gate(16), reject: "Move")));

			Assert.That(errors, Is.Empty);
		}

		[Test]
		public void AGateWithMoreThanSixteenOtherConditionsIsReported()
		{
			var errors = Check(Actor(Berserkable("berserk"), Rejects("berserk"), Rejects(Gate(17), reject: "Move")));

			Assert.That(errors, Has.Count.EqualTo(1));
			Assert.That(errors[0], Does.Contain("too many conditions"));
		}

		static List<string> Check(params ActorInfo[] actors)
		{
			return Check(NoWeapons, actors);
		}

		static List<string> Check(Dictionary<string, WeaponInfo> weapons, params ActorInfo[] actors)
		{
			var errors = new List<string>();
			CheckBerserkActors.Check(errors.Add, actors, weapons);
			return errors;
		}

		static ActorInfo Actor(params TraitInfo[] traits)
		{
			return new ActorInfo("unit", traits);
		}

		static BerserkableInfo Berserkable(string requiresCondition)
		{
			return requiresCondition == null
				? TraitYaml.Load<BerserkableInfo>()
				: TraitYaml.Load<BerserkableInfo>(("RequiresCondition", requiresCondition));
		}

		// A gate that is off while berserk and names `others` conditions besides.
		static string Gate(int others)
		{
			return "!berserk" + string.Concat(Enumerable.Range(1, others).Select(i => $" && c{i}"));
		}

		// A RejectsOrders that needs the gate, or none if it is null, and names the orders given, if any.
		static RejectsOrdersInfo Rejects(string gate, string reject = null, string except = null)
		{
			var fields = new List<(string Key, string Value)>();
			if (gate != null)
				fields.Add(("RequiresCondition", gate));

			if (reject != null)
				fields.Add(("Reject", reject));

			if (except != null)
				fields.Add(("Except", except));

			return TraitYaml.Load<RejectsOrdersInfo>(fields.ToArray());
		}

		static TargetableInfo Targetable(string targetTypes)
		{
			return TraitYaml.Load<TargetableInfo>(("TargetTypes", targetTypes));
		}

		// Weapons that aim at the ground, as the engine's do unless their rules say otherwise.
		static Dictionary<string, WeaponInfo> Weapons(params (string Name, BerserkWarhead Warhead)[] weapons)
		{
			var named = new Dictionary<string, WeaponInfo>();
			foreach (var (name, warhead) in weapons)
			{
				var weapon = TraitYaml.Weapon(null);
				weapon.Warheads.Add(warhead);
				named[name] = weapon;
			}

			return named;
		}

		static BerserkWarhead Gas(string damage, string condition = "berserk")
		{
			return TraitYaml.Load<BerserkWarhead>(("Condition", condition), ("Damage", damage));
		}
	}
}
