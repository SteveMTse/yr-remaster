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
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// A drawn run whose steps can't be taken would stop partway through, so the rules reject them at load, where a test
	// map fails before its game starts.
	[TestFixture]
	public class InterfaceStepsTest
	{
		static InterfaceStepsInfo Loaded(string steps, string startTick = "1")
		{
			var info = TraitYaml.Load<InterfaceStepsInfo>(("Steps", steps), ("StartTick", startTick));
			((IRulesetLoaded<ActorInfo>)info).RulesetLoaded(null, null);
			return info;
		}

		static void Load(string steps, string startTick = "1")
		{
			Loaded(steps, startTick);
		}

		[Test]
		public void EachKindOfStepIsReadInOrder()
		{
			var steps = InterfaceStepsInfo.ParseSteps(new[]
			{
				"click DEBUG_BUTTON", "hidden WIN_MISSION", "wait 1500", "picture cheats-tab", "disabled PROMOTE_SELECTED"
			});

			Assert.That(steps, Has.Length.EqualTo(5));
			Assert.That(steps[0].Kind, Is.EqualTo(InterfaceStepKind.Click));
			Assert.That(steps[0].Argument, Is.EqualTo("DEBUG_BUTTON"));
			Assert.That(steps[1].Kind, Is.EqualTo(InterfaceStepKind.Hidden));
			Assert.That(steps[1].Argument, Is.EqualTo("WIN_MISSION"));
			Assert.That(steps[2].Kind, Is.EqualTo(InterfaceStepKind.Wait));
			Assert.That(steps[2].Milliseconds, Is.EqualTo(1500));
			Assert.That(steps[3].Kind, Is.EqualTo(InterfaceStepKind.Picture));
			Assert.That(steps[3].Argument, Is.EqualTo("cheats-tab"));
			Assert.That(steps[4].Kind, Is.EqualTo(InterfaceStepKind.Disabled));
			Assert.That(steps[4].Argument, Is.EqualTo("PROMOTE_SELECTED"));
		}

		[Test]
		public void StepsFromTheRulesAreSplitAtCommasAndKeepTheirText()
		{
			var steps = Loaded("click DEBUG_BUTTON, wait 0, picture tab-2, click RESUME").ParsedSteps;

			var kinds = new[] { InterfaceStepKind.Click, InterfaceStepKind.Wait, InterfaceStepKind.Picture, InterfaceStepKind.Click };
			Assert.That(steps.Select(s => s.Kind), Is.EqualTo(kinds));
			Assert.That(steps.Select(s => s.Text), Is.EqualTo(new[] { "click DEBUG_BUTTON", "wait 0", "picture tab-2", "click RESUME" }));
		}

		[Test]
		public void AFingersStepsAreReadWithTheirPoints()
		{
			var steps = Loaded("tap PLACE_CONFIRM, tap PRODUCTION_PALETTE 30 24, tap-cell 80 40, drag-cell 80 40 83 37, "
				+ "hold PLACE_CONFIRM, hold PRODUCTION_PALETTE 30 24").ParsedSteps;

			var kinds = new[]
			{
				InterfaceStepKind.Tap, InterfaceStepKind.Tap, InterfaceStepKind.TapCell, InterfaceStepKind.DragCell,
				InterfaceStepKind.Hold, InterfaceStepKind.Hold
			};
			Assert.That(steps.Select(s => s.Kind), Is.EqualTo(kinds));
			Assert.That(steps[0].Argument, Is.EqualTo("PLACE_CONFIRM"));
			Assert.That(steps[0].Point, Is.Null);
			Assert.That(steps[1].Argument, Is.EqualTo("PRODUCTION_PALETTE"));
			Assert.That(steps[1].Point, Is.EqualTo(new int2(30, 24)));
			Assert.That(steps[2].Point, Is.EqualTo(new int2(80, 40)));
			Assert.That(steps[3].Point, Is.EqualTo(new int2(80, 40)));
			Assert.That(steps[3].To, Is.EqualTo(new int2(83, 37)));
			Assert.That(steps[3].Text, Is.EqualTo("drag-cell 80 40 83 37"));
			Assert.That(steps[4].Argument, Is.EqualTo("PLACE_CONFIRM"));
			Assert.That(steps[4].Point, Is.Null);
			Assert.That(steps[5].Argument, Is.EqualTo("PRODUCTION_PALETTE"));
			Assert.That(steps[5].Point, Is.EqualTo(new int2(30, 24)));
			Assert.That(steps[5].Text, Is.EqualTo("hold PRODUCTION_PALETTE 30 24"));
		}

		[Test]
		public void APanIsReadWithHowFarItMovesEitherWay()
		{
			var steps = Loaded("pan PLACE_CONFIRM 0 -40, pan PLACE_CONFIRM 35 12").ParsedSteps;

			Assert.That(steps.Select(s => s.Kind), Is.All.EqualTo(InterfaceStepKind.Pan));
			Assert.That(steps[0].Argument, Is.EqualTo("PLACE_CONFIRM"));
			Assert.That(steps[0].Point, Is.Null);
			Assert.That(steps[0].To, Is.EqualTo(new int2(0, -40)));
			Assert.That(steps[1].To, Is.EqualTo(new int2(35, 12)));
			Assert.That(steps[1].Text, Is.EqualTo("pan PLACE_CONFIRM 35 12"));
		}

		[TestCase("pan PLACE_CONFIRM")]
		[TestCase("pan PLACE_CONFIRM 0")]
		[TestCase("pan PLACE_CONFIRM 0 -40 2")]
		public void APanWithoutTwoNumbersIsRejected(string step)
		{
			Assert.That(() => Load(step), Throws.TypeOf<YamlException>().With.Message.Contains("how far to move, in two numbers"));
		}

		[TestCase("pan PLACE_CONFIRM 0 0")]
		[TestCase("pan PLACE_CONFIRM 0 -4.5")]
		[TestCase("pan PLACE_CONFIRM up 40")]
		public void APanThatMovesNowhereOrNotByWholeNumbersIsRejected(string step)
		{
			Assert.That(() => Load(step), Throws.TypeOf<YamlException>().With.Message.Contains("whole numbers, not both 0"));
		}

		[Test]
		public void AKeysStepsAreReadWithTheirKeys()
		{
			var steps = Loaded("key UP, key DOWN, key RETURN").ParsedSteps;

			Assert.That(steps.Select(s => s.Kind), Is.All.EqualTo(InterfaceStepKind.Key));
			Assert.That(steps.Select(s => s.Key), Is.EqualTo(new[] { Keycode.UP, Keycode.DOWN, Keycode.RETURN }));
			Assert.That(steps.Select(s => s.Modifiers), Is.All.EqualTo(Modifiers.None));
			Assert.That(steps[2].Text, Is.EqualTo("key RETURN"));
		}

		[Test]
		public void AKeysStepsAreReadWithTheModifiersThatTheyHold()
		{
			var steps = Loaded("key Meta+COMMA, key Ctrl+Shift+S").ParsedSteps;

			Assert.That(steps.Select(s => s.Key), Is.EqualTo(new[] { Keycode.COMMA, Keycode.S }));
			Assert.That(steps.Select(s => s.Modifiers), Is.EqualTo(new[] { Modifiers.Meta, Modifiers.Ctrl | Modifiers.Shift }));
			Assert.That(steps[0].Text, Is.EqualTo("key Meta+COMMA"));
		}

		// Keycode reads a number as a key's code, and a name only as the enum spells it.
		[TestCase("key up")]
		[TestCase("key 13")]
		[TestCase("key -1")]
		[TestCase("key ENTER_KEY")]
		[TestCase("key UP DOWN")]
		[TestCase("key Meta+")]
		[TestCase("key Meta+comma")]
		[TestCase("key Meta+44")]
		public void AKeyThatTheEngineDoesntNameIsRejected(string step)
		{
			Assert.That(() => Load(step), Throws.TypeOf<YamlException>().With.Message.Contains("as the engine's Keycode does"));
		}

		// Modifiers reads a number as their sum; None holds nothing, and a modifier named twice is a slip.
		[TestCase("key +UP")]
		[TestCase("key meta+UP")]
		[TestCase("key Command+UP")]
		[TestCase("key 8+UP")]
		[TestCase("key None+UP")]
		[TestCase("key Meta+Meta+UP")]
		public void AModifierThatTheEngineDoesntNameOnceIsRejected(string step)
		{
			Assert.That(() => Load(step), Throws.TypeOf<YamlException>().With.Message.Contains("as the engine's Modifiers does"));
		}

		[TestCase("tap PRODUCTION_PALETTE 30")]
		[TestCase("tap PRODUCTION_PALETTE 30 24 1")]
		[TestCase("hold PLACE_CONFIRM 22")]
		[TestCase("hold PLACE_CONFIRM 22 22 22")]
		public void ATapOrHoldWithOneNumberOrMoreThanTwoIsRejected(string step)
		{
			Assert.That(() => Load(step), Throws.TypeOf<YamlException>().With.Message.Contains("if two numbers follow"));
		}

		[Test]
		public void ACursorsCheckIsReadWithItsCellAndCursor()
		{
			var step = Loaded("cursor-cell 81 41 select").ParsedSteps.Single();

			Assert.That(step.Kind, Is.EqualTo(InterfaceStepKind.CursorCell));
			Assert.That(step.Point, Is.EqualTo(new int2(81, 41)));
			Assert.That(step.Argument, Is.EqualTo("select"));
		}

		[TestCase("cursor-cell 81 41")]
		[TestCase("cursor-cell 81 select")]
		[TestCase("cursor-cell 81 41 select default")]
		public void ACursorsCheckWithoutACellAndACursorIsRejected(string step)
		{
			Assert.That(() => Load(step), Throws.TypeOf<YamlException>().With.Message.Contains("a cell, in two numbers, and a cursor"));
		}

		[TestCase("tap-cell 80", "2 numbers")]
		[TestCase("tap-cell 80 40 1", "2 numbers")]
		[TestCase("drag-cell 80 40 83", "4 numbers")]
		[TestCase("drag-cell 80 40 83 37 2", "4 numbers")]
		public void ACellsStepWithTheWrongCountOfNumbersIsRejected(string step, string count)
		{
			Assert.That(() => Load(step), Throws.TypeOf<YamlException>().With.Message.Contains(count));
		}

		[TestCase("tap-cell 80 -1")]
		[TestCase("tap-cell 80 forty")]
		[TestCase("cursor-cell 81 -41 select")]
		[TestCase("drag-cell 80 40 83 3.5")]
		[TestCase("tap PRODUCTION_PALETTE -2 24")]
		[TestCase("hold PLACE_CONFIRM 22 half")]
		public void ANumberThatIsntWholeAndAtLeastZeroIsRejected(string step)
		{
			Assert.That(() => Load(step), Throws.TypeOf<YamlException>().With.Message.Contains("whole numbers of 0 or more"));
		}

		[Test]
		public void AnEmptyListIsRejected()
		{
			Assert.That(() => Load(""), Throws.TypeOf<YamlException>().With.Message.Contains("empty"));
		}

		[TestCase("0")]
		[TestCase("-1")]
		public void AStartTickBelowOneIsRejected(string startTick)
		{
			// The world counts its first tick as 1, so tick 0 never comes.
			Assert.That(() => Load("wait 10", startTick), Throws.TypeOf<YamlException>().With.Message.Contains("StartTick"));
		}

		[TestCase("press DEBUG_BUTTON")]
		[TestCase("Click DEBUG_BUTTON")]
		public void AnUnknownKindIsRejected(string step)
		{
			Assert.That(() => Load(step), Throws.TypeOf<YamlException>().With.Message.Contains("none of"));
		}

		[TestCase("click")]
		[TestCase("wait")]
		[TestCase("key")]
		public void AStepWithNothingToActOnIsRejected(string step)
		{
			Assert.That(() => Load(step), Throws.TypeOf<YamlException>().With.Message.Contains("needs a kind"));
		}

		[TestCase("wait soon")]
		[TestCase("wait -5")]
		[TestCase("wait 1.5")]
		public void AWaitThatIsNoWholeNumberOfMillisecondsIsRejected(string step)
		{
			Assert.That(() => Load(step), Throws.TypeOf<YamlException>().With.Message.Contains("milliseconds"));
		}

		[TestCase("picture ../tab")]
		[TestCase("picture tab/won")]
		[TestCase("picture tab won")]
		[TestCase("picture tab.png")]
		public void APictureNameThatCouldLeaveTheFolderIsRejected(string step)
		{
			Assert.That(() => Load(step), Throws.TypeOf<YamlException>().With.Message.Contains("letters, digits and hyphens"));
		}
	}
}
