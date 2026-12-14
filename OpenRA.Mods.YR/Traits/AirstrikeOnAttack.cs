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
using OpenRA.Mods.Common;
using OpenRA.Mods.Common.Activities;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Activities;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Calls a team of planes at what its designator armaments fire at. A shot after the recharge sends the team in",
		"from the map's edge, as the engine's airstrike power does. The planes attack the target, as a forced attack",
		"would, until their ammunition is gone or the target is, then fly back out the way they came. If the designator",
		"could attack the target without force when it marked it, the planes attack it only while that is still so: an",
		"enemy's building that the caller's side captures before the team arrives is spared. The planes need an",
		"AttackAircraft, an AmmoPool and a Rearmable that names no building: an aircraft that can't rearm keeps circling",
		"its target with empty guns.")]
	public class AirstrikeOnAttackInfo : ConditionalTraitInfo
	{
		[ActorReference(typeof(AircraftInfo))]
		[FieldLoader.Require]
		[Desc("The plane the team is made of.")]
		public readonly string UnitType = null;

		[Desc("How many planes the team has.")]
		public readonly int SquadSize = 1;

		[Desc("The offset between the team's planes, as the engine's airstrike power takes it.")]
		public readonly WVec SquadOffset = new(-1536, 1536, 0);

		[Desc("Ticks after a team is called before the next can be. A team called by any of the actor's air strikes starts",
			"them all on its caller's recharge, so a unit with one per rank calls no second team on promotion.")]
		public readonly int RechargeTicks = 1500;

		[Desc("The armaments whose shots call a team.")]
		public readonly HashSet<string> ArmamentNames = new() { "secondary" };

		[Desc("How far beyond the map's edge the planes enter and leave.")]
		public readonly WDist Cordon = new(5120);

		[Desc("How many directions a team may come from, one picked at random each time.")]
		public readonly int QuantizedFacings = 32;

		public override void RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			base.RulesetLoaded(rules, ai);

			if (SquadSize < 1)
				throw new YamlException($"{nameof(SquadSize)} of {ai.Name} must be at least 1.");

			if (RechargeTicks < 0)
				throw new YamlException($"{nameof(RechargeTicks)} of {ai.Name} can't be negative.");

			if (QuantizedFacings < 1)
				throw new YamlException($"{nameof(QuantizedFacings)} of {ai.Name} must be at least 1.");

			// A misspelt name would leave the designator marking targets that no team ever comes for.
			ArmamentNamesCheck.Require(ai, ArmamentNames, nameof(ArmamentNames));

			if (!rules.Actors.TryGetValue(UnitType.ToLowerInvariant(), out var plane))
				throw new YamlException($"{ai.Name} calls {UnitType}, which isn't an actor.");

			if (!plane.HasTraitInfo<AttackAircraftInfo>())
				throw new YamlException($"{ai.Name} calls {UnitType}, which needs an AttackAircraft to attack the target.");

			if (!plane.HasTraitInfo<AmmoPoolInfo>())
				throw new YamlException($"{ai.Name} calls {UnitType}, which needs an AmmoPool: its planes leave once it is empty.");

			var rearmable = plane.TraitInfoOrDefault<RearmableInfo>();
			if (rearmable == null || rearmable.RearmActors.Count > 0)
				throw new YamlException($"{ai.Name} calls {UnitType}, which needs a Rearmable that names no building: its planes leave instead of rearming.");
		}

		public override object Create(ActorInitializer init) { return new AirstrikeOnAttack(this); }
	}

	public class AirstrikeOnAttack : ConditionalTrait<AirstrikeOnAttackInfo>, INotifyAttack, ITick
	{
		[Sync]
		int rechargeTicks;

		// Actor names are lowercase, as the rules load them.
		readonly string planeType;

		// The actor's air strikes, this one included. A unit has one per rank, and a team called at any rank starts
		// them all on its recharge: a promotion must not bring a second team early.
		AirstrikeOnAttack[] airstrikes;

		public AirstrikeOnAttack(AirstrikeOnAttackInfo info)
			: base(info)
		{
			planeType = info.UnitType.ToLowerInvariant();
		}

		protected override void Created(Actor self)
		{
			base.Created(self);
			airstrikes = self.TraitsImplementing<AirstrikeOnAttack>().ToArray();
		}

		void INotifyAttack.PreparingAttack(Actor self, in Target target, Armament a, Barrel barrel) { }

		void INotifyAttack.Attacking(Actor self, in Target target, Armament a, Barrel barrel)
		{
			if (IsTraitDisabled || rechargeTicks > 0 || target.Type == TargetType.Invalid || !Info.ArmamentNames.Contains(a.Info.Name))
				return;

			foreach (var airstrike in airstrikes)
				airstrike.rechargeTicks = Info.RechargeTicks;

			var owner = AirstrikeAttack.Owner(target);
			var atMark = owner != null ? self.Owner.RelationshipWith(owner) : PlayerRelationship.None;
			SendTeam(self, target, AirstrikeAttack.HeldRelationships(atMark, a.Info));
		}

		void ITick.Tick(Actor self)
		{
			if (rechargeTicks > 0)
				rechargeTicks--;
		}

		// The engine's AirstrikePower.SendAirstrike places its planes the same way; StrikeTeam holds that arithmetic.
		void SendTeam(Actor self, in Target target, PlayerRelationship heldRelationships)
		{
			var world = self.World;
			var facing = new WAngle(1024 * world.SharedRandom.Next(Info.QuantizedFacings) / Info.QuantizedFacings);
			var altitude = world.Map.Rules.Actors[planeType].TraitInfo<AircraftInfo>().CruiseAltitude;
			var heading = StrikeTeam.Heading(facing);
			var raisedTarget = target.CenterPosition + new WVec(0, 0, altitude.Length);
			var entry = StrikeTeam.Entry(raisedTarget, heading, world.Map.DistanceToEdge(raisedTarget, -heading) + Info.Cordon);

			// The team belongs to whoever called it, even if the caller dies or changes hands before it arrives.
			var owner = self.Owner;
			var slots = StrikeTeam.Slots(Info.SquadSize);
			var planes = new Actor[slots.Length];
			var entries = new WPos[slots.Length];
			for (var i = 0; i < slots.Length; i++)
			{
				entries[i] = entry + StrikeTeam.EntryOffset(slots[i], Info.SquadOffset, facing);
				planes[i] = world.CreateActor(false, planeType, new TypeDictionary
				{
					new CenterPositionInit(entries[i]),
					new OwnerInit(owner),
					new FacingInit(facing),
				});
			}

			// Each plane leaves by its own way in, so the team keeps its formation as it flies back off the map.
			var strikeTarget = target;
			world.AddFrameEndTask(w =>
			{
				for (var i = 0; i < planes.Length; i++)
				{
					var plane = planes[i];
					w.Add(plane);
					plane.QueueActivity(new AirstrikeAttack(strikeTarget, heldRelationships));
					plane.QueueActivity(new FlyOffMap(plane, Target.FromPos(entries[i])));
					plane.QueueActivity(new RemoveSelf());
				}
			});
		}
	}
}
