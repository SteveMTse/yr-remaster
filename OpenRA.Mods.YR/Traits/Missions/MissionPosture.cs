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
using OpenRA.Activities;
using OpenRA.Mods.Common.Activities;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Missions;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("What the actor does in a mission while nobody orders it about. The map gives it its first posture, and its own",
		"orders or its team's script another; does nothing in a game without MissionTriggers.")]
	public class MissionPostureInfo : TraitInfo, Requires<IMoveInfo>, NotBefore<AutoTargetInfo>
	{
		[Desc("The postures out of which no team takes the actor.")]
		public readonly HashSet<Posture> Unrecruited = new() { Posture.Sticky };

		[Desc("How much farther than it looks for enemies an actor that guards an area follows one from its post.")]
		public readonly WDist Leash = WDist.FromCells(1);

		[Desc("The ticks between two looks at how far from its post the actor has followed an enemy.")]
		public readonly int LeashInterval = 25;

		public override object Create(ActorInitializer init) { return new MissionPosture(init, this); }
	}

	public class MissionPosture : INotifyCreated, INotifyIdle, INotifyOwnerChanged, IResolveOrder, ITick,
		IDisableEnemyAutoTarget, ISync
	{
		// Within so many cells of its post an actor has come home: others may stand on it.
		const int HomeRange = 2;

		readonly Actor self;
		readonly MissionPostureInfo info;
		readonly MissionHouses houses;
		readonly Posture? given;
		readonly IMove move;

		AutoTarget autoTarget;
		AttackBase[] attacks;
		MissionActor member;
		SlaveMinerParent slaveMiner;
		SlaveChild slave;

		// How a person told it to stand, which holds whenever no team has it.
		UnitStance? chosen;

		// Where it stands guard. A new actor has none before it has come to rest: it is made inside the door of its factory.
		CPos? post;

		Hunt hunt;
		int leashTicks;

		public MissionPosture(ActorInitializer init, MissionPostureInfo info)
		{
			self = init.Self;
			this.info = info;
			houses = self.World.WorldActor.TraitOrDefault<MissionHouses>();
			given = init.GetOrDefault<MissionUnitInit>()?.Posture;
			move = self.Trait<IMove>();
		}

		public Posture Posture { get; private set; }

		/// <summary>The posture as a number: the sync hash takes no enum.</summary>
		[Sync]
		public int PostureNumber => (int)Posture;

		/// <summary>Whether a team may take the actor out of its posture.</summary>
		public bool IsRecruited => !info.Unrecruited.Contains(Posture);

		// A slave goes wherever its miner sends it, unarmed, so it neither guards a place nor hunts before it is freed.
		bool IsEnslaved => slave?.Miner != null;

		/// <summary>Has the actor take up a posture where it stands.</summary>
		public void Take(Posture posture)
		{
			ChangeTo(posture);
			post = IsEnslaved ? null : self.Location;
			autoTarget?.SetStance(self, posture == Posture.Guard && chosen is UnitStance stance ? stance : StanceFor(posture));
		}

		/// <summary>Has the actor take up the posture of its house's units that nobody orders about.</summary>
		public void TakeDefault()
		{
			var house = houses.Of(self.Owner);
			Take(DefaultOf(house.IsHunting, house.Info.GuardsArea, chosen != null));
		}

		/// <summary>What a house's units do by themselves. Whom a person told how to stand doesn't leave its post.</summary>
		public static Posture DefaultOf(bool isHunting, bool guardsArea, bool isTold)
		{
			if (isHunting)
				return Posture.Hunt;

			return guardsArea && !isTold ? Posture.AreaGuard : Posture.Guard;
		}

		void INotifyCreated.Created(Actor self)
		{
			autoTarget = self.TraitOrDefault<AutoTarget>();
			attacks = self.TraitsImplementing<AttackBase>().ToArray();
			member = self.Trait<MissionActor>();
			slaveMiner = self.TraitOrDefault<SlaveMinerParent>();
			slave = self.TraitOrDefault<SlaveChild>();
			if (houses == null)
				return;

			if (given is Posture posture)
				Take(posture);
			else
				TakeDefault();

			post = null;
		}

		void INotifyOwnerChanged.OnOwnerChanged(Actor self, Player oldOwner, Player newOwner)
		{
			chosen = null;
			if (houses == null)
				return;

			// The engine has it stand as a unit of its new owner's does, also one whose whole team went over with it.
			if (member.Team != null)
				Take(Posture);
			else
				TakeDefault();
		}

		void IResolveOrder.ResolveOrder(Actor self, Order order)
		{
			// The computer's houses order their units about themselves, and so does a team. Any other order is a person's.
			if (houses == null || !houses.IsPersons(self.Owner) || houses.IsCommanding
				|| (member.Team != null && member.Team.IsCommanding))
				return;

			// How to stand is nothing to do, so that a team keeps its member.
			if (order.OrderString == "SetUnitStance")
			{
				chosen = (UnitStance)order.ExtraData;
				if (member.Team == null)
					ChangeTo(Posture.Guard);

				return;
			}

			// As in Red Alert's source, what a person has a unit do takes it out of its team.
			member.LeaveTeam();
			Take(Posture.Guard);
		}

		void INotifyIdle.TickIdle(Actor self)
		{
			// A slave miner stands idle among the slaves that it has let out, wherever it has gone for ore, so it guards where
			// it last stood idle: it follows an enemy no farther from there, and isn't called back to where it stood before.
			if (slaveMiner != null)
				post = self.Location;
			else if (!IsEnslaved)
				post ??= self.Location;

			if (Posture == Posture.Hunt && attacks.Length > 0 && !IsEnslaved)
			{
				TeamOrders.PackUp(self);
				hunt = new Hunt(self);
				self.QueueActivity(hunt);
			}
			else if (Posture == Posture.AreaGuard && member.Team == null && post is CPos home
				&& (self.Location - home).LengthSquared > HomeRange * HomeRange)
				self.QueueActivity(move.MoveTo(home, HomeRange));
		}

		void ITick.Tick(Actor self)
		{
			if (Posture != Posture.AreaGuard || --leashTicks > 0)
				return;

			// Only who follows an enemy is called back: a miner goes far from its post as well, and a new unit comes to it.
			leashTicks = info.LeashInterval;
			if (member.Team != null || !self.IsInWorld || post is not CPos home || !IsAttacking())
				return;

			var away = self.CenterPosition - self.World.Map.CenterOfCell(home);
			if (away.HorizontalLengthSquared > (GuardRange() + info.Leash).LengthSquared)
				self.QueueActivity(false, move.MoveTo(home, HomeRange));
		}

		bool IDisableEnemyAutoTarget.DisableEnemyAutoTarget(Actor self, Actor attacker)
		{
			return Posture == Posture.Harmless;
		}

		void ChangeTo(Posture posture)
		{
			// What the actor was told to do meanwhile stays. A hunt that was called off before it began is done, and to cancel
			// it once more would have the engine run it.
			if (hunt != null && hunt.State != ActivityState.Done)
				hunt.Cancel(self, true);

			hunt = null;
			Posture = posture;
		}

		// Every attack of the engine's, and no other activity, has to hear how the actor is to stand.
		bool IsAttacking()
		{
			return self.CurrentActivity != null
				&& self.CurrentActivity.ActivitiesImplementing<IActivityNotifyStanceChanged>().Any();
		}

		// As far as the actor looks for enemies by itself.
		WDist GuardRange()
		{
			if (autoTarget != null && autoTarget.Info.ScanRadius > 0)
				return WDist.FromCells(autoTarget.Info.ScanRadius);

			var range = WDist.Zero;
			foreach (var attack in attacks)
				if (!attack.IsTraitDisabled && attack.GetMaximumRange() > range)
					range = attack.GetMaximumRange();

			return range;
		}

		static UnitStance StanceFor(Posture posture)
		{
			return posture switch
			{
				Posture.AreaGuard or Posture.Hunt => UnitStance.AttackAnything,
				Posture.Sleep or Posture.Harmless => UnitStance.HoldFire,
				_ => UnitStance.Defend,
			};
		}
	}
}
