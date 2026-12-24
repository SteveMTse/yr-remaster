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
using OpenRA.Mods.RA2.Traits;
using OpenRA.Mods.YR.Activities;
using OpenRA.Mods.YR.Missions;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Makes the actor a part of a mission: it counts among its house's forces, may be taken into a team, and while it",
		"carries a tag, the tag's triggers are told what happens to it. Does nothing in a game without MissionTriggers.")]
	public class MissionActorInfo : TraitInfo, NotBefore<GainsExperienceInfo>
	{
		[FieldLoader.Require]
		[Desc("What the actor counts as: Infantry, Vehicles, Ships, Aircraft or Buildings, or None if it only carries a tag.")]
		public readonly MissionForces Force = MissionForces.None;

		public override object Create(ActorInitializer init) { return new MissionActor(init, this); }
	}

	public class MissionActor : INotifyCreated, INotifyDamage, INotifyKilled, INotifySold, INotifyRemovedFromWorld,
		INotifyActorDisposing, INotifyOwnerChanged, INotifyCapture, INotifyInfiltrated, INotifyPassengerEntered,
		INotifySelected, INotifyTransform, INotifyBurstComplete
	{
		readonly Actor self;
		readonly MissionTriggers mission;
		readonly bool wasPlaced;
		readonly int rank;
		int group;
		bool isRecruited;
		MissionPosture posture;
		IHealth health;
		Cargo cargo;

		// Who took it by mind control, as long as they hold it.
		Actor holder;

		// Whose the census has it as, or null before it is counted and once it no longer is.
		Player countedFor;

		// Made once a trigger asks whether the player has discovered the actor.
		ActorPlace place;

		// Of the condition that a trigger gave the building when it turned it off, which it keeps for good.
		int unpoweredToken = Actor.InvalidConditionToken;

		public MissionActor(ActorInitializer init, MissionActorInfo info)
		{
			self = init.Self;
			Forces = info.Force;
			if (Forces == MissionForces.Buildings && self.Info.HasTraitInfo<ProductionInfo>())
				Forces |= MissionForces.Factories;

			mission = self.World.WorldActor.TraitOrDefault<MissionTriggers>();
			wasPlaced = init.Contains<PlaceBuildingInit>(info);

			var unit = init.GetOrDefault<MissionUnitInit>();
			group = unit?.Group ?? MissionTeamInfo.NoGroup;
			isRecruited = unit?.IsRecruited ?? true;
			rank = unit?.Rank ?? 0;

			var building = init.GetOrDefault<MissionBuildingInit>();
			MayBeRepaired = building?.IsRepaired ?? true;
			MayBeSold = building?.IsSold ?? true;
		}

		/// <summary>What the actor counts as.</summary>
		public MissionForces Forces { get; }

		/// <summary>Whose the actor is.</summary>
		public Player Owner => self.Owner;

		/// <summary>Where the actor stands for the engine's shroud, for what the player discovers.</summary>
		public ActorPlace Place => place ??= new ActorPlace(self);

		/// <summary>Whether the computer may repair it, if it is a building of a house that the computer plays.</summary>
		public bool MayBeRepaired { get; }

		/// <summary>Whether the computer may sell it, if it is a building of a house that the computer plays.</summary>
		public bool MayBeSold { get; }

		/// <summary>How many salvos the actor has fired by now.</summary>
		public int Salvos { get; private set; }

		/// <summary>The tag that the actor carries, or null.</summary>
		public MissionTag Tag { get; private set; }

		/// <summary>The team that the actor is in, or null.</summary>
		public MissionTeam Team { get; private set; }

		// Whoever the actor carries changes sides with it, as the frame ends.
		IEnumerable<MissionActor> Aboard => cargo == null
			? Enumerable.Empty<MissionActor>()
			: cargo.Passengers.Select(p => p.TraitOrDefault<MissionActor>()).Where(p => p != null);

		/// <summary>
		/// Has the building stand without power from now on, however much its owner has, by giving it the condition that a
		/// building has without power. A unit, or a building that was turned off before, is left as it is.
		/// </summary>
		public void TurnOff(string unpoweredCondition)
		{
			if (Forces.HasFlag(MissionForces.Buildings) && unpoweredToken == Actor.InvalidConditionToken)
				unpoweredToken = self.GrantCondition(unpoweredCondition);
		}

		/// <summary>Gives the actor a tag in place of the one it carried, or none if <paramref name="tag"/> is null.</summary>
		public void Carry(MissionTag tag)
		{
			Tag?.Detach(self);
			Tag = tag;
			if (tag == null)
				return;

			tag.Attach(self);
			if (Hears(Occurrence.Discovered))
				mission.Discovery.Await(this);
		}

		/// <summary>Whether a team may take the actor.</summary>
		public bool CanJoin(MissionTeam team)
		{
			if (!self.IsInWorld || self.IsDead || !isRecruited || posture == null || !posture.IsRecruited)
				return false;

			if (Team != null && (!Team.Info.LetsMembersGo || Team.Info.Priority >= team.Info.Priority))
				return false;

			return team.Info.TakesAnyGroup || team.Info.Group == group;
		}

		/// <summary>
		/// Has the actor join a team as one of a type, or beside those that the team asks for if that is null, and leave the
		/// one that it was in.
		/// </summary>
		public void Join(MissionTeam team, string type)
		{
			PartFromTeam();
			TakeUpIn(team);
			team.Join(self, type);
		}

		/// <summary>Has the actor leave its team, if it is in one, and do what its house's units do by themselves.</summary>
		public void LeaveTeam()
		{
			if (Team == null)
				return;

			PartFromTeam();
			if (!self.IsDead)
				posture?.TakeDefault();
		}

		/// <summary>Has the actor leave its team and the map, and no other team take it on its way.</summary>
		public void LeaveMap()
		{
			PartFromTeam();
			posture?.Take(Posture.Sticky);
			self.QueueActivity(false, new LeaveMap(self));
		}

		/// <summary>Has the actor die, or be gone if it has no health to lose, as a lamp.</summary>
		public void Destroy()
		{
			if (health != null)
			{
				self.Kill(self, mission.Info.DeathTypes);
				return;
			}

			BeGone(Occurrence.Destroyed, self, self.Owner);
			self.Dispose();
		}

		/// <summary>Has the actor vanish, as a script has its team do. That is no loss, wherever the actor was going.</summary>
		public void Vanish()
		{
			Carry(null);
			self.Dispose();
		}

		/// <summary>
		/// Gives the actor to a house with whom it carries, as a trigger or a script does. Whoever controls the mind of one of
		/// them still does, and that one goes back to its first owner once they no longer do.
		/// </summary>
		public void GiveTo(Player house)
		{
			var control = self.TraitOrDefault<MindControllable>();
			if (control != null)
				control.ChangeOwner(self, house);
			else
				self.ChangeOwner(house);

			foreach (var passenger in Aboard)
				passenger.GiveTo(house);
		}

		/// <summary>
		/// Counts the actor as lost to <paramref name="from"/>, whose it was, as another side takes it, and whom it carries as
		/// lost to theirs. In the original an engineer or mind control has a trigger spring that waits for the loss, and what a
		/// trigger gives away doesn't. A house in the street that soldiers hold is lost to nobody: it still counts for whose it
		/// was before them, and goes back to that house once they are out.
		/// </summary>
		public void BeTaken(Player from, Actor by)
		{
			if (countedFor == null)
				return;

			if (HouseOf(from) == from)
			{
				mission.Census.Lose(from, Forces);
				if (Hears(Occurrence.Taken))
					mission.State.Raise(Tag, MomentOf(Occurrence.Taken, by, by.Owner, from));
			}

			foreach (var passenger in Aboard)
				if (passenger.self.Owner != by.Owner)
					passenger.BeTaken(passenger.self.Owner, by);
		}

		/// <summary>Tells the triggers of the actor's tag, if any, what <paramref name="source"/> did to it.</summary>
		public void Raise(Occurrence occurrence, Actor source, Player sourceOwner)
		{
			if (Hears(occurrence))
				mission.State.Raise(Tag, MomentOf(occurrence, source, sourceOwner, self.Owner));
		}

		/// <summary>
		/// Raises the actor's discovery once <paramref name="player"/> sees it where <paramref name="record"/> has the map
		/// explored, and returns whether there is nothing left to look out for.
		/// </summary>
		public bool TryDiscover(Player player, ExplorationRecord record)
		{
			if (self.Disposed)
				return true;

			if (!Place.IsSeenBy(player, record))
				return false;

			Raise(Occurrence.Discovered, null, player);
			return true;
		}

		void INotifyCreated.Created(Actor self)
		{
			posture = self.TraitOrDefault<MissionPosture>();
			health = self.TraitOrDefault<IHealth>();
			cargo = self.TraitOrDefault<Cargo>();
			if (mission == null)
				return;

			if (rank > 0)
				self.TraitOrDefault<GainsExperience>()?.GiveLevels(rank, true);

			Count(self.Owner);
			if (wasPlaced)
				mission.ReportBuilt(self);
		}

		void INotifyOwnerChanged.OnOwnerChanged(Actor self, Player oldOwner, Player newOwner)
		{
			// One that has just turned into something else is no longer there to be taken.
			if (countedFor == null || self.WillDispose)
				return;

			Uncount();
			Count(HouseOf(newOwner));

			// What a trigger or a script gives away stays under control, and isn't taken once more.
			var master = self.TraitOrDefault<MindControllable>()?.Master;
			var isTaken = master != null && master != holder && master.Owner == newOwner;
			if (isTaken || master == null)
				holder = master;

			if (isTaken)
			{
				// The controller's shot hit it while it was still its first owner's, and did it no harm (D-228).
				if (Hears(Occurrence.Controlled))
					mission.State.Raise(Tag, MomentOf(Occurrence.Controlled, master, master.Owner, oldOwner));

				BeTaken(oldOwner, master);
			}

			// One stays in a team that goes over to the new house as a whole.
			var left = Team != null && Team.Owner != newOwner ? Team : null;
			var joined = isTaken ? master.TraitOrDefault<MissionActor>()?.Team : null;
			if (left == null && joined == null)
				return;

			// The actor's other traits have to hear of its new owner first, and the team's tag of an engineer who took it.
			self.World.AddFrameEndTask(_ =>
			{
				if (left != null && left == Team)
					LeaveTeam();

				joined?.Teams.TakeOver(joined, self);
			});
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
			if (countedFor == null)
				return;

			if (e.Attacker.Owner != self.Owner)
				mission.Census.Lose(countedFor, Forces);

			BeGone(Occurrence.Destroyed, e.Attacker, e.Attacker.Owner);
		}

		void INotifySold.Selling(Actor self) { }

		void INotifySold.Sold(Actor self)
		{
			BeGone(Occurrence.Destroyed, null, null);
		}

		void INotifyRemovedFromWorld.RemovedFromWorld(Actor self)
		{
			// Nothing tells a unit that a building took it in for good. A passenger who vanishes with its transport is no
			// longer in the world.
			if (self.WillDispose && self.CurrentActivity is Enter)
				BeGone(Occurrence.UsedUp, null, null);
		}

		void INotifyActorDisposing.Disposing(Actor self)
		{
			// One that carries its tag until now was neither lost nor used up: it left the map, or a script took it away.
			Uncount();
			LeaveTeam();
			Carry(null);
		}

		void INotifyCapture.OnCapture(
			Actor self, Actor captor, Player oldOwner, Player newOwner, BitSet<CaptureType> captureTypes)
		{
			// As in Red Alert's source, what waits for somebody to come comes before what waits for the loss.
			Raise(Occurrence.Entered, captor, newOwner);
			BeTaken(oldOwner, captor);
		}

		void INotifyInfiltrated.Infiltrated(Actor self, Actor infiltrator, BitSet<TargetableType> types)
		{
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

		void INotifyBurstComplete.FiredBurst(Actor self, in Target target, Armament a)
		{
			Salvos++;
		}

		void INotifyTransform.BeforeTransform(Actor self) { }

		void INotifyTransform.OnTransform(Actor self) { }

		void INotifyTransform.AfterTransform(Actor toActor)
		{
			// A building that a unit deploys into is one that its house finished: a construction yard comes of nothing else.
			if (toActor.Info.HasTraitInfo<BuildingInfo>())
				mission?.ReportBuilt(toActor);

			var successor = toActor.TraitOrDefault<MissionActor>();
			if (successor == null)
				return;

			successor.group = group;
			successor.isRecruited = isRecruited;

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

		// As in Red Alert's source, a unit gives the tag of its team back as it leaves, unless a person plays the team's house.
		void PartFromTeam()
		{
			if (Team == null)
				return;

			if (Tag != null && Tag == Team.Tag && !mission.Houses.IsPersons(Team.Owner))
				Carry(null);

			Team.Leave(self);
			Team = null;
		}

		void TakeUpIn(MissionTeam team)
		{
			Team = team;
			if (team.Tag != null)
				Carry(team.Tag);

			posture?.Take(team.Info.IgnoresAttacks ? Posture.Guard : Posture.AreaGuard);
		}

		MissionMoment MomentOf(Occurrence occurrence, Actor source, Player sourceOwner, Player carrierOwner)
		{
			return new MissionMoment(occurrence, self, source, sourceOwner)
			{
				CarrierOwner = carrierOwner,
				CarrierHP = health?.HP ?? 0,
				CarrierMaxHP = health?.MaxHP ?? 0
			};
		}

		bool Hears(Occurrence occurrence)
		{
			return Tag != null && (Tag.ListensTo & occurrence) != Occurrence.None;
		}

		// The tag keeps the actor among its carriers until its triggers have looked at the loss.
		void BeGone(Occurrence how, Actor source, Player sourceOwner)
		{
			Uncount();
			Team?.Leave(self);
			Team = null;
			if (Tag == null)
				return;

			mission.State.Raise(Tag, MomentOf(how, source, sourceOwner, self.Owner));
			Tag = null;
		}

		// Soldiers who hold a house in the street don't make it a building of their side's, which would have to fall with the
		// rest before the side has none left, and which the side would lose with it.
		Player HouseOf(Player owner)
		{
			return self.TraitOrDefault<Garrisonable>()?.TakenFrom ?? owner;
		}

		void Count(Player owner)
		{
			countedFor = owner;
			mission.Census.Add(owner, Forces, self.Info.Name);
		}

		void Uncount()
		{
			if (countedFor == null)
				return;

			mission.Census.Remove(countedFor, Forces, self.Info.Name);
			countedFor = null;
		}
	}
}
