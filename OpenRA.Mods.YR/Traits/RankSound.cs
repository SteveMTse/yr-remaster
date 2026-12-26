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

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Plays a sound to the owner as the unit reaches a rank, as the original has one sound for each rank",
		"(docs/design/original-mechanics.md). Require the rank's condition. A rank the unit has as it comes into the world,",
		"built by a factory a spy has entered or deployed into another actor, plays nothing.")]
	public class RankSoundInfo : ConditionalTraitInfo
	{
		[Desc("Sounds played at the unit to its owner as it reaches the rank, one picked at random.")]
		public readonly string[] Sounds = Array.Empty<string>();

		public override object Create(ActorInitializer init) { return new RankSound(this); }
	}

	public class RankSound : ConditionalTrait<RankSoundInfo>
	{
		public RankSound(RankSoundInfo info)
			: base(info) { }

		protected override void TraitEnabled(Actor self)
		{
			// Ranks given as the actor is made are granted before it is added to the world.
			if (!self.IsInWorld || Info.Sounds.Length == 0)
				return;

			Game.Sound.Play(SoundType.World, Info.Sounds, self.World, self.CenterPosition, self.Owner);
		}
	}
}
