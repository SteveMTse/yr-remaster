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
using OpenRA.Mods.Common.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Plays a sound to the owner as the unit reaches a rank, as the original has one sound for each rank",
		"(docs/design/original-mechanics.md). Requires the rank's condition. A unit promoted in a garrison or a transport is",
		"heard there. A rank the unit has before it first comes into the world, built by a factory a spy has entered or",
		"deployed into another actor, plays nothing.")]
	public class RankSoundInfo : ConditionalTraitInfo
	{
		[Desc("Sounds played at the unit to its owner as it reaches the rank, one picked at random.")]
		public readonly string[] Sounds = Array.Empty<string>();

		public override void RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			base.RulesetLoaded(rules, ai);

			// Enabled from the start, the trait would play only once, while the unit is still being made.
			if (RequiresCondition == null)
				throw new YamlException($"{ai.Name}: {nameof(RankSound)} needs the {nameof(RequiresCondition)} of its rank.");
		}

		public override object Create(ActorInitializer init) { return new RankSound(this); }
	}

	public class RankSound : ConditionalTrait<RankSoundInfo>, INotifyAddedToWorld, INotifyEnteredCargo
	{
		Passenger passenger;
		bool cameIntoWorld;

		public RankSound(RankSoundInfo info)
			: base(info) { }

		protected override void Created(Actor self)
		{
			passenger = self.TraitOrDefault<Passenger>();
			base.Created(self);
		}

		// Ranks given as the actor is made are granted before it is first added or loaded; a passenger leaves the world
		// and comes back, and is promoted in between. A mission's team may be made straight into its transport.
		void INotifyAddedToWorld.AddedToWorld(Actor self)
		{
			cameIntoWorld = true;
		}

		void INotifyEnteredCargo.OnEnteredCargo(Actor self, Actor cargo)
		{
			cameIntoWorld = true;
		}

		protected override void TraitEnabled(Actor self)
		{
			if (!cameIntoWorld || Info.Sounds.Length == 0)
				return;

			// A passenger's own position stays where it boarded.
			var at = self.IsInWorld ? self : passenger?.Transport ?? self;
			Game.Sound.Play(SoundType.World, Info.Sounds, self.World, at.CenterPosition, self.Owner);
		}
	}
}
