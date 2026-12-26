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
		"gives one of the vehicles its rules allow (docs/design/original-mechanics.md). The engine's GiveUnitCrateAction",
		"gives every unit of its list. A crate where none of them has room, such as one at sea, is never drawn for this.")]
	public class GiveRandomUnitCrateActionInfo : CrateActionInfo
	{
		[ActorReference]
		[FieldLoader.Require]
		[Desc("The units the crate picks one from.")]
		public readonly string[] Units = Array.Empty<string>();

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
			if (collector.Owner.NonCombatant || Choices(collector.Location).Count == 0)
				return 0;

			return base.GetSelectionShares(collector);
		}

		public override void Activate(Actor collector)
		{
			collector.World.AddFrameEndTask(w =>
			{
				var choices = Choices(collector.Location);
				if (choices.Count == 0)
					return;

				var (unit, cell) = choices.Random(w.SharedRandom);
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

		/// <summary>Each unit that has room beside the cell, with a cell for it, in the order of the list.</summary>
		List<(string Unit, CPos Cell)> Choices(CPos near)
		{
			var pathFinder = self.World.WorldActor.TraitOrDefault<IPathFinder>();
			var choices = new List<(string, CPos)>();
			foreach (var unit in info.Units)
			{
				var cell = RoomBeside(near, unit, pathFinder);
				if (cell != null)
					choices.Add((unit, cell.Value));
			}

			return choices;
		}

		/// <summary>The first cell around the given one, itself included, that the unit may stand on and reach it from.
		/// Tanks stay out of the sea and ships off the land.</summary>
		CPos? RoomBeside(CPos near, string unit, IPathFinder pathFinder)
		{
			var actorInfo = self.World.Map.Rules.Actors[unit];
			var locomotor = pathFinder == null ? null : Locomotor(actorInfo.TraitInfoOrDefault<MobileInfo>()?.Locomotor);
			var positionable = actorInfo.TraitInfo<IPositionableInfo>();
			for (var i = -1; i <= 1; i++)
			{
				for (var j = -1; j <= 1; j++)
				{
					var cell = near + new CVec(i, j);
					if (positionable.CanEnterCell(self.World, self, cell) &&
						(locomotor == null || pathFinder.PathMightExistForLocomotorBlockedByImmovable(locomotor, cell, near)))
						return cell;
				}
			}

			return null;
		}

		Locomotor Locomotor(string name)
		{
			if (name == null)
				return null;

			foreach (var locomotor in self.World.WorldActor.TraitsImplementing<Locomotor>())
				if (locomotor.Info.Name == name)
					return locomotor;

			return null;
		}
	}
}
