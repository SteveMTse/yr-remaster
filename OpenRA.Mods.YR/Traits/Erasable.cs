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
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Lets the beams of TemporalWarhead weapons hold the actor. While any beam holds it, it has the frozen condition. On",
		"each tick, every beam that holds it adds its rate, and once they have added up to ErasureFactor times its",
		"maximum health, it is killed by the firer of the beam that has held it longest, with damage modifiers ignored. Once",
		"no beam holds it, the sum goes back to zero, and it comes back unharmed. A beam holds it only while the beam's",
		"firer is alive, in the world and in the hands it fired from, and every beam lets go of it when it changes hands. No",
		"beam holds it while its owner's GodModeCheat is on, and every beam lets go of it when that is turned on.")]
	public class ErasableInfo : TraitInfo, Requires<IHealthInfo>, IRulesetLoaded
	{
		[FieldLoader.Require]
		[GrantedConditionReference]
		[Desc("The condition to grant while any beam holds the actor.")]
		public readonly string FrozenCondition = null;

		[Desc("How many times its maximum health the beams must add up to before the actor is erased.")]
		public readonly int ErasureFactor = 10;

		[Desc("The damage types of the kill that erases the actor.")]
		public readonly BitSet<DamageType> EraseDamageTypes = default;

		void IRulesetLoaded<ActorInfo>.RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			if (ErasureFactor < 1)
				throw new YamlException($"{ai.Name}: {nameof(ErasureFactor)} must be at least 1, but was {ErasureFactor}.");

			var required = (long)ErasureFactor * ai.TraitInfo<IHealthInfo>().MaxHP;
			if (required > int.MaxValue)
				throw new YamlException($"{ai.Name}: {nameof(ErasureFactor)} times the actor's maximum health must fit in an int, "
					+ $"but was {required}.");
		}

		public override object Create(ActorInitializer init) { return new Erasable(init.Self, this); }
	}

	public class Erasable : ITick, ISync, INotifyCreated, INotifyOwnerChanged
	{
		// A beam's window bridges the gaps between its firer's hits, so a firer that stops firing, as one ordered to stop
		// or to move does, holds on until its window ends; one that dies, leaves the world or changes hands lets go at
		// once, as its target does when it changes hands (D-052), and one that died before its beam landed never holds.
		// A beam is its firer as a target, which is invalid after any of these, and a hit fired from new hands is a new
		// beam.
		static readonly Func<Target, bool> CanHold = firer => firer.Type == TargetType.Actor;

		public readonly ErasableInfo Info;
		readonly ErasureProgress<Target> progress;
		int frozenToken = Actor.InvalidConditionToken;
		GodModeCheat ownersGodMode;

		public Erasable(Actor self, ErasableInfo info)
		{
			Info = info;
			progress = new ErasureProgress<Target>(info.ErasureFactor * self.Info.TraitInfo<IHealthInfo>().MaxHP);
		}

		// God mode keeps weapons from harming the player's units, and this beam harms without damage, which the cheat's
		// damage modifier can't stop, so the actor asks its owner's cheat itself, as engine traits ask DeveloperMode (D-246).
		bool SparedByGodMode => ownersGodMode != null && ownersGodMode.Enabled;

		void INotifyCreated.Created(Actor self)
		{
			ownersGodMode = self.Owner.PlayerActor.TraitOrDefault<GodModeCheat>();
		}

		/// <summary>What the beams have added towards erasing the actor since it was last free.</summary>
		[Sync]
		public int Progress => progress.Progress;

		/// <summary>
		/// Holds <paramref name="self"/> with <paramref name="firer"/>'s beam, which adds <paramref name="erasePerTick"/>
		/// on each tick for the next <paramref name="window"/> ticks.
		/// </summary>
		public void Hold(Actor self, Actor firer, int erasePerTick, int window)
		{
			if (self.IsDead || SparedByGodMode)
				return;

			progress.Hold(Target.FromActor(firer), erasePerTick, self.World.WorldTick + window, CanHold);
			if (progress.IsHeld && frozenToken == Actor.InvalidConditionToken)
				frozenToken = self.GrantCondition(Info.FrozenCondition);
		}

		void INotifyOwnerChanged.OnOwnerChanged(Actor self, Player oldOwner, Player newOwner)
		{
			// A unit that changes hands goes free, as a shot fired at it before the change no longer hits it: a firer that
			// still aims at it starts again from nothing (D-052).
			ownersGodMode = newOwner.PlayerActor.TraitOrDefault<GodModeCheat>();
			progress.LetGo();
			Unfreeze(self);
		}

		void ITick.Tick(Actor self)
		{
			if (!progress.IsHeld || self.IsDead)
				return;

			// God mode turned on while a beam holds the actor frees it before the beam's window could erase it.
			if (SparedByGodMode)
			{
				progress.LetGo();
				Unfreeze(self);
				return;
			}

			var erased = progress.Tick(self.World.WorldTick, CanHold);
			if (!progress.IsHeld)
				Unfreeze(self);
			else if (erased)
				Erase(self, progress.LongestHolder.Actor);
		}

		// An empty FrozenCondition grants nothing, so there may be nothing to revoke.
		void Unfreeze(Actor self)
		{
			if (frozenToken != Actor.InvalidConditionToken)
				frozenToken = self.RevokeCondition(frozenToken);
		}

		void Erase(Actor self, Actor eraser)
		{
			// Killed out of the world, as the engine kills a transport's passengers, the actor leaves no husk,
			// explosion or debris: it is taken out of time, not destroyed (D-049).
			self.World.AddFrameEndTask(w =>
			{
				if (self.IsDead)
					return;

				if (self.IsInWorld)
					w.Remove(self);

				self.Kill(eraser, Info.EraseDamageTypes);
			});
		}
	}
}
