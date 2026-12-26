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
using System.Globalization;
using System.Linq;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.Common.Widgets;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets.Logic
{
	/// <summary>
	/// The original's score screen in the game info window once a game is over (D-418): for each side, what it destroyed and
	/// lost of units and buildings, and the credits it earned, with the game's length. Until then a player can't see what
	/// the others have, so the panel keeps its own lists, which the logic argument Replaces names.
	/// </summary>
	public class GameScoreLogic : ChromeLogic
	{
		[FluentReference("time")]
		const string GameTime = "label-game-score-time";

		[ObjectCreator.UseCtor]
		public GameScoreLogic(Widget widget, World world, Dictionary<string, MiniYaml> logicArgs)
		{
			widget.IsVisible = () => false;
			if (!world.IsGameOver)
				return;

			if (logicArgs.TryGetValue("Replaces", out var replaced))
				foreach (var name in FieldLoader.GetValue<string[]>("Replaces", replaced.Value))
					widget.Parent.Get(name).IsVisible = () => false;

			var score = Game.LoadWidget(world, "GAME_SCORE", widget, new WidgetArgs());
			var time = FluentProvider.GetMessage(GameTime, "time", WidgetUtils.FormatTime(world.WorldTick, world.Timestep));
			score.Get<LabelWidget>("TIME").GetText = () => time;

			var list = score.Get<ScrollPanelWidget>("SCORE_LIST");
			var template = list.Get("SCORE_TEMPLATE");
			list.RemoveChildren();
			foreach (var player in ListedPlayers(world))
				list.AddChild(Row(template, player));

			widget.IsVisible = () => true;
		}

		static IEnumerable<Player> ListedPlayers(World world)
		{
			var local = world.LocalPlayer ?? world.RenderPlayer;
			return world.Players
				.Where(p => GameScoreOrder.IsListed(p.NonCombatant, p.Playable, DeedsCount(p)))
				.OrderBy(p => GameScoreOrder.GroupOf(p == local, local != null && p != local && p.IsAlliedWith(local)));
		}

		static int DeedsCount(Player player)
		{
			var stats = player.PlayerActor.TraitOrDefault<PlayerStatistics>();
			var earned = player.PlayerActor.TraitOrDefault<PlayerResources>()?.Earned ?? 0;
			return stats == null ? earned : stats.UnitsKilled + stats.UnitsDead + stats.BuildingsKilled + stats.BuildingsDead + earned;
		}

		static Widget Row(Widget template, Player player)
		{
			var row = template.Clone();
			var name = row.Get<LabelWidget>("NAME");
			var playerName = player.ResolvedPlayerName;
			name.GetText = () => playerName;
			name.GetColor = () => player.Color;

			// The game is over, so nothing changes: each count is read once.
			var stats = player.PlayerActor.TraitOrDefault<PlayerStatistics>();
			Show(row, "UNITS_KILLED", stats?.UnitsKilled);
			Show(row, "UNITS_LOST", stats?.UnitsDead);
			Show(row, "BUILDINGS_KILLED", stats?.BuildingsKilled);
			Show(row, "BUILDINGS_LOST", stats?.BuildingsDead);
			Show(row, "EARNED", player.PlayerActor.TraitOrDefault<PlayerResources>()?.Earned);
			return row;
		}

		static void Show(Widget row, string label, int? count)
		{
			var text = count?.ToString(NumberFormatInfo.CurrentInfo) ?? "-";
			row.Get<LabelWidget>(label).GetText = () => text;
		}
	}
}
