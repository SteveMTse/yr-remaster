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
using OpenRA.Mods.Common.Widgets;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets.Logic
{
	/// <summary>
	/// The strip of control groups that a finger uses for the keys 1 to 0 (docs/design/touch-input.md): a tap
	/// selects a group, a double tap also shows it, and a hold makes the selection that group.
	/// </summary>
	public class ControlGroupStripLogic : ChromeLogic
	{
		readonly World world;
		readonly bool[] groupHasUnits;

		[ObjectCreator.UseCtor]
		public ControlGroupStripLogic(Widget widget, World world, WorldRenderer worldRenderer, Dictionary<string, MiniYaml> logicArgs)
		{
			this.world = world;
			var spacing = logicArgs.TryGetValue("Spacing", out var entry) ? FieldLoader.GetValue<int>("Spacing", entry.Value) : 4;

			var groups = widget.Get("GROUPS");
			var template = groups.Get<ControlGroupButtonWidget>("GROUP_TEMPLATE");
			groups.RemoveChild(template);

			var labels = world.ControlGroups.Groups;
			groupHasUnits = new bool[labels.Length];
			for (var i = 0; i < labels.Length; i++)
			{
				// Each button's lambdas keep their own group: a for loop's variable is one for all of them.
				var group = i;
				var label = labels[i];
				var button = (ControlGroupButtonWidget)template.Clone();
				button.Bounds.X = template.Bounds.X + group * (template.Bounds.Width + spacing);
				button.GetText = () => label;
				button.IsHighlighted = () => groupHasUnits[group];
				button.OnClick = () => world.ControlGroups.SelectControlGroup(group);
				button.OnDoubleClick = () =>
				{
					world.ControlGroups.SelectControlGroup(group);
					worldRenderer.Viewport.Center(world.ControlGroups.GetActorsInControlGroup(group));
				};

				button.OnRightClick = () => world.ControlGroups.CreateControlGroup(group);
				groups.AddChild(button);
			}

			groups.Bounds.Width = template.Bounds.X + labels.Length * (template.Bounds.Width + spacing) - spacing;

			var shown = true;
			groups.IsVisible = () => shown;
			var fold = widget.Get<ButtonWidget>("FOLD");
			fold.GetText = () => shown ? "<" : ">";
			fold.OnClick = () => shown = !shown;
		}

		// Once a tick rather than in every frame's drawing, as the groups' query allocates.
		public override void Tick()
		{
			for (var i = 0; i < groupHasUnits.Length; i++)
				groupHasUnits[i] = HasUnits(i);
		}

		bool HasUnits(int group)
		{
			foreach (var _ in world.ControlGroups.GetActorsInControlGroup(group))
				return true;

			return false;
		}
	}
}
