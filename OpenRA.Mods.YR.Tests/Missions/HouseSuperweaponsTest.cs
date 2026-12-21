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
using System.Reflection;
using NUnit.Framework;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Missions;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class HouseSuperweaponsTest
	{
		const string Order = "StormOrder";
		const BindingFlags Hidden = BindingFlags.Instance | BindingFlags.NonPublic;

		static readonly Dictionary<string, string> Orders = new() { { "Storm", Order } };

		Dictionary<string, SupportPowerInstance> weapons;
		HouseSuperweapons house;

		[SetUp]
		public void SetUp()
		{
			weapons = new Dictionary<string, SupportPowerInstance>();
			house = new HouseSuperweapons(null, weapons, Orders);
		}

		SupportPowerInstance Get(bool isReadyAtOnce = false)
		{
			// Any power will do; this one can't be loaded without the last three.
			var info = TraitYaml.Load<GrantExternalConditionPowerInfo>(
				("ChargeInterval", "1000"), ("StartFullyCharged", isReadyAtOnce ? "true" : "false"),
				("Condition", "stormy"), ("Dimensions", "1,1"), ("Footprint", "x"));

			return weapons[Order] = new SupportPowerInstance(Order, info, null);
		}

		[TestCase(0, 1000)]
		[TestCase(75, 250)]
		[TestCase(100, 0)]
		public void ATriggerSetsHowFarOneIsCharged(int percent, int remaining)
		{
			var storm = Get();
			house.SetCharge("Storm", percent);
			Assert.That(storm.RemainingTicks, Is.EqualTo(remaining));
		}

		[TestCase(150, 0)]
		[TestCase(-50, 1000)]
		public void AChargeStaysBetweenNothingAndAllOfIt(int percent, int remaining)
		{
			var storm = Get();
			house.SetCharge("Storm", percent);
			Assert.That(storm.RemainingTicks, Is.EqualTo(remaining));
		}

		[Test]
		public void AHouseWithoutTheWeaponIsLeftAlone()
		{
			Assert.DoesNotThrow(() => house.SetCharge("Storm", 100));
			Assert.That(house.IsCharged("Storm", 0), Is.False);
		}

		[TestCase(400, 400)]
		[TestCase(3000, 1000)]
		public void AChargeThatIsUnderWayTakesNoLongerThanBefore(int ticks, int remaining)
		{
			var storm = Get();
			house.SetRecharge("Storm", ticks);
			Assert.That(storm.TotalTicks, Is.EqualTo(ticks));
			Assert.That(storm.RemainingTicks, Is.EqualTo(remaining));

			house.Tick();
			Assert.That(storm.RemainingTicks, Is.EqualTo(remaining));
		}

		[TestCase(400)]
		[TestCase(3000)]
		public void AWeaponThatAHouseGetsLaterTakesThatLongFromItsStart(int ticks)
		{
			house.SetRecharge("Storm", ticks);
			house.Tick();

			var storm = Get();
			house.Tick();
			Assert.That(storm.TotalTicks, Is.EqualTo(ticks));
			Assert.That(storm.RemainingTicks, Is.EqualTo(ticks));
		}

		[Test]
		public void AWeaponThatAHouseLostTakesThatLongAgainOnceItHasAnother()
		{
			Get();
			house.SetRecharge("Storm", 3000);
			weapons.Remove(Order);
			house.Tick();

			var another = Get();
			house.Tick();
			Assert.That(another.TotalTicks, Is.EqualTo(3000));
			Assert.That(another.RemainingTicks, Is.EqualTo(3000));
		}

		[Test]
		public void WhatATriggerSetsAfterwardsStays()
		{
			house.SetRecharge("Storm", 3000);
			var storm = Get();
			house.Tick();
			house.SetCharge("Storm", 50);
			house.Tick();
			Assert.That(storm.RemainingTicks, Is.EqualTo(1500));
		}

		[Test]
		public void AWeaponThatIsReadyAtOnceStaysReady()
		{
			house.SetRecharge("Storm", 3000);
			var storm = Get(isReadyAtOnce: true);
			house.Tick();
			Assert.That(storm.TotalTicks, Is.EqualTo(3000));
			Assert.That(storm.RemainingTicks, Is.Zero);
		}

		[Test]
		public void TheLastTriggerDecidesHowLongOneTakes()
		{
			house.SetRecharge("Storm", 3000);
			house.SetRecharge("Storm", 2000);
			var storm = Get();
			house.Tick();
			house.Tick();
			Assert.That(storm.TotalTicks, Is.EqualTo(2000));
		}

		[TestCase(0, false)]
		[TestCase(79, false)]
		[TestCase(80, true)]
		[TestCase(100, true)]
		public void OneIsNearlyReadyFromTheShareOnThatIsAskedFor(int percent, bool isCharged)
		{
			var storm = Get();
			house.SetCharge("Storm", percent);
			Assert.That(house.IsCharged("Storm", 80), Is.False, "it has no power");

			typeof(SupportPowerInstance).GetProperty(nameof(SupportPowerInstance.Active)).SetValue(storm, true);
			Assert.That(house.IsCharged("Storm", 80), Is.EqualTo(isCharged));
			Assert.That(house.IsCharged("Quake", 0), Is.False, "the mod has no such weapon");
		}

		[TestCase(5, false)]
		[TestCase(0, true)]
		public void AReadyWeaponThatHasToChargeAgainSaysBothAgain(int remaining, bool saysNothing)
		{
			var storm = Get(isReadyAtOnce: true);
			Flag("notifiedCharging").SetValue(storm, true);
			Flag("notifiedReady").SetValue(storm, true);
			storm.RemainingTicks = remaining;
			Assert.That(Flag("notifiedCharging").GetValue(storm), Is.EqualTo(saysNothing));
			Assert.That(Flag("notifiedReady").GetValue(storm), Is.EqualTo(saysNothing));
		}

		[Test]
		public void AWeaponThatIsChargingSaysSoOnlyOnce()
		{
			var storm = Get();
			Flag("notifiedCharging").SetValue(storm, true);
			storm.RemainingTicks = 5;
			Assert.That(Flag("notifiedCharging").GetValue(storm), Is.True);
		}

		static FieldInfo Flag(string name)
		{
			return typeof(SupportPowerInstance).GetField(name, Hidden);
		}
	}
}
