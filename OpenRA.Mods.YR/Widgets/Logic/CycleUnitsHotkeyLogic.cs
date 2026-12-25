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

using System.Collections.Generic;
using OpenRA.Graphics;
using OpenRA.Mods.Common.Lint;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.Common.Widgets.Logic;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets.Logic
{
	/// <summary>
	/// The original's next and previous unit: selects one of the player's units alone and centres the view on it, going
	/// through them in the order of their ids (docs/design/original-commands.md).
	/// </summary>
	public abstract class CycleUnitsHotkeyLogic : SingleHotkeyBaseLogic
	{
		readonly Viewport viewport;
		readonly World world;
		readonly bool forward;

		protected CycleUnitsHotkeyLogic(Widget widget, ModData modData, WorldRenderer worldRenderer, World world,
			Dictionary<string, MiniYaml> logicArgs, string hotkeyName, bool forward)
			: base(widget, modData, hotkeyName, "WORLD_KEYHANDLER", logicArgs)
		{
			viewport = worldRenderer.Viewport;
			this.world = world;
			this.forward = forward;
		}

		/// <summary>
		/// The id of the unit to select among <paramref name="units"/>, the units' ids in ascending order: the first above
		/// every selected id going forward, the last below every selected id going back, round from the other end where
		/// there is none; null without units.
		/// </summary>
		public static uint? Choose(IReadOnlyList<uint> units, IReadOnlyCollection<uint> selected, bool forward)
		{
			if (units.Count == 0)
				return null;

			if (selected.Count == 0)
				return forward ? units[0] : units[^1];

			var lowest = uint.MaxValue;
			var highest = uint.MinValue;
			foreach (var id in selected)
			{
				if (id < lowest)
					lowest = id;

				if (id > highest)
					highest = id;
			}

			if (forward)
			{
				foreach (var id in units)
					if (id > highest)
						return id;

				return units[0];
			}

			for (var i = units.Count - 1; i >= 0; i--)
				if (units[i] < lowest)
					return units[i];

			return units[^1];
		}

		protected override bool OnHotkeyActivated(KeyInput e)
		{
			var player = world.LocalPlayer;
			if (player == null)
				return false;

			// The world keeps its actors in the order of their ids.
			var units = new List<uint>();
			var byId = new Dictionary<uint, Actor>();
			foreach (var actor in world.Actors)
			{
				if (actor.Owner != player || !actor.IsInWorld || actor.IsDead
					|| !actor.Info.HasTraitInfo<SelectableInfo>() || actor.Info.HasTraitInfo<BuildingInfo>())
					continue;

				units.Add(actor.ActorID);
				byId[actor.ActorID] = actor;
			}

			var selected = new List<uint>();
			foreach (var actor in world.Selection.Actors)
				selected.Add(actor.ActorID);

			if (Choose(units, selected, forward) is not uint chosen)
				return true;

			world.Selection.Combine(world, new[] { byId[chosen] }, false, true);
			viewport.Center(world.Selection.Actors);
			return true;
		}
	}

	[ChromeLogicArgsHotkeys("NextUnitKey")]
	public class NextUnitHotkeyLogic : CycleUnitsHotkeyLogic
	{
		[ObjectCreator.UseCtor]
		public NextUnitHotkeyLogic(Widget widget, ModData modData, WorldRenderer worldRenderer, World world,
			Dictionary<string, MiniYaml> logicArgs)
			: base(widget, modData, worldRenderer, world, logicArgs, "NextUnitKey", true) { }
	}

	[ChromeLogicArgsHotkeys("PreviousUnitKey")]
	public class PreviousUnitHotkeyLogic : CycleUnitsHotkeyLogic
	{
		[ObjectCreator.UseCtor]
		public PreviousUnitHotkeyLogic(Widget widget, ModData modData, WorldRenderer worldRenderer, World world,
			Dictionary<string, MiniYaml> logicArgs)
			: base(widget, modData, worldRenderer, world, logicArgs, "PreviousUnitKey", false) { }
	}
}
