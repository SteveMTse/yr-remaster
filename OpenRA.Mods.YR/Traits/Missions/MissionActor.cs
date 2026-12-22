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
	[Desc("Makes the actor a part of a mission: it counts among its house's forces, and while it carries a tag, the tag's",
		"triggers are told what happens to it. Does nothing in a game without MissionTriggers.")]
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
		readonly MissionForces forces;
		readonly MissionTriggers mission;
		readonly bool wasPlaced;
		bool isCounted;

		public MissionActor(ActorInitializer init, MissionActorInfo info)
		{
			self = init.Self;
			forces = info.Force;
			if (forces == MissionForces.Buildings && self.Info.HasTraitInfo<ProductionInfo>())
				forces |= MissionForces.Factories;

			mission = self.World.WorldActor.TraitOrDefault<MissionTriggers>();
			wasPlaced = init.Contains<PlaceBuildingInit>(info);
		}

		/// <summary>The tag that the actor carries, or null.</summary>
		public MissionTag Tag { get; private set; }

		/// <summary>Whether a spy or an engineer ever got in.</summary>
		public bool WasInfiltrated { get; private set; }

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

		/// <summary>Tells the triggers of the actor's tag, if any, what <paramref name="source"/> did to it.</summary>
		public void Raise(Occurrence occurrence, Actor source, Player sourceOwner)
		{
			if (Hears(occurrence))
				mission.State.Raise(Tag, new MissionMoment(occurrence, self, source, sourceOwner));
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
			if (mission == null)
				return;

			isCounted = true;
			mission.Census.Add(self.Owner, forces, self.Info.Name);
			if (wasPlaced)
				mission.ReportBuilt(self);
		}

		void INotifyOwnerChanged.OnOwnerChanged(Actor self, Player oldOwner, Player newOwner)
		{
			if (!isCounted)
				return;

			mission.Census.Remove(oldOwner, forces, self.Info.Name);
			mission.Census.Add(newOwner, forces, self.Info.Name);
		}

		void INotifyDamage.Damaged(Actor self, AttackInfo e)
		{
			if (e.Damage.Value > 0)
				Raise(Occurrence.Attacked, e.Attacker, e.Attacker.Owner);
		}

		void INotifyKilled.Killed(Actor self, AttackInfo e)
		{
			if (!isCounted)
				return;

			if (e.Attacker.Owner != self.Owner)
				mission.Census.Lose(self.Owner, forces);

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
			Carry(null);
		}

		void INotifyCapture.OnCapture(
			Actor self, Actor captor, Player oldOwner, Player newOwner, BitSet<CaptureType> captureTypes)
		{
			WasInfiltrated = true;
			Raise(Occurrence.Entered, captor, newOwner);
		}

		void INotifyInfiltrated.Infiltrated(Actor self, Actor infiltrator, BitSet<TargetableType> types)
		{
			WasInfiltrated = true;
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
			if (Hears(Occurrence.Selected) && world.LocalPlayer == mission.Human)
				world.IssueOrder(new Order(MissionTriggers.SelectedOrder, world.WorldActor, Target.FromActor(self), false));
		}

		void INotifyTransform.BeforeTransform(Actor self) { }

		void INotifyTransform.OnTransform(Actor self) { }

		void INotifyTransform.AfterTransform(Actor toActor)
		{
			if (Tag != null)
				toActor.TraitOrDefault<MissionActor>()?.Carry(Tag);
		}

		bool Hears(Occurrence occurrence)
		{
			return Tag != null && (Tag.ListensTo & occurrence) != Occurrence.None;
		}

		// The tag keeps the actor among its carriers until its triggers have looked at the loss.
		void BeGone(Actor source, Player sourceOwner)
		{
			Uncount();
			if (Tag == null)
				return;

			mission.State.Raise(Tag, new MissionMoment(Occurrence.Destroyed, self, source, sourceOwner));
			Tag = null;
		}

		void Uncount()
		{
			if (!isCounted)
				return;

			isCounted = false;
			mission.Census.Remove(self.Owner, forces, self.Info.Name);
		}
	}
}
