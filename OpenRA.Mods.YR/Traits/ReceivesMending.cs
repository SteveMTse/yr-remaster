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
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Mends the actor by itself, as often over as its owner's buildings with ProvidesMending of the same type say.")]
	public class ReceivesMendingInfo : ConditionalTraitInfo, Requires<IHealthInfo>
	{
		[FieldLoader.Require]
		[Desc("The type of the buildings that mend the actor.")]
		public readonly string Type = null;

		[Desc("Health that each share gives back at a time.")]
		public readonly int Amount = 1;

		[Desc("Ticks between one time and the next, the same ones for every actor.")]
		public readonly int Interval = 25;

		public override void RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			base.RulesetLoaded(rules, ai);

			if (Amount < 1)
				throw new YamlException($"{ai.Name}: {nameof(Amount)} must be at least 1, but was {Amount}.");

			if (Interval < 1)
				throw new YamlException($"{ai.Name}: {nameof(Interval)} must be at least 1, but was {Interval}.");
		}

		public override object Create(ActorInitializer init) { return new ReceivesMending(init.Self, this); }
	}

	public class ReceivesMending : ConditionalTrait<ReceivesMendingInfo>, ITick
	{
		readonly IHealth health;

		public ReceivesMending(Actor self, ReceivesMendingInfo info)
			: base(info)
		{
			health = self.Trait<IHealth>();
		}

		void ITick.Tick(Actor self)
		{
			// PERF: The buildings are few, but the actors many, so only a hurt one looks for them, and only when it is time.
			if (self.World.WorldTick % Info.Interval != 0 || IsTraitDisabled || health.IsDead || health.HP >= health.MaxHP)
				return;

			var shares = 0;
			foreach (var provider in self.World.ActorsWithTrait<ProvidesMending>())
				if (provider.Actor.IsInWorld && provider.Actor.Owner == self.Owner && provider.Trait.Info.Type == Info.Type)
					shares += provider.Trait.Info.Shares;

			if (shares > 0)
				self.InflictDamage(self, new Damage(-Info.Amount * shares));
		}
	}
}
