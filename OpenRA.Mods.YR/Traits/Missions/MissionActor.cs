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

	public class MissionActor : INotifyCreated, INotifyDamage, INotifyKilled, INotifySold, INotifyActorDisposing,
		INotifyOwnerChanged, INotifyCapture, INotifyInfiltrated, INotifyPassengerEntered, INotifySelected, INotifyTransform,
		INotifyBurstComplete
	{
		readonly Actor self;
		readonly MissionTriggers mission;
		readonly bool wasPlaced;
		readonly int rank;
		int group;
		bool isRecruited;
		MissionPosture posture;
		IHealth health;
		bool isLeftToPerson;

		// Whether it was so when an enemy's mind control took it from the player, to whom it goes back in the end.
		bool wasLeftToPerson;
		bool wasInfiltrated;

		// Whose the census has it as, or null before it is counted and once it no longer is.
		Player countedFor;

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
			if (!self.IsInWorld || self.IsDead || !isRecruited || isLeftToPerson || posture == null || !posture.IsRecruited)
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

		/// <summary>
		/// Has the actor leave its team, if it is in one, and none take it any more: a person has ordered it about, or built
		/// it. That ends once it is another house's, but for one that an enemy's mind control takes and lets go again.
		/// </summary>
		public void LeaveToPerson()
		{
			LeaveTeam();
			isLeftToPerson = true;
		}

		/// <summary>
		/// Whether what the player has come to own is theirs to command and no team's: what they control the mind of is, and
		/// what is freed from another's control is again what it was. What a trigger gives them is not, though somebody else
		/// may still hold its mind.
		/// </summary>
		public static bool IsLeftToPerson(bool isMastered, bool isFreed, bool wasLeft)
		{
			return isMastered || (isFreed && wasLeft);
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

			BeGone(self, self.Owner);
			self.Dispose();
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

			if (rank > 0)
				self.TraitOrDefault<GainsExperience>()?.GiveLevels(rank, true);

			Count(self.Owner);
			if (wasPlaced)
				mission.ReportBuilt(self);
		}

		void INotifyOwnerChanged.OnOwnerChanged(Actor self, Player oldOwner, Player newOwner)
		{
			if (countedFor == null)
				return;

			// Soldiers who hold a house in the street don't make it a building of their side's, which has to fall with the
			// rest before the side has none left.
			Uncount();
			Count(self.TraitOrDefault<Garrisonable>()?.TakenFrom ?? newOwner);
			LeaveTeam();

			// Whom the player's own units take over from another is theirs to order about, but not whom a trigger gives them.
			// One that is freed, as by a controller of its own owner's, is what it was before.
			var control = self.TraitOrDefault<MindControllable>();
			var master = control?.Master;
			var isFreed = control?.PendingOwner != null;
			var isMastered = master?.Owner == newOwner;
			if (oldOwner == mission.Human)
				wasLeftToPerson = isLeftToPerson;

			isLeftToPerson = newOwner == mission.Human && IsLeftToPerson(isMastered, isFreed, wasLeftToPerson);

			// The actor's other traits have to hear of its new owner first.
			var team = master?.TraitOrDefault<MissionActor>()?.Team;
			if (team != null)
				self.World.AddFrameEndTask(_ => team.Teams.TakeOver(team, self));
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

		void INotifyBurstComplete.FiredBurst(Actor self, in Target target, Armament a)
		{
			Salvos++;
		}

		void INotifyTransform.BeforeTransform(Actor self) { }

		void INotifyTransform.OnTransform(Actor self) { }

		void INotifyTransform.AfterTransform(Actor toActor)
		{
			var successor = toActor.TraitOrDefault<MissionActor>();
			if (successor == null)
				return;

			successor.group = group;
			successor.isRecruited = isRecruited;
			successor.isLeftToPerson = isLeftToPerson;
			successor.wasLeftToPerson = wasLeftToPerson;
			successor.wasInfiltrated = wasInfiltrated;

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

			if (Tag != null && Tag == TagOf(Team) && Team.Owner != mission.Human)
				Carry(null);

			Team.Leave(self);
			Team = null;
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
