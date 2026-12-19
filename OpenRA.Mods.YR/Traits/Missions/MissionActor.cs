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

using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Missions;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Makes the actor a part of a mission: it counts among its house's forces, may be taken into a team, and while it",
		"carries a tag, the tag's triggers are told what happens to it. Does nothing in a game without MissionTriggers.")]
	public class MissionActorInfo : TraitInfo
	{
		[FieldLoader.Require]
		[Desc("What the actor counts as: Infantry, Vehicles, Ships, Aircraft or Buildings.")]
		public readonly MissionForces Force = MissionForces.None;

		public override object Create(ActorInitializer init) { return new MissionActor(init, this); }
	}

	public class MissionActor : INotifyCreated, INotifyDamage, INotifyKilled, INotifySold, INotifyActorDisposing,
		INotifyOwnerChanged, INotifyCapture, INotifyInfiltrated, INotifyPassengerEntered, INotifySelected, INotifyTransform
	{
		readonly Actor self;
		readonly MissionTriggers mission;
		readonly bool wasPlaced;
		readonly MissionUnitInit placed;
		MissionPosture posture;
		IHealth health;
		bool wasInfiltrated;
		bool isCounted;

		public MissionActor(ActorInitializer init, MissionActorInfo info)
		{
			self = init.Self;
			Forces = info.Force;
			if (Forces == MissionForces.Buildings && self.Info.HasTraitInfo<ProductionInfo>())
				Forces |= MissionForces.Factories;

			mission = self.World.WorldActor.TraitOrDefault<MissionTriggers>();
			wasPlaced = init.Contains<PlaceBuildingInit>(info);
			placed = init.GetOrDefault<MissionUnitInit>() ?? new MissionUnitInit();

			var building = init.GetOrDefault<MissionBuildingInit>() ?? new MissionBuildingInit();
			MayBeRepaired = building.IsRepaired;
			MayBeSold = building.IsSold;
		}

		/// <summary>What the actor counts as.</summary>
		public MissionForces Forces { get; }

		/// <summary>Whether the computer may repair it, if it is a building of a house that the computer plays.</summary>
		public bool MayBeRepaired { get; }

		/// <summary>Whether the computer may sell it, if it is a building of a house that the computer plays.</summary>
		public bool MayBeSold { get; }

		/// <summary>The tag that the actor carries, or null.</summary>
		public MissionTag Tag { get; private set; }

		/// <summary>The team that the actor is in, or null.</summary>
		public MissionTeam Team { get; private set; }

		/// <summary>Gives the actor a tag in place of the one it carried, or none if <paramref name="tag"/> is null.</summary>
		public void Carry(MissionTag tag)
		{
			Tag?.Detach(self);
			Tag = tag;
			if (tag == null)
				return;

			tag.Attach(self);
			if (Hears(Occurrence.Discovered))
				mission.AwaitDiscovery(this);
		}

		/// <summary>Whether a team may take the actor.</summary>
		public bool CanJoin(MissionTeam team)
		{
			if (!self.IsInWorld || self.IsDead || !placed.IsRecruited || posture == null || !posture.IsRecruited)
				return false;

			if (Team != null && (!Team.Info.LetsMembersGo || Team.Info.Priority >= team.Info.Priority))
				return false;

			return team.Info.TakesAnyGroup || team.Info.Group == placed.Group;
		}

		/// <summary>Has the actor join a team as one of a type, and leave the one that it was in.</summary>
		public void Join(MissionTeam team, string type)
		{
			Team?.Leave(self);
			TakeUpIn(team);
			team.Join(self, type);
		}

		/// <summary>Has the actor leave its team, with the team's tag, and do what its house's units do by themselves.</summary>
		public void LeaveTeam()
		{
			if (Team == null)
				return;

			// What a team brought the person playing keeps its tag, as in the original.
			if (Tag != null && Tag == TagOf(Team) && self.Owner != mission.Human)
				Carry(null);

			Team.Leave(self);
			Team = null;
			if (!self.IsDead)
				posture?.TakeDefault();
		}

		/// <summary>Tells the triggers of the actor's tag, if any, what <paramref name="source"/> did to it.</summary>
		public void Raise(Occurrence occurrence, Actor source, Player sourceOwner)
		{
			if (Hears(occurrence))
				mission.State.Raise(Tag, MomentOf(occurrence, source, sourceOwner));
		}

		/// <summary>
		/// Raises the actor's discovery once <paramref name="player"/> sees it, and returns whether there is nothing left to
		/// look out for.
		/// </summary>
		public bool TryDiscover(Player player)
		{
			if (self.Disposed)
				return true;

			if (!self.IsInWorld || !self.CanBeViewedByPlayer(player))
				return false;

			Raise(Occurrence.Discovered, null, player);
			return true;
		}

		void INotifyCreated.Created(Actor self)
		{
			posture = self.TraitOrDefault<MissionPosture>();
			health = self.TraitOrDefault<IHealth>();
			if (mission == null)
				return;

			isCounted = true;
			mission.Census.Add(self.Owner, Forces, self.Info.Name);
			if (wasPlaced)
				mission.ReportBuilt(self);
		}

		void INotifyOwnerChanged.OnOwnerChanged(Actor self, Player oldOwner, Player newOwner)
		{
			if (!isCounted)
				return;

			mission.Census.Remove(oldOwner, Forces, self.Info.Name);
			mission.Census.Add(newOwner, Forces, self.Info.Name);
			LeaveTeam();
		}

		void INotifyDamage.Damaged(Actor self, AttackInfo e)
		{
			if (e.Damage.Value <= 0)
				return;

			Raise(Occurrence.Attacked, e.Attacker, e.Attacker.Owner);
			if (Team != null && !self.Owner.IsAlliedWith(e.Attacker.Owner))
				Team.OnAttacked(self, e.Attacker);
		}

		void INotifyKilled.Killed(Actor self, AttackInfo e)
		{
			if (!isCounted)
				return;

			if (e.Attacker.Owner != self.Owner)
				mission.Census.Lose(self.Owner, Forces);

			BeGone(e.Attacker, e.Attacker.Owner);
		}

		void INotifySold.Selling(Actor self) { }

		void INotifySold.Sold(Actor self)
		{
			BeGone(null, null);
		}

		void INotifyActorDisposing.Disposing(Actor self)
		{
			// Unless it was killed or sold, it left without being destroyed: into a building, or off the map.
			Uncount();
			LeaveTeam();
			Carry(null);
		}

		void INotifyCapture.OnCapture(
			Actor self, Actor captor, Player oldOwner, Player newOwner, BitSet<CaptureType> captureTypes)
		{
			wasInfiltrated = true;
			Raise(Occurrence.Entered, captor, newOwner);
		}

		void INotifyInfiltrated.Infiltrated(Actor self, Actor infiltrator, BitSet<TargetableType> types)
		{
			wasInfiltrated = true;
			Raise(Occurrence.Entered, infiltrator, infiltrator.Owner);
			Raise(Occurrence.SpiedOn, infiltrator, infiltrator.Owner);
		}

		void INotifyPassengerEntered.OnPassengerEntered(Actor self, Actor passenger)
		{
			Raise(Occurrence.Entered, passenger, passenger.Owner);
		}

		void INotifySelected.Selected(Actor self)
		{
			var world = self.World;
			if (Hears(Occurrence.Selected) && !mission.IsLoading && world.LocalPlayer == mission.Human)
				world.IssueOrder(new Order(MissionTriggers.SelectedOrder, world.WorldActor, Target.FromActor(self), false));
		}

		void INotifyTransform.BeforeTransform(Actor self) { }

		void INotifyTransform.OnTransform(Actor self) { }

		void INotifyTransform.AfterTransform(Actor toActor)
		{
			var successor = toActor.TraitOrDefault<MissionActor>();
			if (successor == null)
				return;

			var (tag, team) = (Tag, Team);
			team?.Replace(self, toActor);
			Team = null;

			// The engine selects the successor of a selected unit only now, which is no doing of the player's.
			self.World.AddFrameEndTask(_ =>
			{
				if (tag != null)
					successor.Carry(tag);

				if (team != null)
					successor.TakeUpIn(team);
			});
		}

		void TakeUpIn(MissionTeam team)
		{
			Team = team;
			var tag = TagOf(team);
			if (tag != null)
				Carry(tag);

			posture?.Take(team.Info.IgnoresAttacks ? Posture.Guard : Posture.AreaGuard);
		}

		MissionTag TagOf(MissionTeam team)
		{
			return team.Info.Tag != null ? mission.State.Tag(team.Info.Tag) : null;
		}

		MissionMoment MomentOf(Occurrence occurrence, Actor source, Player sourceOwner)
		{
			return new MissionMoment(occurrence, self, source, sourceOwner)
			{
				CarrierOwner = self.Owner,
				CarrierHP = health?.HP ?? 0,
				CarrierMaxHP = health?.MaxHP ?? 0,
				WasInfiltrated = wasInfiltrated
			};
		}

		bool Hears(Occurrence occurrence)
		{
			return Tag != null && (Tag.ListensTo & occurrence) != Occurrence.None;
		}

		// The tag keeps the actor among its carriers until its triggers have looked at the loss.
		void BeGone(Actor source, Player sourceOwner)
		{
			Uncount();
			Team?.Leave(self);
			Team = null;
			if (Tag == null)
				return;

			mission.State.Raise(Tag, MomentOf(Occurrence.Destroyed, source, sourceOwner));
			Tag = null;
		}

		void Uncount()
		{
			if (!isCounted)
				return;

			isCounted = false;
			mission.Census.Remove(self.Owner, Forces, self.Info.Name);
		}
	}
}
