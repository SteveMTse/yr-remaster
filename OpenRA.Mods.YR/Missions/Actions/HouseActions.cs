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
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Activities;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>An action on a house that it names itself.</summary>
	public abstract class OfHouseAction : MissionAction
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.House)]
		[Desc("The house.")]
		public readonly string House = null;

		public sealed override void Run(MissionTrigger trigger)
		{
			Act(trigger.Mission.House(House), trigger.Mission);
		}

		protected abstract void Act(Player house, MissionTriggers mission);
	}

	/// <summary>An action of the trigger's own house. It does nothing for a trigger that acts for nobody.</summary>
	public abstract class OwnHouseAction : MissionAction
	{
		public sealed override void Run(MissionTrigger trigger)
		{
			if (trigger.House != null)
				Act(trigger.House, trigger.Mission);
		}

		protected abstract void Act(Player house, MissionTriggers mission);
	}

	[Desc("Every unit of the house's hunts for enemies.")]
	public sealed class AllHuntAction : OfHouseAction
	{
		protected override void Act(Player house, MissionTriggers mission)
		{
			mission.Houses.SendHunting(house);
		}
	}

	[Desc("The house sells its buildings, and its units hunt for enemies.")]
	public sealed class FireSaleAction : OfHouseAction
	{
		protected override void Act(Player house, MissionTriggers mission)
		{
			// Those who worked in the buildings come out of them only later.
			mission.Houses.Of(house).IsHunting = true;
			foreach (var building in mission.Houses.Forces(house, MissionForces.Buildings).ToArray())
				building.Actor.TraitOrDefault<Sellable>()?.Sell(building.Actor);

			mission.Houses.SendHunting(house);
		}
	}

	[Desc("Everything that the trigger's house has becomes another's.")]
	public sealed class AllChangeHouseAction : OwnHouseAction
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.House)]
		[Desc("The house that gets it.")]
		public readonly string House = null;

		protected override void Act(Player house, MissionTriggers mission)
		{
			foreach (var force in mission.Houses.Forces(house, MissionForces.All).ToArray())
				force.Trait.GiveTo(mission.House(House));
		}
	}

	[Desc("The trigger's house and another are enemies from now on.")]
	public sealed class MakeEnemyAction : OwnHouseAction
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.House)]
		[Desc("The other house.")]
		public readonly string House = null;

		protected override void Act(Player house, MissionTriggers mission)
		{
			mission.Houses.MakeEnemies(house, mission.House(House));
		}
	}

	[Desc("The trigger's house and another are allies from now on, both ways, and see what the other sees.")]
	public sealed class MakeAllyAction : OwnHouseAction
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.House)]
		[Desc("The other house.")]
		public readonly string House = null;

		protected override void Act(Player house, MissionTriggers mission)
		{
			mission.Houses.MakeAllies(house, mission.House(House));
		}
	}

	[Desc("The house builds by itself from now on.")]
	public sealed class ProductionBeginsAction : OfHouseAction
	{
		protected override void Act(Player house, MissionTriggers mission)
		{
			mission.Houses.Of(house).Produces = true;
		}
	}

	[Desc("The house makes teams by itself from now on.")]
	public sealed class AITriggersBeginAction : OfHouseAction
	{
		protected override void Act(Player house, MissionTriggers mission)
		{
			mission.Houses.Of(house).MakesTeams = true;
		}
	}

	[Desc("The house makes no more teams by itself.")]
	public sealed class AITriggersStopAction : OfHouseAction
	{
		protected override void Act(Player house, MissionTriggers mission)
		{
			mission.Houses.Of(house).MakesTeams = false;
		}
	}

	/// <summary>An action that destroys some of a house's forces.</summary>
	public abstract class DestroyForcesAction : OfHouseAction
	{
		protected abstract MissionForces Forces { get; }

		protected override void Act(Player house, MissionTriggers mission)
		{
			// What is aboard a transport or in a building shares that one's fate, and so lives on if that isn't destroyed.
			foreach (var force in mission.Houses.Forces(house, Forces).ToArray())
				if (force.Actor.IsInWorld)
					force.Trait.Destroy();
		}
	}

	[Desc("Destroys everything that the house has.")]
	public sealed class DestroyAllOfAction : DestroyForcesAction
	{
		protected override MissionForces Forces => MissionForces.All;
	}

	[Desc("Destroys the house's buildings.")]
	public sealed class DestroyBuildingsOfAction : DestroyForcesAction
	{
		protected override MissionForces Forces => MissionForces.Buildings;
	}

	[Desc("Destroys the house's infantry and vehicles.")]
	public sealed class DestroyLandUnitsOfAction : DestroyForcesAction
	{
		protected override MissionForces Forces => MissionForces.Infantry | MissionForces.Vehicles;
	}

	[Desc("Destroys the house's ships.")]
	public sealed class DestroyNavalUnitsOfAction : DestroyForcesAction
	{
		protected override MissionForces Forces => MissionForces.Ships;
	}

	[Desc("The trigger's house gets a building at once.")]
	public sealed class CreateBuildingAction : OwnHouseAction
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Building)]
		[Desc("The building's type.")]
		public readonly string Type = null;

		[FieldLoader.Require]
		[MissionReference(MissionPart.Waypoint)]
		[Desc("Where it stands.")]
		public readonly int Waypoint = 0;

		protected override void Act(Player house, MissionTriggers mission)
		{
			mission.Houses.Of(house).Buildings.PutUp(Type, mission.Waypoint(Waypoint));
		}
	}

	[Desc("Each building that the map gave the house is whole again, or stands again if it is gone.")]
	public sealed class RestoreStartingBuildingsOfAction : OfHouseAction
	{
		protected override void Act(Player house, MissionTriggers mission)
		{
			mission.Houses.Of(house).Buildings.Restore();
		}
	}

	[Desc("The base of the trigger's house counts as being around a waypoint.")]
	public sealed class SetBaseCenterAction : OwnHouseAction
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Waypoint)]
		[Desc("The waypoint.")]
		public readonly int Waypoint = 0;

		protected override void Act(Player house, MissionTriggers mission)
		{
			mission.Houses.Of(house).BaseCenter = mission.Waypoint(Waypoint);
		}
	}

	[Desc("The trigger's house aims its superweapons at a waypoint.")]
	public sealed class SetPreferredTargetAction : OwnHouseAction
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Waypoint)]
		[Desc("The waypoint.")]
		public readonly int Waypoint = 0;

		protected override void Act(Player house, MissionTriggers mission)
		{
			mission.Houses.Of(house).PreferredTarget = mission.Waypoint(Waypoint);
		}
	}

	[Desc("The trigger's house picks the targets of its superweapons itself again.")]
	public sealed class ClearPreferredTargetAction : OwnHouseAction
	{
		protected override void Act(Player house, MissionTriggers mission)
		{
			mission.Houses.Of(house).PreferredTarget = null;
		}
	}

	[Desc("The trigger's house aims its superweapons at the dearest thing of a kind that the enemy has.")]
	public sealed class PreferTargetAction : OwnHouseAction
	{
		[FieldLoader.Require]
		[Desc("The kind of thing; None has them aim at the dearest building.")]
		public readonly AttackTarget Target = AttackTarget.None;

		protected override void Act(Player house, MissionTriggers mission)
		{
			mission.Houses.Of(house).PreferredKind = Target;
		}
	}

	[Desc("Sets how far a superweapon of the trigger's house is charged.")]
	public sealed class SetSuperweaponChargeAction : OwnHouseAction
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Superweapon)]
		[Desc("The superweapon.")]
		public readonly string Power = null;

		[FieldLoader.Require]
		[Desc("How far, of a hundred.")]
		public readonly int Percent = 0;

		protected override void Act(Player house, MissionTriggers mission)
		{
			mission.Houses.Of(house).Superweapons.SetCharge(Power, Percent);
		}
	}

	[Desc("Sets how long a superweapon of the trigger's house takes to charge.")]
	public sealed class SetSuperweaponRechargeAction : OwnHouseAction
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Superweapon)]
		[Desc("The superweapon.")]
		public readonly string Power = null;

		[FieldLoader.Require]
		[Desc("How many ticks.")]
		public readonly int Ticks = 0;

		protected override void Act(Player house, MissionTriggers mission)
		{
			mission.Houses.Of(house).Superweapons.SetRecharge(Power, Ticks);
		}
	}

	[Desc("Every house whose own level is as high can build a type from now on, and no other can.")]
	public sealed class SetTechLevelOfAction : MissionAction
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.TechLevel)]
		[Desc("The type.")]
		public readonly string Type = null;

		[Desc("Its level. Below 0 nobody can build it.")]
		public readonly int Level = 0;

		public override void Run(MissionTrigger trigger)
		{
			foreach (var player in trigger.Mission.World.Players)
				player.PlayerActor.Trait<MissionTechLevels>().Set(Type, Level);
		}
	}

	[Desc("Those of the house's infantry cheer who have nothing to do.")]
	public sealed class CheerAction : OfHouseAction
	{
		protected override void Act(Player house, MissionTriggers mission)
		{
			mission.Houses.Cheer(house);
		}
	}

	[Desc("The house's units that go by ground or water stand at a waypoint at once.")]
	public sealed class TeleportAllAction : OwnHouseAction
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Waypoint)]
		[Desc("Where they stand then.")]
		public readonly int Waypoint = 0;

		protected override void Act(Player house, MissionTriggers mission)
		{
			var cell = mission.Waypoint(Waypoint);
			foreach (var force in mission.Houses.Forces(house, MissionForces.Units).Where(f => GoesAlong(f.Actor)))
				mission.Teams.Teleports.Send(force.Actor, cell);
		}

		/// <summary>
		/// Whether a unit is one that goes. A helicopter may count as a vehicle, so what matters is how a unit moves. A slave
		/// goes if its miner does, and a transport that is leaving the map has done its part.
		/// </summary>
		static bool GoesAlong(Actor unit)
		{
			var slave = unit.TraitOrDefault<SlaveChild>();
			return unit.Info.HasTraitInfo<MobileInfo>() && !unit.IsBusyWith<LeaveMap>()
				&& (slave?.Miner == null || GoesAlong(slave.Parent));
		}
	}
}
