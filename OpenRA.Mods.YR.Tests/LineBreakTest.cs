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
		[TestCase('中', '”')]
		[TestCase('中', '’')]
		public void ALineNeverBreaksBeforeClosingPunctuation(char before, char after)
		{
			Assert.That(WidgetUtils.CanBreakBetween(before, after), Is.False);
		}

		[TestCase('（', '中')]
		[TestCase('「', '中')]
		[TestCase('《', '中')]
		[TestCase('“', '中')]
		[TestCase('‘', '中')]
		public void ALineNeverBreaksAfterOpeningPunctuation(char before, char after)
		{
			Assert.That(WidgetUtils.CanBreakBetween(before, after), Is.False);
		}

		// Every character one unit wide, so that a width counts characters.
		static (string First, string Remainder) Break(string line, int width)
		{
			var (end, start) = WidgetUtils.FindLineBreak(line, width, text => text.Length);
			return start > 0 ? (line[..end], line[start..]) : (line, null);
		}

		[TestCase("one two three", 9, "one two", "three")]
		[TestCase("one two three", 7, "one two", "three")]
		[TestCase("one two three", 6, "one", "two three")]
		[TestCase("one  two", 5, "one ", "two")]
		[TestCase("one ", 5, "one", "")]
		[TestCase(" one two", 2, "", "one two")]
		public void EnglishBreaksAtTheLastSpaceThatFitsAsBefore(string line, int width, string first, string rest)
		{
			Assert.That(Break(line, width), Is.EqualTo((first, rest)));
		}

		[TestCase("unbreakable", 4)]
		[TestCase("longfirstword then", 4)]
		public void ALineWithoutABreakThatFitsStaysWhole(string line, int width)
		{
			Assert.That(Break(line, width), Is.EqualTo((line, (string)null)));
		}

		[TestCase("开始新的游戏", 4, "开始新的", "游戏")]
		[TestCase("选择Allies阵营", 5, "选择", "Allies阵营")]
		[TestCase("选择Allies阵营", 8, "选择Allies", "阵营")]
		[TestCase("保存游戏，然后退出", 4, "保存游", "戏，然后退出")]
		[TestCase("请按“确定”继续", 3, "请按", "“确定”继续")]
		[TestCase("ab 中文", 3, "ab", "中文")]
		[TestCase("Tester 已断开连接", 7, "Tester", "已断开连接")]
		public void ChineseBreaksBesideACharacterAndKeepsPunctuationWithItsWord(string line, int width, string first,
			string rest)
		{
			Assert.That(Break(line, width), Is.EqualTo((first, rest)));
		}

		[Test]
		public void AWidthIsMeasuredOnlyUpToTheFirstBreakThatOverflows()
		{
			var measured = 0;
			WidgetUtils.FindLineBreak("aaaa bbbb cccc dddd eeee", 6, text => { measured++; return text.Length; });
			Assert.That(measured, Is.EqualTo(2));
		}

		[Test]
		public void TheFirstBreakIsWhereTheSpacesAre()
		{
			var line = string.Concat(Enumerable.Repeat("word ", 3));
			Assert.That(Break(line, 10), Is.EqualTo(("word word", "word ")));
		}
	}
}
