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
		public readonly HashSet<Posture> Unrecruited = new();

		[Desc("How much farther than it looks for enemies an actor that guards an area goes from its post.")]
		public readonly WDist Leash = WDist.FromCells(1);

		[Desc("The ticks between two looks at how far from its post the actor is.")]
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
		CPos post;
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

		/// <summary>Has the actor take up a posture where it stands.</summary>
		public void Take(Posture posture)
		{
			Posture = posture;
			post = self.Location;
			autoTarget?.SetStance(self, StanceFor(posture));
		}

		/// <summary>Has the actor take up the posture of its house's units that nobody orders about.</summary>
		public void TakeDefault()
		{
			Take(houses.Of(self.Owner).Info.GuardsArea ? Posture.AreaGuard : Posture.Guard);
		}

		void INotifyCreated.Created(Actor self)
		{
			autoTarget = self.TraitOrDefault<AutoTarget>();
			attacks = self.TraitsImplementing<AttackBase>().ToArray();
			member = self.Trait<MissionActor>();
			if (houses == null)
				return;

			if (given is Posture posture)
				Take(posture);
			else
				TakeDefault();
		}

		void INotifyOwnerChanged.OnOwnerChanged(Actor self, Player oldOwner, Player newOwner)
		{
			if (houses != null)
				TakeDefault();
		}

		void IResolveOrder.ResolveOrder(Actor self, Order order)
		{
			// A team orders its members about itself. Any other order is a person's, whose units only guard.
			if (houses == null || member.Team != null || Posture == Posture.Guard)
				return;

			if (order.OrderString == "SetUnitStance")
				Posture = Posture.Guard;
			else
				Take(Posture.Guard);
		}

		void INotifyIdle.TickIdle(Actor self)
		{
			if (Posture == Posture.Hunt)
				self.QueueActivity(new Hunt(self));
			else if (Posture == Posture.AreaGuard && member.Team == null && (self.Location - post).LengthSquared > HomeRange * HomeRange)
				self.QueueActivity(move.MoveTo(post, HomeRange));
		}

		void ITick.Tick(Actor self)
		{
			if (Posture != Posture.AreaGuard || --leashTicks > 0)
				return;

			leashTicks = info.LeashInterval;
			if (member.Team != null || self.IsIdle || !self.IsInWorld)
				return;

			var away = self.CenterPosition - self.World.Map.CenterOfCell(post);
			if (away.HorizontalLengthSquared > (GuardRange() + info.Leash).LengthSquared)
				self.QueueActivity(false, move.MoveTo(post, HomeRange));
		}

		bool IDisableEnemyAutoTarget.DisableEnemyAutoTarget(Actor self, Actor attacker)
		{
			return Posture == Posture.Harmless;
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
