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
using OpenRA.Widgets;

namespace OpenRA.Platforms.Metal.Tests
{
	[TestFixture]
	public class FocusedFieldTextTest
	{
		const string AtField = "start 100,500 300x25";

		Widget focus;
		bool windowHasFocus;
		RecordedTextInput textInput;
		FocusedFieldText text;
		Widget field;
		Widget other;

		[SetUp]
		public void SetUp()
		{
			focus = null;
			windowHasFocus = true;
			textInput = new();
			text = new(textInput, () => focus, () => windowHasFocus);

			field = new ContainerWidget { Bounds = new WidgetBounds(100, 500, 300, 25) };
			other = new ContainerWidget { Bounds = new WidgetBounds(100, 600, 300, 25) };
		}

		[Test]
		public void NoFocusTakesNoText()
		{
			text.Update();
			Assert.That(textInput.Take(), Is.Empty);
		}

		[Test]
		public void AFieldGivenTheFocusWithNoPressTakesTextForItsBounds()
		{
			// The lobby's chat field takes the focus as the lobby opens, and takes text from then on.
			focus = field;
			text.Update();
			Assert.That(textInput.Take(), Is.EqualTo(new[] { AtField }));
		}

		[Test]
		public void AFieldThatKeepsTheFocusTakesTextOnce()
		{
			focus = field;
			text.Update();
			text.Update();
			Assert.That(textInput.Take(), Is.EqualTo(new[] { AtField }));
		}

		[Test]
		public void LosingTheFocusStopsTextOnce()
		{
			focus = field;
			text.Update();
			focus = null;
			text.Update();
			text.Update();
			Assert.That(textInput.Take(), Is.EqualTo(new[] { AtField, "stop" }));
		}

		[Test]
		public void TheFocusMovingToAnotherFieldTakesTextForThatOne()
		{
			focus = field;
			text.Update();
			focus = other;
			text.Update();
			Assert.That(textInput.Take(), Is.EqualTo(new[] { AtField, "start 100,600 300x25" }));
		}

		[Test]
		public void AFieldThatMovesTakesTextWhereItIsNow()
		{
			focus = field;
			text.Update();
			field.Bounds = new WidgetBounds(120, 450, 300, 25);
			text.Update();
			Assert.That(textInput.Take(), Is.EqualTo(new[] { AtField, "start 120,450 300x25" }));
		}

		[Test]
		public void AFocusedFieldThatIsHiddenTakesNoText()
		{
			// The compact lobby hides its chat, whose field keeps the focus that the lobby gave it as it opened.
			var chat = new ContainerWidget { IsVisible = () => false };
			chat.AddChild(field);
			focus = field;
			text.Update();
			Assert.That(textInput.Take(), Is.Empty);
		}

		[Test]
		public void HidingTheFieldStopsTextAndShowingItTakesTextAgain()
		{
			var shown = true;
			var chat = new ContainerWidget { IsVisible = () => shown };
			chat.AddChild(field);
			focus = field;
			text.Update();
			shown = false;
			text.Update();
			shown = true;
			text.Update();
			Assert.That(textInput.Take(), Is.EqualTo(new[] { AtField, "stop", AtField }));
		}

		[Test]
		public void TheWindowLosingTheKeyboardStopsTextAndTakingItBackStartsItAgainOnce()
		{
			// A Mac's SDL would start the text that it was taking anew as the window becomes key again, at its corner.
			focus = field;
			text.Update();
			windowHasFocus = false;
			text.Update();
			text.Update();
			windowHasFocus = true;
			text.Update();
			text.Update();
			Assert.That(textInput.Take(), Is.EqualTo(new[] { AtField, "stop", AtField }));
		}

		[Test]
		public void TheWindowTakingTheKeyboardBackWithNoFieldTakesNoText()
		{
			windowHasFocus = false;
			text.Update();
			windowHasFocus = true;
			text.Update();
			Assert.That(textInput.Take(), Is.Empty);
		}

		[Test]
		public void TheWindowTakingTheKeyboardBackWithinAFrameTakesTextAgainWithTheFieldsPlace()
		{
			// SDL starts its text anew as the window comes back, with its caret at the window's corner.
			focus = field;
			text.Update();
			text.TakeTextAgain();
			text.Update();
			text.Update();
			Assert.That(textInput.Take(), Is.EqualTo(new[] { AtField, AtField }));
		}

		[Test]
		public void TakingTextAgainWithNoFieldTakesNone()
		{
			text.TakeTextAgain();
			text.Update();
			focus = field;
			text.Update();
			text.Update();
			Assert.That(textInput.Take(), Is.EqualTo(new[] { AtField }));
		}

		[Test]
		public void TakingTextAgainWhileTheWindowIsAwayStartsItOnceAsTheWindowComesBack()
		{
			focus = field;
			text.Update();
			text.TakeTextAgain();
			windowHasFocus = false;
			text.Update();
			windowHasFocus = true;
			text.Update();
			text.Update();
			Assert.That(textInput.Take(), Is.EqualTo(new[] { AtField, "stop", AtField }));
		}

		[Test]
		public void AFieldFocusedWhileTheWindowIsAwayTakesTextOnlyAsTheWindowComesBack()
		{
			// The lobby may open while the game is behind another app.
			windowHasFocus = false;
			focus = field;
			text.Update();
			windowHasFocus = true;
			text.Update();
			Assert.That(textInput.Take(), Is.EqualTo(new[] { AtField }));
		}

		[Test]
		public void TheWindowGoingAwayStopsTextOnceWhateverTheFocusDoesMeanwhile()
		{
			focus = field;
			text.Update();
			windowHasFocus = false;
			text.Update();
			focus = other;
			text.Update();
			focus = null;
			text.Update();
			Assert.That(textInput.Take(), Is.EqualTo(new[] { AtField, "stop" }));
		}

		[Test]
		public void TheWindowComingBackWhileTheFocusedFieldIsHiddenTakesTextOnlyOnceItShows()
		{
			var shown = false;
			var chat = new ContainerWidget { IsVisible = () => shown };
			chat.AddChild(field);
			focus = field;
			windowHasFocus = false;
			text.Update();
			windowHasFocus = true;
			text.Update();
			shown = true;
			text.Update();
			Assert.That(textInput.Take(), Is.EqualTo(new[] { AtField }));
		}

		[Test]
		public void AFieldInAPanelTakesTextWhereItIsDrawn()
		{
			var panel = new ContainerWidget { Bounds = new WidgetBounds(20, 30, 800, 600) };
			panel.AddChild(field);
			focus = field;
			text.Update();
			Assert.That(textInput.Take(), Is.EqualTo(new[] { "start 120,530 300x25" }));
		}

		[Test]
		public void AFieldWhosePanelMovesTakesTextWhereItIsDrawnNow()
		{
			var panel = new ContainerWidget { Bounds = new WidgetBounds(20, 30, 800, 600) };
			panel.AddChild(field);
			focus = field;
			text.Update();
			panel.Bounds = new WidgetBounds(40, 30, 800, 600);
			text.Update();
			Assert.That(textInput.Take(), Is.EqualTo(new[] { "start 120,530 300x25", "start 140,530 300x25" }));
		}
	}
}
