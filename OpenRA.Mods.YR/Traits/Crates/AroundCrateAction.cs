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

using System.Linq;
using OpenRA.Mods.Common;
using OpenRA.Mods.Common.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Base for the crates of the missions, whose gift goes to all who stand around them on the ground, whoever they",
		"belong to, as in the original. The engine's crates give only to the house of the one who takes them.")]
	public class AroundCrateActionInfo : CrateActionInfo
	{
		[FieldLoader.Require]
		[Desc("How far from the crate one still gets it.")]
		public readonly WDist Range = WDist.Zero;
	}

	public abstract class AroundCrateAction : CrateAction
	{
		protected readonly Actor Self;
		readonly AroundCrateActionInfo info;

		protected AroundCrateAction(Actor self, AroundCrateActionInfo info)
			: base(self, info)
		{
			Self = self;
			this.info = info;
		}

		public override void Activate(Actor collector)
		{
			// The one who takes the crate gets it even where a soldier's place in its cell leaves it outside of a small range.
			if (collector.IsInWorld && !collector.IsDead)
				Give(collector);

			var around = Self.World.FindActorsInCircle(Self.CenterPosition, info.Range)
				.Where(a => a != Self && a != collector && a.IsInWorld && !a.IsDead && a.IsAtGroundLevel());

			foreach (var a in around)
				Give(a);

			base.Activate(collector);
		}

		protected abstract void Give(Actor actor);
	}

	[Desc("Grants a condition for good to everyone around the crate.")]
	public class GrantConditionAroundCrateActionInfo : AroundCrateActionInfo
	{
		[FieldLoader.Require]
		[Desc("The condition to apply. Must be included in the target actor's ExternalConditions list.")]
		public readonly string Condition = null;

		public override object Create(ActorInitializer init) { return new GrantConditionAroundCrateAction(init.Self, this); }
	}

	// Unlike the engine's crate, this one doesn't ask whether its taker can have the condition: a mission's crate holds
	// nothing else to give instead, and the others around it get the gift all the same.
	public class GrantConditionAroundCrateAction : AroundCrateAction
	{
		readonly GrantConditionAroundCrateActionInfo info;

		public GrantConditionAroundCrateAction(Actor self, GrantConditionAroundCrateActionInfo info)
			: base(self, info)
		{
			this.info = info;
		}

		protected override void Give(Actor actor)
		{
			var external = actor.TraitsImplementing<ExternalCondition>()
				.FirstOrDefault(t => t.Info.Condition == info.Condition && t.CanGrantCondition(Self));
			external?.GrantCondition(actor, Self);
		}
	}

	[Desc("Gives experience levels to everyone around the crate.")]
	public class LevelUpAroundCrateActionInfo : AroundCrateActionInfo
	{
		[Desc("Number of experience levels to give.")]
		public readonly int Levels = 1;

		public override object Create(ActorInitializer init) { return new LevelUpAroundCrateAction(init.Self, this); }
	}

	public class LevelUpAroundCrateAction : AroundCrateAction
	{
		readonly LevelUpAroundCrateActionInfo info;

		public LevelUpAroundCrateAction(Actor self, LevelUpAroundCrateActionInfo info)
			: base(self, info)
		{
			this.info = info;
		}

		protected override void Give(Actor actor)
		{
			var ge = actor.TraitOrDefault<GainsExperience>();
			if (ge != null && ge.CanGainLevel)
				actor.World.AddFrameEndTask(w =>
				{
					if (!actor.IsDead)
						ge.GiveLevels(info.Levels);
				});
		}
	}
}
