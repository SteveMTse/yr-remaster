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

using NUnit.Framework;
using OpenRA.Mods.YR.Widgets.Logic;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class CompactLobbyMapLogicTest
	{
		const int Phone = 381;
		const int Tablet = 1032;

		ContainerWidget lobby;
		ContainerWidget map;
		ContainerWidget options;

		[SetUp]
		public void SetUp()
		{
			// The lobby's map and its options, as LobbyLogic leaves them: it shows a tab's panel by its flag.
			lobby = new ContainerWidget();
			map = new ContainerWidget { Id = "MAP_PREVIEW_ROOT" };
			options = new ContainerWidget { Id = "LOBBY_OPTIONS_BIN", Visible = false };
			var panels = new ContainerWidget { Id = "TOP_PANELS_ROOT" };
			panels.AddChild(options);
			lobby.AddChild(map);
			lobby.AddChild(panels);
		}

		[Test]
		public void OnACompactScreenTheMapShowsWithTheOptionsOnly()
		{
			using (new CompactLobbyMapLogic(lobby, () => Phone))
			{
				Assert.That(map.IsVisible(), Is.False, "the players' tab");
				options.Visible = true;
				Assert.That(map.IsVisible(), Is.True, "the options' tab");
				options.Visible = false;
				Assert.That(map.IsVisible(), Is.False, "the music's tab");
			}
		}

		[Test]
		public void OnALargerScreenTheMapAlwaysShows()
		{
			using (new CompactLobbyMapLogic(lobby, () => Tablet))
				Assert.That(map.IsVisible(), Is.True);
		}

		[Test]
		public void TheMapFollowsTheScreenAsAFoldablePhoneOpensAndCloses()
		{
			var height = Tablet;
			using (new CompactLobbyMapLogic(lobby, () => height))
			{
				Assert.That(map.IsVisible(), Is.True, "open");
				height = Phone;
				Assert.That(map.IsVisible(), Is.False, "closed, on the players' tab");
				options.Visible = true;
				Assert.That(map.IsVisible(), Is.True, "closed, on the options' tab");
			}
		}

		[Test]
		public void OnALargerScreenWhatHidesTheMapStillDoes()
		{
			// The logic only adds the compact screen's rule to whatever the map shows by before it.
			map.IsVisible = () => false;
			using (new CompactLobbyMapLogic(lobby, () => Tablet))
				Assert.That(map.IsVisible(), Is.False);
		}
	}
}
