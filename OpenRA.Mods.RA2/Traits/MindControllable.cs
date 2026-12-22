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

using System;
using System.Linq;
using OpenRA.Mods.Common.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.RA2.Traits
{
	[Desc("This actor can be mind controlled by other actors.")]
	public class MindControllableInfo : PausableConditionalTraitInfo
	{
		[Desc("Condition to grant while under mindcontrol.")]
		[GrantedConditionReference]
		public readonly string Condition = null;

		[Desc("The sound played when the mindcontrol is revoked.")]
		public readonly string[] RevokeControlSounds = Array.Empty<string>();

		[Desc("Map player to transfer this actor to if the owner lost the game.")]
		public readonly string FallbackOwner = "Creeps";

		public override object Create(ActorInitializer init) { return new MindControllable(this); }
	}

	public class MindControllable : PausableConditionalTrait<MindControllableInfo>, INotifyKilled, INotifyActorDisposing, INotifyOwnerChanged
	{
		readonly MindControllableInfo info;
		Player creatorOwner;

		// The changes under way that keep the unit's link. Each queues a change of owner, and after it a task that ends it. A
		// flag, cleared by the first of two such tasks in one tick, would let the second change of owner end the link.
		int controlChanges;

		int token = Actor.InvalidConditionToken;

		public Actor Master { get; private set; }

		/// <summary>
		/// The owner that a change under way gives the unit at the frame's end: its new controller's owner, the player it
		/// goes back to when freed, or whom it is given to under control. Null while no such change is under way.
		/// </summary>
		public Player PendingOwner { get; private set; }

		public MindControllable(MindControllableInfo info)
			: base(info)
		{
			this.info = info;
		}

		public void LinkMaster(Actor self, Actor master)
		{
			self.CancelActivity();

			// A unit freed earlier in the tick keeps its last holder's owner until the frame's end.
			if (Master == null)
				creatorOwner = PendingOwner ?? self.Owner;

			controlChanges++;

			PendingOwner = master.Owner;
			self.ChangeOwner(master.Owner);

			UnlinkMaster(self, Master);
			Master = master;

			if (token == Actor.InvalidConditionToken && !string.IsNullOrEmpty(Info.Condition))
				token = self.GrantCondition(Info.Condition);

			if (master.Owner == creatorOwner)
				UnlinkMaster(self, master);

			self.World.AddFrameEndTask(_ => EndControlChange());
		}

		public void UnlinkMaster(Actor self, Actor master)
		{
			if (master == null)
				return;

			self.World.AddFrameEndTask(_ =>
			{
				if (master.IsDead || master.Disposed)
					return;

				master.Trait<MindController>().UnlinkSlave(master, self);
			});

			Master = null;

			if (token != Actor.InvalidConditionToken)
				token = self.RevokeCondition(token);
		}

		public void RevokeMindControl(Actor self)
		{
			self.CancelActivity();

			controlChanges++;

			PendingOwner = creatorOwner.WinState == WinState.Lost
				? self.World.Players.First(p => p.InternalName == info.FallbackOwner)
				: creatorOwner;
			self.ChangeOwner(PendingOwner);

			UnlinkMaster(self, Master);

			if (info.RevokeControlSounds.Length != 0)
				Game.Sound.Play(SoundType.World, info.RevokeControlSounds.Random(self.World.SharedRandom), self.CenterPosition);

			self.World.AddFrameEndTask(_ => EndControlChange());
		}

		/// <summary>
		/// Has the unit change hands while its controller keeps hold of it, as when a mission's script gives it to somebody.
		/// Once freed, it goes back to whose it was before the control.
		/// </summary>
		public void ChangeOwner(Actor self, Player newOwner)
		{
			controlChanges++;

			PendingOwner = newOwner;
			self.ChangeOwner(newOwner);

			self.World.AddFrameEndTask(_ => EndControlChange());
		}

		void EndControlChange()
		{
			controlChanges--;
			if (controlChanges == 0)
				PendingOwner = null;
		}

		void INotifyKilled.Killed(Actor self, AttackInfo e)
		{
			UnlinkMaster(self, Master);
		}

		void INotifyActorDisposing.Disposing(Actor self)
		{
			UnlinkMaster(self, Master);
		}

		void INotifyOwnerChanged.OnOwnerChanged(Actor self, Player oldOwner, Player newOwner)
		{
			// A transport that changes hands gives its passengers the new owner, also those whom somebody gave them before.
			if (controlChanges == 0 && oldOwner != newOwner)
				UnlinkMaster(self, Master);
		}

		protected override void TraitDisabled(Actor self)
		{
			if (Master != null)
				RevokeMindControl(self);
		}
	}
}
