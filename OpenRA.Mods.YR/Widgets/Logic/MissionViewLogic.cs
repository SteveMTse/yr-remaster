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
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.Common.Widgets;
using OpenRA.Mods.YR.Missions;
using OpenRA.Mods.YR.Traits;
using OpenRA.Primitives;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets.Logic
{
	/// <summary>
	/// Shows a mission's countdown where the engine has the missions' text, and lets the mission darken the radar and open
	/// the sidebar's tabs.
	/// </summary>
	public class MissionViewLogic : ChromeLogic
	{
		[FluentReference("text", "time")]
		const string Countdown = "label-mission-countdown";

		readonly World world;
		readonly MissionView view;

		[ObjectCreator.UseCtor]
		public MissionViewLogic(World world)
		{
			this.world = world;
			view = world.WorldActor.Trait<MissionView>();
			var countdown = world.WorldActor.Trait<MissionTriggers>().State.Countdown;

			var line = new CachedTransform<(string Text, int Seconds), string>(c => CountdownLine(c.Text, c.Seconds));
			Ui.Root.Get<LabelWidget>("MISSION_TEXT").GetText = () => countdown.IsRunning
				? line.Update((view.CountdownText, MissionTime.SecondsLeft(countdown.TicksLeft)))
				: "";

			// A replay's viewer has a radar of another name, which the mission leaves alone.
			var radar = Ui.Root.GetOrNull<RadarWidget>("RADAR_MINIMAP");
			if (radar == null)
				return;

			var isRadarEnabled = radar.IsEnabled;
			radar.IsEnabled = () => !view.IsRadarBlackedOut && isRadarEnabled();
		}

		public override void Tick()
		{
			var group = view.TabToOpen;
			if (group == null)
				return;

			view.TabToOpen = null;

			// A replay's viewer has no sidebar, and a tab in which nothing can be built stays shut.
			var palette = Ui.Root.GetOrNull<ProductionPaletteWidget>("PRODUCTION_PALETTE");
			var queue = world.LocalPlayer?.PlayerActor.TraitsImplementing<ProductionQueue>()
				.FirstOrDefault(q => (q.Info.Group ?? q.Info.Type) == group && q.AnyItemsToBuild());
			if (palette == null || queue == null)
				return;

			palette.CurrentQueue = queue;
			palette.ScrollToTop();
		}

		static string CountdownLine(string text, int seconds)
		{
			var time = WidgetUtils.FormatTimeSeconds(seconds);
			return text == null ? time : FluentProvider.GetMessage(Countdown, "text", FluentProvider.GetMessage(text), "time", time);
		}
	}
}
