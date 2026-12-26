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
using OpenRA.Mods.Common.Widgets;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets.Logic
{
	/// <summary>
	/// The game menu's speed slider, as the original's: a single player moves the game through the mod's speeds while
	/// playing. Only the pace changes, through the world's local timestep (engine patch 0142), never game time (D-417).
	/// </summary>
	public class GameSpeedLogic : ChromeLogic
	{
		[FluentReference("speed")]
		const string GameSpeedLabel = "label-game-speed";

		[ObjectCreator.UseCtor]
		public GameSpeedLogic(Widget widget, World world, ModData modData)
		{
			// Other players' games keep the pace that the lobby set for all of them.
			widget.IsVisible = () => false;
			if (world.Type != WorldType.Regular || world.IsReplay || world.LobbyInfo.GlobalSettings.Dedicated
				|| world.LobbyInfo.NonBotClients.Count() != 1)
				return;

			var steps = new GameSpeedSteps(modData.Manifest.Get<GameSpeeds>().Speeds);
			var current = steps.StepOf(world.LocalTimestep > 0 ? world.LocalTimestep : world.Timestep);

			var slider = widget.Get<SliderWidget>("GAME_SPEED_SLIDER");
			slider.MinimumValue = 0;
			slider.MaximumValue = steps.Steps.Count - 1;
			slider.Ticks = steps.Steps.Count;
			slider.GetValue = () => current;
			slider.OnChange += value =>
			{
				current = steps.StepAt(value);
				var timestep = steps.Steps[current].Value.Timestep;

				// The lobby's own pace needs no local one, so a game set back to it is as it began.
				world.LocalTimestep = timestep == world.Timestep ? 0 : timestep;
			};

			var labels = steps.Steps
				.Select(step => FluentProvider.GetMessage(GameSpeedLabel, "speed", FluentProvider.GetMessage(step.Value.Name)))
				.ToArray();
			widget.Get<LabelWidget>("GAME_SPEED_LABEL").GetText = () => labels[current];

			widget.IsVisible = () => true;
		}
	}
}
