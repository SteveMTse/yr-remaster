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

using System.Linq;
using OpenRA.Mods.Common.Activities;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>An action on each unit and building that carries the trigger's tag.</summary>
	public abstract class CarrierAction : MissionAction
	{
		public sealed override void Run(MissionTrigger trigger)
		{
			// What is done to one may take the tag from it.
			foreach (var carrier in trigger.Tag.Carriers.ToArray())
				if (!carrier.IsDead)
					Act(carrier, trigger.Mission);
		}

		protected abstract void Act(Actor carrier, MissionTriggers mission);
	}

	[Desc("Each becomes a house's.")]
	public sealed class ChangeHouseAction : CarrierAction
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.House)]
		[Desc("The house.")]
		public readonly string House = null;

		protected override void Act(Actor carrier, MissionTriggers mission)
		{
			var house = mission.House(House);
			if (carrier.Owner != house)
				carrier.Trait<MissionActor>().GiveTo(house);
		}
	}

	[Desc("Each is destroyed.")]
	public sealed class DestroyAttachedAction : CarrierAction
	{
		protected override void Act(Actor carrier, MissionTriggers mission)
		{
			carrier.Trait<MissionActor>().Destroy();
		}
	}

	[Desc("Each is sold.")]
	public sealed class SellBuildingAction : CarrierAction
	{
		protected override void Act(Actor carrier, MissionTriggers mission)
		{
			carrier.TraitOrDefault<Sellable>()?.Sell(carrier);
		}
	}

	[Desc("Whoever is in one of them leaves it.")]
	public sealed class EvictOccupiersAction : CarrierAction
	{
		protected override void Act(Actor carrier, MissionTriggers mission)
		{
			var cargo = carrier.TraitOrDefault<Cargo>();
			if (cargo != null && !cargo.IsEmpty())
				carrier.QueueActivity(false, new UnloadCargo(carrier, cargo.Info.LoadRange));
		}
	}

	[Desc("Each that sleeps, or keeps out of harm, is on guard from now on.")]
	public sealed class WakeSelfAction : CarrierAction
	{
		protected override void Act(Actor carrier, MissionTriggers mission)
		{
			var posture = carrier.TraitOrDefault<MissionPosture>();
			if (posture != null && (posture.Posture == Posture.Sleep || posture.Posture == Posture.Harmless))
				posture.Take(Posture.Guard);
		}
	}

	[Desc("Each building stands without power from now on, however much its owner has.")]
	public sealed class TurnOffBuildingAction : CarrierAction
	{
		protected override void Act(Actor carrier, MissionTriggers mission)
		{
			carrier.Trait<MissionActor>().TurnOff(mission.Info.UnpoweredCondition);
		}
	}
}
