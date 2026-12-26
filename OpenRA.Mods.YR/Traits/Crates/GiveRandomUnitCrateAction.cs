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
using OpenRA.Mods.Common.Traits;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Gives the finder one unit, picked at random among those with room beside the crate, as the original's crate",
		"gives one of the vehicles its rules allow. The engine's GiveUnitCrateAction gives every unit of its list. A crate",
		"where none of them has room, such as one at sea, is never drawn for this.")]
	public class GiveRandomUnitCrateActionInfo : CrateActionInfo
	{
		[ActorReference]
		[FieldLoader.Require]
		[Desc("The units the crate picks one from.")]
		public readonly string[] Units = Array.Empty<string>();

		public override void RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			base.RulesetLoaded(rules, ai);

			if (Units.Length == 0)
				throw new YamlException($"{ai.Name}: {nameof(GiveRandomUnitCrateAction)} names no {nameof(Units)} to give.");

			foreach (var unit in Units)
			{
				if (!rules.Actors.TryGetValue(unit, out var unitInfo))
					throw new YamlException($"{ai.Name}: {nameof(GiveRandomUnitCrateAction)} names {unit}, which is no actor.");

				if (unitInfo.TraitInfoOrDefault<IPositionableInfo>() == null)
					throw new YamlException($"{ai.Name}: {nameof(GiveRandomUnitCrateAction)} can't place {unit}, which has no position.");
			}
		}

		public override object Create(ActorInitializer init) { return new GiveRandomUnitCrateAction(init.Self, this); }
	}

	public class GiveRandomUnitCrateAction : CrateAction
	{
		readonly Actor self;
		readonly GiveRandomUnitCrateActionInfo info;

		public GiveRandomUnitCrateAction(Actor self, GiveRandomUnitCrateActionInfo info)
			: base(self, info)
		{
			this.self = self;
			this.info = info;
		}

		public override int GetSelectionShares(Actor collector)
		{
			if (collector.Owner.NonCombatant || UnitsWithRoom(collector.Location).Count == 0)
				return 0;

			return base.GetSelectionShares(collector);
		}

		public override void Activate(Actor collector)
		{
			collector.World.AddFrameEndTask(w =>
			{
				var near = collector.Location;
				var units = UnitsWithRoom(near);
				if (units.Count == 0)
					return;

				var unit = units.Random(w.SharedRandom);
				var cell = RoomBeside(near, unit).Random(w.SharedRandom);
				var actor = w.CreateActor(unit, new TypeDictionary
				{
					new LocationInit(cell),
					new OwnerInit(collector.Owner)
				});

				// The subcell, and crushing whatever stands there, as the engine's crate does.
				var positionable = (IPositionable)actor.OccupiesSpace;
				positionable.SetPosition(actor, cell, positionable.GetAvailableSubCell(cell, ignoreActor: actor));
			});

			base.Activate(collector);
		}

		/// <summary>The units of the list that have room beside the cell, in the list's order.</summary>
		List<string> UnitsWithRoom(CPos near)
		{
			var units = new List<string>();
			foreach (var unit in info.Units)
				if (RoomBeside(near, unit).Count > 0)
					units.Add(unit);

			return units;
		}

		/// <summary>The cells around the given one, itself included, that the unit may stand on and reach it from, as the
		/// engine's crate finds them: tanks stay out of the sea and ships off the land.</summary>
		List<CPos> RoomBeside(CPos near, string unit)
		{
			var actorInfo = self.World.Map.Rules.Actors[unit];
			var pathFinder = self.World.WorldActor.TraitOrDefault<IPathFinder>();
			var locomotorName = actorInfo.TraitInfoOrDefault<MobileInfo>()?.Locomotor;
			var locomotor = pathFinder == null || locomotorName == null ? null : LocomotorNamed(locomotorName);
			var positionable = actorInfo.TraitInfo<IPositionableInfo>();
			var cells = new List<CPos>();
			for (var i = -1; i <= 1; i++)
			{
				for (var j = -1; j <= 1; j++)
				{
					var cell = near + new CVec(i, j);
					if (positionable.CanEnterCell(self.World, self, cell) &&
						(locomotor == null || pathFinder.PathMightExistForLocomotorBlockedByImmovable(locomotor, cell, near)))
						cells.Add(cell);
				}
			}

			return cells;
		}

		Locomotor LocomotorNamed(string name)
		{
			foreach (var locomotor in self.World.WorldActor.TraitsImplementing<Locomotor>())
				if (locomotor.Info.Name == name)
					return locomotor;

			throw new InvalidOperationException($"No locomotor is named {name}.");
		}
	}
}
