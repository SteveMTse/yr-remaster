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
using System.Linq;
using NUnit.Framework;
using OpenRA.Mods.YR.Widgets.Logic;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class ForcedInputSettingsLogicTest
	{
		ContainerWidget window;
		ContainerWidget mouseStyle;
		ContainerWidget edgeScroll;
		ContainerWidget scrollSpeed;
		GameSettings settings;

		[SetUp]
		public void SetUp()
		{
			// A settings window's input rows, outside a list: a list's layout is the engine's, and needs its metrics.
			window = new ContainerWidget();
			mouseStyle = new ContainerWidget { Id = "MOUSE_CONTROL_CONTAINER" };
			edgeScroll = new ContainerWidget { Id = "EDGESCROLL_CHECKBOX_CONTAINER" };
			scrollSpeed = new ContainerWidget { Id = "SCROLLSPEED_SLIDER_CONTAINER" };
			var row = new ContainerWidget();
			row.AddChild(mouseStyle);
			row.AddChild(edgeScroll);
			window.AddChild(row);
			window.AddChild(scrollSpeed);

			// The values that the host forces, which differ from the engine's defaults.
			settings = new GameSettings
			{
				ViewportEdgeScroll = false,
				UseClassicMouseStyle = true,
				MouseScroll = MouseScrollType.Standard,
			};
		}

		static Dictionary<string, MiniYaml> Arguments(params string[] settings)
		{
			static MiniYaml List(params string[] keys) =>
				new(null, keys.Select(k => new MiniYamlNode(k, "")));

			var arguments = new Dictionary<string, MiniYaml>
			{
				{ "ForcedInputWidgets", List("MOUSE_CONTROL_CONTAINER", "EDGESCROLL_CHECKBOX_CONTAINER") },
			};

			if (settings.Length > 0)
				arguments.Add("ForcedInputSettings", List(settings));

			return arguments;
		}

		[Test]
		public void WhereTheHostForcesTheInputItsSettingsHide()
		{
			using (new ForcedInputSettingsLogic(window, Arguments(), true, settings))
			{
				Assert.That(mouseStyle.IsVisible(), Is.False);
				Assert.That(edgeScroll.IsVisible(), Is.False);
				Assert.That(scrollSpeed.IsVisible(), Is.True, "a setting that the host leaves to the player");
			}
		}

		[Test]
		public void ElsewhereEverySettingShowsAndKeepsItsChanges()
		{
			var logic = new ForcedInputSettingsLogic(window, Arguments("ViewportEdgeScroll"), false, settings);
			Assert.That(mouseStyle.IsVisible(), Is.True);
			Assert.That(edgeScroll.IsVisible(), Is.True);

			settings.ViewportEdgeScroll = true;
			logic.Dispose();
			Assert.That(settings.ViewportEdgeScroll, Is.True);
		}

		[Test]
		public void ClosingTheWindowUndoesTheResetOfTheForcedSettings()
		{
			var arguments = Arguments("ViewportEdgeScroll", "MouseScroll");
			var logic = new ForcedInputSettingsLogic(window, arguments, true, settings);

			// The input panel's reset, which sets the engine's defaults.
			var defaults = new GameSettings();
			settings.ViewportEdgeScroll = defaults.ViewportEdgeScroll;
			settings.MouseScroll = defaults.MouseScroll;
			settings.UseClassicMouseStyle = defaults.UseClassicMouseStyle;
			Assert.That(settings.ViewportEdgeScroll, Is.True, "the test's premise: the reset changes the setting");

			logic.Dispose();
			Assert.That(settings.ViewportEdgeScroll, Is.False);
			Assert.That(settings.MouseScroll, Is.EqualTo(MouseScrollType.Standard));
			Assert.That(settings.UseClassicMouseStyle, Is.False, "a setting that the arguments don't name");
		}

		[Test]
		public void ASettingThatDoesNotExistIsAnError()
		{
			var error = Assert.Throws<InvalidOperationException>(
				() => new ForcedInputSettingsLogic(window, Arguments("ViewportEdgeScrol"), true, settings));
			Assert.That(error.Message, Does.Contain("ViewportEdgeScrol"));
		}

		[Test]
		public void ItsArgumentsAreCheckedWhereTheHostForcesNothingToo()
		{
			// So that a mistake in them shows on the Mac, not only on an iPhone.
			Assert.Throws<InvalidOperationException>(
				() => new ForcedInputSettingsLogic(window, Arguments("ViewportEdgeScrol"), false, settings));

			var arguments = Arguments();
			arguments["ForcedInputWidgets"] = new MiniYaml(null, new[] { new MiniYamlNode("EDGESCROL_CONTAINER", "") });
			Assert.Throws<InvalidOperationException>(
				() => new ForcedInputSettingsLogic(window, arguments, false, settings));
		}
	}
}
