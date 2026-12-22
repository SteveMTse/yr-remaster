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
using System.Collections.Generic;
using OpenRA.Effects;
using OpenRA.Graphics;
using OpenRA.Mods.Common;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.RA2.Traits;
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Effects
{
	/// <summary>
	/// The psychic dominator at work (D-059). It plays the first effect at the target, blasts the target with the power's
	/// weapon at the fire tick, and on the next tick, once the units the blast killed are gone, takes every unit it may and
	/// starts the second effect. It removes itself once both effects have ended.
	/// </summary>
	public sealed class PsychicDominatorEffect : IEffect
	{
		// Animation.Tick advances a sequence by this many of its Tick units each world tick.
		const int SequenceTimePerWorldTick = 40;

		readonly Player owner;
		readonly PsychicDominatorPowerInfo info;
		readonly WPos target;
		readonly Animation first;
		readonly Animation second;
		readonly int fireTick;

		int ticks;
		bool firstEnded;
		bool secondStarted;
		bool secondEnded;

		public PsychicDominatorEffect(Player owner, PsychicDominatorPowerInfo info, World world, WPos target)
		{
			this.owner = owner;
			this.info = info;
			this.target = target;

			first = new Animation(world, info.EffectImage);
			first.PlayThen(info.FirstEffectSequence, () => firstEnded = true);
			second = new Animation(world, info.EffectImage);

			var sequence = first.GetSequence(info.FirstEffectSequence);
			fireTick = PsychicDominatorPower.FireTick(PlayTicks(sequence.Length, sequence.Tick), info.FirePercentage);
		}

		/// <summary>
		/// The world ticks that an animation of <paramref name="sequenceLength"/> frames, each <paramref name="sequenceTick"/>
		/// long, takes to play once. An animation moves on by 40 of its sequence's tick units each world tick and ends on the
		/// world tick that brings it to its frames' total, so this is their product divided by 40, rounded up, computed
		/// without overflow for any two ints whose result is one.
		/// </summary>
		/// <exception cref="ArgumentOutOfRangeException">Either argument is negative.</exception>
		public static int PlayTicks(int sequenceLength, int sequenceTick)
		{
			if (sequenceLength < 0)
				throw new ArgumentOutOfRangeException(nameof(sequenceLength), sequenceLength, "A sequence has no frames or more.");

			if (sequenceTick < 0)
				throw new ArgumentOutOfRangeException(nameof(sequenceTick), sequenceTick, "A frame lasts no time or more.");

			return (int)(((long)sequenceLength * sequenceTick + SequenceTimePerWorldTick - 1) / SequenceTimePerWorldTick);
		}

		/// <summary>
		/// Ticks the effects that are playing, blasts at the fire tick, takes the units and starts the second effect on the
		/// tick after it, and removes the effect at the frame's end once both effects have ended. The ticks are counted
		/// after the effects have moved on, so that the blast at the whole effect's share fires on the tick it ends.
		/// </summary>
		public void Tick(World world)
		{
			if (!firstEnded)
				first.Tick();

			if (secondStarted && !secondEnded)
				second.Tick();

			ticks++;
			if (ticks == fireTick)
				Blast();
			else if (ticks == fireTick + 1)
			{
				Take(world);
				second.PlayThen(info.SecondEffectSequence, () => secondEnded = true);
				secondStarted = true;
			}

			if (firstEnded && secondEnded)
				world.AddFrameEndTask(w => w.Remove(this));
		}

		/// <summary>Detonates the power's weapon at the target, as the power's owner.</summary>
		void Blast()
		{
			info.WeaponInfo.Impact(Target.FromPos(target), owner.PlayerActor);
		}

		/// <summary>
		/// Gives every unit within the capture range of the target that <see cref="CanTake"/> allows to the power's owner, and
		/// grants it the taken condition if the power names one.
		/// </summary>
		void Take(World world)
		{
			foreach (var actor in world.FindActorsInCircle(target, info.CaptureRange))
			{
				if (!CanTake(actor, owner))
					continue;

				// Unlinked at once, the unit is no longer its master's, so a master that frees its units later in the tick,
				// as one the power takes too does when its owner changes, passes over it. A unit on the owner's side is the
				// owner's already, or becomes it at the frame's end, and only loses its link. Any other is given to the
				// owner after the change of control under way, if one is, since both change its owner at the frame's end.
				var mindControllable = actor.Trait<MindControllable>();
				var side = Side(actor, mindControllable);
				mindControllable.UnlinkMaster(actor, mindControllable.Master);

				// Whoever still has the unit loses it, even if a controller of the owner's was about to take it.
				if (actor.Owner != owner)
					actor.TraitOrDefault<MissionActor>()?.BeTaken(actor.Owner, owner.PlayerActor);

				if (side != owner)
				{
					// What the unit was doing for its former owner ends, as it does under a controller: a repair at that
					// owner's depot would go on, and that owner would go on paying for it.
					actor.StopActing();
					actor.ChangeOwner(owner);
				}

				if (string.IsNullOrEmpty(info.TakenCondition))
					continue;

				foreach (var external in actor.TraitsImplementing<ExternalCondition>())
				{
					if (external.Info.Condition == info.TakenCondition && external.CanGrantCondition(this))
					{
						external.GrantCondition(actor, this);
						break;
					}
				}
			}
		}

		/// <summary>
		/// Whether the power may take <paramref name="actor"/> for <paramref name="owner"/>: it is alive, isn't a building,
		/// is on the ground, the water or a high bridge, has a MindControllable that isn't disabled or paused, and either is on
		/// the side of a player <paramref name="owner"/> isn't allied with or is on <paramref name="owner"/>'s only while
		/// one of its controllers holds it. An ally's unit is left alone, held or not.
		/// </summary>
		static bool CanTake(Actor actor, Player owner)
		{
			if (actor.IsDead || actor.Info.HasTraitInfo<BuildingInfo>() || !actor.IsAtGroundLevel())
				return false;

			var mindControllable = actor.TraitOrDefault<MindControllable>();
			if (mindControllable == null || mindControllable.IsTraitDisabled || mindControllable.IsTraitPaused)
				return false;

			var side = Side(actor, mindControllable);
			if (side == owner)
				return mindControllable.Master != null;

			return owner.RelationshipWith(side) != PlayerRelationship.Ally;
		}

		/// <summary>
		/// The player whose side <paramref name="actor"/> is on: the owner that a change of control under way gives it, if one
		/// is, or else its own. A controller's take or release changes the unit's owner only at the frame's end, so on the
		/// tick of the change its owner is still the one it had.
		/// </summary>
		static Player Side(Actor actor, MindControllable mindControllable)
		{
			return mindControllable.PendingOwner ?? actor.Owner;
		}

		public IEnumerable<IRenderable> Render(WorldRenderer wr)
		{
			var palette = wr.Palette(info.EffectPalette);
			if (!firstEnded)
				foreach (var renderable in first.Render(target, palette))
					yield return renderable;

			if (secondStarted && !secondEnded)
				foreach (var renderable in second.Render(target, palette))
					yield return renderable;
		}
	}
}
