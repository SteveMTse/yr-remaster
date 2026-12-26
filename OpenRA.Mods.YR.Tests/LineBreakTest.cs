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
using OpenRA.Mods.Common.Widgets;

namespace OpenRA.Mods.YR.Tests
{
	// Where a line of the interface may break other than at a space (engine patch 0144, D-423): beside CJK characters.
	[TestFixture]
	public class LineBreakTest
	{
		[TestCase('开', '始')]
		[TestCase('a', '中')]
		[TestCase('中', 'a')]
		[TestCase('。', '下')]
		[TestCase('ア', 'イ')]
		[TestCase('한', '국')]
		public void ALineMayBreakBesideACjkCharacter(char before, char after)
		{
			Assert.That(WidgetUtils.CanBreakBetween(before, after), Is.True);
		}

		[TestCase('a', 'b')]
		[TestCase('1', '2')]
		[TestCase('-', 'x')]
		public void ALineNeverBreaksInsideAWordOfLatinLetters(char before, char after)
		{
			Assert.That(WidgetUtils.CanBreakBetween(before, after), Is.False);
		}

		[TestCase('中', '，')]
		[TestCase('中', '。')]
		[TestCase('中', '）')]
		[TestCase('中', '！')]
		[TestCase('中', '」')]
		public void ALineNeverBreaksBeforeClosingPunctuation(char before, char after)
		{
			Assert.That(WidgetUtils.CanBreakBetween(before, after), Is.False);
		}

		[TestCase('（', '中')]
		[TestCase('「', '中')]
		[TestCase('《', '中')]
		public void ALineNeverBreaksAfterOpeningPunctuation(char before, char after)
		{
			Assert.That(WidgetUtils.CanBreakBetween(before, after), Is.False);
		}
	}
}
