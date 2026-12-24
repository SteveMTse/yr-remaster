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
using OpenRA.Mods.Common.Widgets;
using OpenRA.Mods.Common.Widgets.Logic;
using OpenRA.Mods.YR.Traits;
using OpenRA.Primitives;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets.Logic
{
	/// <summary>
	/// Our cheats in the Cheats tab, beside the engine's DebugMenuLogic, which has those of its developer mode
	/// (docs/design/cheats.md).
	/// </summary>
	public class CheatsMenuLogic : ChromeLogic
	{
		[ObjectCreator.UseCtor]
		public CheatsMenuLogic(Widget widget, World world)
		{
			var player = world.LocalPlayer;

			var godModeCheckbox = widget.GetOrNull<CheckboxWidget>("GOD_MODE");
			var godMode = player.PlayerActor.TraitOrDefault<GodModeCheat>();
			if (godModeCheckbox != null)
			{
				if (godMode != null)
					BindGodMode(godModeCheckbox, world, godMode);
				else
					godModeCheckbox.IsVisible = () => false;
			}

			var promoteButton = widget.GetOrNull<ButtonWidget>("PROMOTE_SELECTED");
			if (promoteButton != null)
			{
				promoteButton.IsDisabled = () => !AnyPromotable(world, player);
				promoteButton.OnClick = () => PromoteSelected(world, player);
			}

			var winButton = widget.GetOrNull<ButtonWidget>("WIN_MISSION");
			if (winButton != null)
			{
				var isMission = player.PlayerActor.TraitOrDefault<WinMissionCheat>()?.IsMission ?? false;
				winButton.IsVisible = () => isMission;
				winButton.OnClick = () => DebugMenuLogic.IssueOrder(world, "DevWinMission");
			}
		}

		// Shows the click at once, as the engine's checkboxes of cheats do, until the order comes back.
		static void BindGodMode(CheckboxWidget checkbox, World world, GodModeCheat godMode)
		{
			var isChecked = new PredictedCachedTransform<bool, bool>(state => state);
			checkbox.IsChecked = () => isChecked.Update(godMode.Enabled);
			checkbox.OnClick = () =>
			{
				isChecked.Predict(!godMode.Enabled);
				DebugMenuLogic.IssueOrder(world, "DevGodMode");
			};
		}

		static bool CanPromote(Actor actor, Player player)
		{
			if (actor.IsDead || actor.Owner != player)
				return false;

			var experience = actor.TraitOrDefault<GainsExperience>();
			return experience != null && experience.CanGainLevel;
		}

		// Asked each frame while the tab is open: a plain loop, with no delegate made each time.
		static bool AnyPromotable(World world, Player player)
		{
			foreach (var actor in world.Selection.Actors)
				if (CanPromote(actor, player))
					return true;

			return false;
		}

		static void PromoteSelected(World world, Player player)
		{
			foreach (var actor in world.Selection.Actors)
				if (CanPromote(actor, player))
					world.IssueOrder(new Order("DevLevelUp", actor, false));
		}
	}
}
