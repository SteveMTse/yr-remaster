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
using OpenRA.Mods.Common.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("A building that soldiers with the Garrisoner trait occupy (docs/design/civilian-garrisons.md). They go into",
		"their owner's, and into one of a player who takes no part in the fight, which the first of them takes for his",
		"owner. The last to leave gives it back to the player who had it empty. Its Cargo says how many fit in, and names",
		"no Types of its own, or passengers could board it as they board a transport.")]
	public class GarrisonableInfo : TraitInfo, IRulesetLoaded, Requires<CargoInfo>, Requires<BuildingInfo>
	{
		[FieldLoader.Require]
		[Desc("`Passenger.CargoType`s of the soldiers that may go in.")]
		public readonly HashSet<string> Types = new();

		[Desc("From this damage on, the building takes no one in until it is repaired.")]
		public readonly DamageState ClosesAt = DamageState.Critical;

		[Desc("Whether the building also turns its garrison out when it closes.")]
		public readonly bool EvictsWhenClosed = true;

		[NotificationReference("Speech")]
		[Desc("Speech notification to play to the owner of the first soldier who goes in.")]
		public readonly string GarrisonedNotification = null;

		[FluentReference(optional: true)]
		[Desc("Text notification to display to the owner of the first soldier who goes in.")]
		public readonly string GarrisonedTextNotification = null;

		[NotificationReference("Speech")]
		[Desc("Speech notification to play to the owner of the last soldier who leaves.")]
		public readonly string AbandonedNotification = null;

		[FluentReference(optional: true)]
		[Desc("Text notification to display to the owner of the last soldier who leaves.")]
		public readonly string AbandonedTextNotification = null;

		public override object Create(ActorInitializer init) { return new Garrisonable(this); }

		public void RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			if (ai.TraitInfo<CargoInfo>().Types.Count > 0)
				throw new YamlException($"{ai.Name}: Garrisonable needs a Cargo without Types, since it lets the soldiers in itself.");
		}
	}

	public class Garrisonable : INotifyCreated, INotifyPassengerExited, INotifyDamageStateChanged, INotifySold
	{
		readonly GarrisonableInfo info;
		Cargo cargo;

		public Garrisonable(GarrisonableInfo info)
		{
			this.info = info;
		}

		/// <summary>Who had the building before its garrison took it, or null when the garrison went into its own player's.</summary>
		public Player TakenFrom { get; private set; }

		void INotifyCreated.Created(Actor self)
		{
			cargo = self.Trait<Cargo>();
		}

		/// <summary>Whether the player's soldiers may go into a building of the owner's.</summary>
		public static bool IsOpenTo(Player owner, Player player)
		{
			return owner == player || owner.NonCombatant;
		}

		/// <summary>Whether the soldier may go in now, and the building has room for him.</summary>
		public bool CanTake(Actor self, Actor soldier)
		{
			return self.IsInWorld && !self.IsDead && self.GetDamageState() < info.ClosesAt
				&& IsOpenTo(self.Owner, soldier.Owner) && cargo.CanLoad(soldier);
		}

		/// <summary>
		/// Takes the soldier, who stands inside, out of the world and into the garrison, and the building for his owner.
		/// Does nothing when he may no longer go in. Must be called from a frame end task.
		/// </summary>
		public void TakeIn(Actor self, Actor soldier)
		{
			if (soldier.IsDead || !soldier.IsInWorld || !CanTake(self, soldier))
				return;

			// The building changes hands before the soldier is aboard. Afterwards it would give all its passengers to
			// their new owner, and a soldier under someone's control would lose his controller by that (MindControllable).
			if (self.Owner != soldier.Owner)
			{
				TakenFrom = self.Owner;
				self.ChangeOwnerSync(soldier.Owner);
			}

			if (cargo.IsEmpty())
				Announce(self, info.GarrisonedNotification, info.GarrisonedTextNotification);

			foreach (var notify in self.TraitsImplementing<INotifyLoadCargo>())
				notify.Loading(self);

			cargo.Load(self, soldier);
			self.World.Remove(soldier);
		}

		static void Announce(Actor self, string notification, string text)
		{
			Game.Sound.PlayNotification(self.World.Map.Rules, self.Owner, "Speech", notification, self.Owner.Faction.InternalName);
			TextNotificationsManager.AddTransientLine(self.Owner, text);
		}

		void INotifyPassengerExited.OnPassengerExited(Actor self, Actor passenger)
		{
			if (!cargo.IsEmpty())
				return;

			// Another soldier may still go in before the frame ends.
			self.World.AddFrameEndTask(_ =>
			{
				if (self.IsDead || !cargo.IsEmpty())
					return;

				Announce(self, info.AbandonedNotification, info.AbandonedTextNotification);
				if (TakenFrom == null)
					return;

				var owner = TakenFrom;
				TakenFrom = null;
				if (self.Owner != owner)
					self.ChangeOwnerSync(owner);
			});
		}

		void INotifyDamageStateChanged.DamageStateChanged(Actor self, AttackInfo e)
		{
			// One erased from the world by a temporal beam takes its garrison with it, which its Cargo sees to.
			if (!self.IsInWorld)
				return;

			// A destroyed building's Cargo would put all its passengers on one cell, or kill them, once this is over.
			if (e.DamageState == DamageState.Dead || (info.EvictsWhenClosed && e.DamageState >= info.ClosesAt))
				TurnOut(self, e.Attacker);
		}

		void INotifySold.Selling(Actor self)
		{
			TurnOut(self, self);
		}

		void INotifySold.Sold(Actor self) { }

		// Turns the whole garrison out.
		void TurnOut(Actor self, Actor attacker)
		{
			while (!cargo.IsEmpty())
				TurnOut(self, cargo.Peek(), attacker);
		}

		/// <summary>
		/// Puts the soldier out of the garrison onto a cell round the building, unhurt. When he finds no room there, he
		/// dies by the attacker's hand.
		/// </summary>
		public void TurnOut(Actor self, Actor soldier, Actor attacker)
		{
			cargo.Unload(self, soldier);

			// A destroyed building is no target any more, so its Cargo doesn't know the cells round it.
			var cells = Util.ExpandFootprint(self.OccupiesSpace.OccupiedCells().Select(occupied => occupied.Cell), true)
				.Shuffle(self.World.SharedRandom);

			self.World.AddFrameEndTask(world =>
			{
				if (soldier.Disposed)
					return;

				var positionable = soldier.Trait<IPositionable>();
				foreach (var cell in cells)
				{
					var subCell = positionable.GetAvailableSubCell(cell);
					if (subCell == SubCell.Invalid)
						continue;

					positionable.SetPosition(soldier, cell, subCell);
					world.Add(soldier);

					// Moves whoever stands there aside, as the engine does for one who leaves a wreck.
					soldier.Trait<Passenger>().OnEjectedFromKilledCargo(soldier);
					return;
				}

				soldier.Kill(attacker);
			});
		}
	}
}
