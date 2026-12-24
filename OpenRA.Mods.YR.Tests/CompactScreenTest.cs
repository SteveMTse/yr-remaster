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
using NUnit.Framework;
using OpenRA.Mods.YR.Widgets.Logic;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class CompactScreenTest
	{
		// The smallest safe area among the iPhones, and the iPad's.
		const int Phone = 381;
		const int Tablet = 1032;

		[Test]
		public void AScreenUnder600UnitsHighIsCompact()
		{
			Assert.That(CompactScreen.IsCompact(Phone), Is.True);
			Assert.That(CompactScreen.IsCompact(599), Is.True);
			Assert.That(CompactScreen.IsCompact(600), Is.False);
			Assert.That(CompactScreen.IsCompact(Tablet), Is.False);
		}

		[Test]
		public void TheIPhonesCopyShowsOnACompactScreenOnly()
		{
			Assert.That(VisibleWith(w => new ShowOnCompactScreenLogic(w, () => Phone)), Is.True);
			Assert.That(VisibleWith(w => new ShowOnCompactScreenLogic(w, () => Tablet)), Is.False);
		}

		[Test]
		public void WhatTheCopyReplacesHidesOnACompactScreen()
		{
			Assert.That(VisibleWith(w => new HideOnCompactScreenLogic(w, () => Phone)), Is.False);
			Assert.That(VisibleWith(w => new HideOnCompactScreenLogic(w, () => Tablet)), Is.True);
		}

		[Test]
		public void TheCopiesFollowTheScreenAsAFoldablePhoneOpensAndCloses()
		{
			var height = Phone;
			var copy = new ContainerWidget();
			var replaced = new ContainerWidget();
			using (new ShowOnCompactScreenLogic(copy, () => height))
			using (new HideOnCompactScreenLogic(replaced, () => height))
			{
				Assert.That(copy.IsVisible() && !replaced.IsVisible(), Is.True, "closed");
				height = Tablet;
				Assert.That(!copy.IsVisible() && replaced.IsVisible(), Is.True, "open");
				height = Phone;
				Assert.That(copy.IsVisible() && !replaced.IsVisible(), Is.True, "closed again");
			}
		}

		[Test]
		public void TheScreenDecidesOverTheWidgetsOwnFlag()
		{
			// Nothing else hides these widgets, so their YAML sets no flag of its own.
			var widget = new ContainerWidget { Visible = false };
			using (new ShowOnCompactScreenLogic(widget, () => Phone))
				Assert.That(widget.IsVisible(), Is.True);
		}

		static bool VisibleWith(Func<Widget, ChromeLogic> logic)
		{
			var widget = new ContainerWidget();
			using (logic(widget))
				return widget.IsVisible();
		}
	}
}
