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
using System.IO;
using System.Linq;
using NUnit.Framework;
using OpenRA.Primitives;
using OpenRA.Support;

namespace OpenRA.Mods.YR.Tests
{
	/// <summary>Main menu 2's chrome (mods/yr/chrome/mainmenu.yaml) as each class of screen lays it out.</summary>
	[TestFixture]
	public class PreviewMenuChromeTest
	{
		static MiniYamlNode MainMenu()
		{
			var path = Path.Combine(TestContext.CurrentContext.TestDirectory, "fixtures", "yr", "mainmenu.yaml");
			return MiniYaml.FromFile(path).Single(n => n.Key == "Container@MAINMENU");
		}

		static MiniYamlNode Child(MiniYamlNode parent, string key)
		{
			return parent.Value.NodeWithKey("Children").Value.NodeWithKey(key);
		}

		static Dictionary<string, int> Window(int width, int height)
		{
			return new Dictionary<string, int> { { "WINDOW_WIDTH", width }, { "WINDOW_HEIGHT", height } };
		}

		static Dictionary<string, int> InParent(IReadOnlyDictionary<string, int> window, int parentWidth)
		{
			return new Dictionary<string, int>(window) { { "PARENT_WIDTH", parentWidth } };
		}

		static int Evaluate(MiniYamlNode widget, string field, IReadOnlyDictionary<string, int> window)
		{
			return new IntegerExpression(widget.Value.NodeWithKey(field).Value.Value).Evaluate(window);
		}

		static Rectangle Bounds(MiniYamlNode widget, IReadOnlyDictionary<string, int> window)
		{
			return new Rectangle(
				Evaluate(widget, "X", window), Evaluate(widget, "Y", window),
				Evaluate(widget, "Width", window), Evaluate(widget, "Height", window));
		}

		// The safe area's edges are the window's here: a screen with no insets at its sides, as the closed iPhone Duo's,
		// or a Mac's window at a large UI scale, shows the preview's edge exactly where the chrome puts it. The sizes are
		// an iPhone's, the closed and the open iPhone Duo's, an 11-inch iPad's and a Mac's window, then a Mac's window
		// that a large UI scale makes compact, and one that it makes narrow as well, then the sizes on each side of the
		// classes' borders, of which one is the narrow width at a regular height.
		[TestCase(832, 419)]
		[TestCase(594, 433)]
		[TestCase(951, 648)]
		[TestCase(1210, 814)]
		[TestCase(1280, 800)]
		[TestCase(1024, 576)]
		[TestCase(640, 480)]
		[TestCase(699, 599)]
		[TestCase(700, 599)]
		[TestCase(700, 600)]
		[TestCase(699, 600)]
		public void ThePreviewStandsAsFarFromTheListAsFromEachEdge(int width, int height)
		{
			var window = Window(width, height);
			var menu = Child(MainMenu(), "Container@PREVIEW_MENU");
			var list = Bounds(Child(menu, "Container@LIST"), window);
			var preview = Bounds(Child(menu, "Container@PREVIEW"), window);

			Assert.That(preview.Top, Is.Positive);
			Assert.That(
				new[] { preview.Left - list.Right, width - preview.Right, height - preview.Bottom },
				Is.All.EqualTo(preview.Top),
				"the preview's margins from the list, the right edge and the foot, which its margin at the top sets");
		}

		// Two of the closed Duo's extras fit the row that PreviewMenuLogic flows them into, half the caption's gap apart:
		// the caption's width less its text's inset on each side. The Duo's safe area may round a point or two narrower
		// than 594, so they leave two points to spare.
		[TestCase(594)]
		[TestCase(592)]
		public void TwoOfTheClosedDuosExtrasFitARow(int width)
		{
			var window = Window(width, 433);
			var root = MainMenu();
			var preview = Child(Child(root, "Container@PREVIEW_MENU"), "Container@PREVIEW");
			var caption = Child(preview, "Container@CAPTION");
			var captionWidth = Evaluate(caption, "Width", InParent(window, Evaluate(preview, "Width", window)));
			var row = captionWidth - 2 * Evaluate(Child(caption, "Label@KICKER"), "X", window);
			var extras = Child(caption, "Container@EXTRAS_BUTTONS").Value.NodeWithKey("Children").Value.Nodes;
			var widths = extras.Select(button => Evaluate(button, "Width", window)).ToArray();
			var gap = FieldLoader.GetValue<int>("Gap", root.Value.NodeWithKey("Logic").Value.NodeWithKey("Gap").Value.Value);

			Assert.That(widths, Is.All.EqualTo(widths[0]));
			Assert.That(2 * widths[0] + gap / 2, Is.LessThanOrEqualTo(row), "two of the extras and the gap between them");
		}
	}
}
