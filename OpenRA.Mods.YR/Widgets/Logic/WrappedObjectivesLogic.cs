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
using System.Linq;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.Common.Widgets;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets.Logic
{
	/// <summary>
	/// Wraps the texts of the objectives, which are longer in the original's missions than the panel is wide. It runs after
	/// the engine's GameInfoObjectivesLogic, which makes the rows.
	/// </summary>
	public class WrappedObjectivesLogic : ChromeLogic
	{
		readonly ScrollPanelWidget panel;
		readonly Player player;
		readonly MissionObjectives objectives;

		[ObjectCreator.UseCtor]
		public WrappedObjectivesLogic(Widget widget, World world)
		{
			panel = widget.Get<ScrollPanelWidget>("OBJECTIVES_PANEL");
			player = world.RenderPlayer ?? world.LocalPlayer;
			objectives = player?.PlayerActor.TraitOrDefault<MissionObjectives>();
			if (objectives == null)
				return;

			WrapRows();
			objectives.ObjectiveAdded += OnObjectiveAdded;
		}

		// The engine's logic has made all the rows anew by then.
		void OnObjectiveAdded(Player owner, bool inhibitAnnouncement)
		{
			if (owner == player)
				WrapRows();
		}

		void WrapRows()
		{
			foreach (var row in panel.Children.OfType<ContainerWidget>())
			{
				var checkbox = row.Get<CheckboxWidget>("OBJECTIVE_STATUS");
				var label = row.Get<LabelWidget>("OBJECTIVE_TEXT");
				var text = checkbox.GetText();
				checkbox.GetText = () => "";
				label.GetText = () => text;

				label.IncreaseHeightToFitCurrentText();
				row.Bounds.Height = Math.Max(row.Bounds.Height, label.Bounds.Bottom);
			}

			panel.Layout.AdjustChildren();
		}

		protected override void Dispose(bool disposing)
		{
			if (disposing && objectives != null)
				objectives.ObjectiveAdded -= OnObjectiveAdded;

			base.Dispose(disposing);
		}
	}
}
