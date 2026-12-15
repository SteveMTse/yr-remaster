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
	[Desc("Turns its owner's units ordered into it into money for the owner, as docs/design/grinder.md describes. Pause it",
		"while the building can take no one in: units ordered in wait at its door until it is no longer paused.")]
	public class GrinderInfo : PausableConditionalTraitInfo, IRulesetLoaded
	{
		[FieldLoader.Require]
		[Desc("The percentage of its worth a human player is paid for a unit with no value of its own. A computer player is",
			"paid the whole.")]
		public readonly int RefundPercent = 0;

		[Desc("Sounds played at the grinder as a unit goes in, one picked at random.")]
		public readonly string[] Sounds = Array.Empty<string>();

		void IRulesetLoaded<ActorInfo>.RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			if (RefundPercent < 0)
				throw new YamlException($"{ai.Name}: {nameof(RefundPercent)} must be at least 0, but was {RefundPercent}.");
		}

		public override object Create(ActorInitializer init) { return new Grinder(this); }
	}

	public class Grinder : PausableConditionalTrait<GrinderInfo>, INotifySold, INotifyCashTransfer
	{
		bool selling;

		public Grinder(GrinderInfo info)
			: base(info) { }

		/// <summary>
		/// Whether the grinder takes <paramref name="unit"/> in: its owner's, unless the grinder is disabled or being sold.
		/// A paused grinder still takes it in, once it is no longer paused.
		/// </summary>
		public bool Accepts(Actor self, Actor unit)
		{
			return !IsTraitDisabled && !selling && unit.Owner == self.Owner;
		}

		void INotifySold.Selling(Actor self)
		{
			selling = true;
		}

		void INotifySold.Sold(Actor self) { }

		void INotifyCashTransfer.OnAcceptingCash(Actor self, Actor donor)
		{
			if (Info.Sounds.Length > 0)
				Game.Sound.Play(SoundType.World, Info.Sounds, self.World, self.CenterPosition);
		}

		void INotifyCashTransfer.OnDeliveringCash(Actor self, Actor acceptor) { }
	}
}
