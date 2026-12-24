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
using NUnit.Framework;
using OpenRA.Mods.YR.Widgets;
using OpenRA.Mods.YR.Widgets.Logic;
using OpenRA.Primitives;
using OpenRA.Support;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class RelayoutTemplatesLogicTest
	{
		// A foldable phone's closed screen, narrow and compact, and its open one, in the UI's units.
		static readonly WindowLayout Closed = new(new Size(678, 466), new Rectangle(60, 0, 560, 432));
		static readonly WindowLayout Open = new(new Size(951, 669), new Rectangle(0, 0, 951, 635));

		// A list as wide as the screen, laid out for the closed one, with a template for its rows that is as wide as the
		// list and whose column closes up on a narrow screen, as the lobby's players are.
		ContainerWidget list;
		ContainerWidget template;

		[SetUp]
		public void SetUp()
		{
			list = Make("LIST", null, "WINDOW_WIDTH", new WidgetBounds(0, 0, 560, 10));
			template = Make("ROW", "190 - 55 * (WINDOW_WIDTH < 700)", "PARENT_WIDTH", new WidgetBounds(135, 0, 560, 10));
			list.AddChild(template);

			var templates = new MiniYaml("", new[] { new MiniYamlNode("ROW", "") });
			var args = new Dictionary<string, MiniYaml> { { "Templates", templates } };
			var logic = new RelayoutTemplatesLogic(list, args);
			typeof(Widget).GetProperty(nameof(Widget.LogicObjects)).SetValue(list, new ChromeLogic[] { logic });
		}

		[Test]
		public void ATemplateThatALogicTookOutOfTheTreeIsLaidOutForTheNewWindow()
		{
			var row = PutCopyInPlaceOfTemplate();

			WidgetRelayout.Relayout(list, Closed, Open);
			Assert.That(BoundsOf(template), Is.EqualTo(new Rectangle(190, 0, 951, 10)));
			Assert.That(BoundsOf(row), Is.EqualTo(BoundsOf(template)));
		}

		[Test]
		public void ATemplateStillInTheTreeIsLaidOutOnlyOnce()
		{
			WidgetRelayout.Relayout(list, Closed, Open);
			Assert.That(BoundsOf(template), Is.EqualTo(new Rectangle(190, 0, 951, 10)));
		}

		[Test]
		public void ATemplateFollowsTheWindowAsThePhoneOpensAndClosesAgain()
		{
			PutCopyInPlaceOfTemplate();

			WidgetRelayout.Relayout(list, Closed, Open);
			WidgetRelayout.Relayout(list, Open, Closed);
			Assert.That(BoundsOf(template), Is.EqualTo(new Rectangle(135, 0, 560, 10)));
		}

		// As the map chooser does: the template leaves the tree and a copy of it stands in the list.
		ContainerWidget PutCopyInPlaceOfTemplate()
		{
			var row = (ContainerWidget)template.Clone();
			list.RemoveChild(template);
			list.AddChild(row);
			return row;
		}

		static ContainerWidget Make(string id, string x, string width, WidgetBounds bounds)
		{
			return new ContainerWidget
			{
				Id = id,
				X = x != null ? new IntegerExpression(x) : null,
				Width = new IntegerExpression(width),
				Height = new IntegerExpression("10"),
				Bounds = bounds
			};
		}

		static Rectangle BoundsOf(Widget widget) => widget.Bounds.ToRectangle();
	}
}
