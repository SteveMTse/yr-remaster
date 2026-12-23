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

using OpenRA.GameRules;
using OpenRA.Mods.Common.Warheads;
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Warheads
{
	[Desc("Leaves radiation in the cell it lands in, if that is on the map, as the original's weapons with a RadLevel do:",
		"the world's RadiationLayer adds it to a site of the same Spread there, or makes one (docs/design/radiation.md).")]
	public class CreateRadiationWarhead : Warhead, IRulesetLoaded<WeaponInfo>
	{
		[Desc("How much radiation it leaves: at least 1.")]
		public readonly int Level = 1;

		[Desc("How many whole cells the radiation reaches, falling off evenly to nothing there: from 1 to the layer's most.")]
		public readonly int Spread = 1;

		void IRulesetLoaded<WeaponInfo>.RulesetLoaded(Ruleset rules, WeaponInfo info)
		{
			if (Level < 1)
				throw new YamlException($"{nameof(CreateRadiationWarhead)}: Level must be at least 1, but was {Level}.");

			if (Spread < 1 || Spread > RadiationLayerInfo.MaxSpread)
				throw new YamlException($"{nameof(CreateRadiationWarhead)}: Spread must be from 1 to "
					+ $"{RadiationLayerInfo.MaxSpread}, but was {Spread}.");

			if (!rules.Actors[SystemActors.World].HasTraitInfo<RadiationLayerInfo>())
				throw new YamlException($"{nameof(CreateRadiationWarhead)} needs a RadiationLayer on the world.");
		}

		public override void DoImpact(in Target target, WarheadArgs args)
		{
			if (target.Type == TargetType.Invalid)
				return;

			var world = args.SourceActor.World;
			world.WorldActor.Trait<RadiationLayer>().Irradiate(world.Map.CellContaining(target.CenterPosition), Spread, Level);
		}
	}
}
