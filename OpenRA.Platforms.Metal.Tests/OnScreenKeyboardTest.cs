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
using NUnit.Framework;
using OpenRA.Primitives;
using OpenRA.Widgets;

namespace OpenRA.Platforms.Metal.Tests
{
	[TestFixture]
	public class OnScreenKeyboardTest
	{
		Widget focus;
		RecordedInput recorded;
		RecordedTextInput textInput;
		Engine engine;
		OnScreenKeyboard keyboard;
		Widget field;
		Widget other;

		[SetUp]
		public void SetUp()
		{
			focus = null;
			recorded = new();
			textInput = new();
			engine = new(recorded, widget => focus = widget);
			keyboard = new(textInput, () => focus) { Engine = engine };

			field = new ContainerWidget { Bounds = new WidgetBounds(100, 500, 300, 25) };
			other = new ContainerWidget { Bounds = new WidgetBounds(100, 600, 300, 25) };
		}

		[Test]
		public void EveryInputIsHandedOnInOrder()
		{
			IInputHandler handler = keyboard;
			handler.OnKeyInput(new KeyInput { Event = KeyInputEvent.Down, Key = Keycode.A, MultiTapCount = 1 });
			Give(MouseInputEvent.Move, 10, 20);
			Press(10, 20);
			Give(MouseInputEvent.Up, 10, 20);
			Give(MouseInputEvent.Scroll, 10, 20);

			Assert.That(recorded.Take(), Is.EqualTo(new[]
			{
				"key down A x1",
				"move none 10,20 by 0,0",
				"down left 10,20 x1",
				"up left 10,20 x1",
				"scroll 2 at 10,20"
			}));
			Assert.That(textInput.Take(), Is.Empty);
		}

		[Test]
		public void AFieldGivenTheFocusWithNoPressRaisesNothing()
		{
			focus = field;
			keyboard.Update();
			Assert.That(textInput.Take(), Is.Empty);
		}

		[Test]
		public void APressOnTheFocusedFieldRaisesTheKeyboardForIt()
		{
			focus = field;
			Press(150, 510);
			Assert.That(textInput.Take(), Is.EqualTo(new[] { "start 100,500 300x25" }));
		}

		[Test]
		public void APressThatGivesAFieldTheFocusRaisesTheKeyboard()
		{
			engine.Takes = field;
			Press(150, 510);
			Assert.That(textInput.Take(), Is.EqualTo(new[] { "start 100,500 300x25" }));
			Assert.That(focus, Is.SameAs(field));
		}

		[Test]
		public void APressElsewhereLowersTheKeyboard()
		{
			focus = field;
			Press(150, 510);
			textInput.Take();
			Press(50, 50);
			Assert.That(textInput.Take(), Is.EqualTo(new[] { "stop" }));
		}

		[Test]
		public void APressElsewhereWhileTheKeyboardIsDownDoesNothing()
		{
			focus = field;
			Press(50, 50);
			Assert.That(textInput.Take(), Is.Empty);
		}

		[Test]
		public void LosingTheFocusLowersTheKeyboard()
		{
			focus = field;
			Press(150, 510);
			textInput.Take();
			focus = null;
			keyboard.Update();
			Assert.That(textInput.Take(), Is.EqualTo(new[] { "stop" }));
			keyboard.Update();
			Assert.That(textInput.Take(), Is.Empty);
		}

		[Test]
		public void TheFocusMovingToAnotherWidgetLowersTheKeyboard()
		{
			focus = field;
			Press(150, 510);
			textInput.Take();
			focus = other;
			keyboard.Update();
			Assert.That(textInput.Take(), Is.EqualTo(new[] { "stop" }));
		}

		[Test]
		public void AnotherPressOnTheFieldRaisesTheKeyboardAgain()
		{
			focus = field;
			Press(150, 510);
			textInput.Take();
			Press(160, 512);
			Assert.That(textInput.Take(), Is.EqualTo(new[] { "start 100,500 300x25" }));
		}

		[Test]
		public void MovesReleasesAndScrollsRaiseAndLowerNothing()
		{
			focus = field;
			Give(MouseInputEvent.Move, 150, 510);
			Give(MouseInputEvent.Up, 150, 510);
			Give(MouseInputEvent.Scroll, 150, 510);
			Assert.That(textInput.Take(), Is.Empty);

			Press(150, 510);
			textInput.Take();
			Give(MouseInputEvent.Move, 50, 50);
			Give(MouseInputEvent.Up, 50, 50);
			Give(MouseInputEvent.Scroll, 50, 50);
			Assert.That(textInput.Take(), Is.Empty);
		}

		[Test]
		public void APressWithNoFocusDoesNothing()
		{
			Press(150, 510);
			Assert.That(textInput.Take(), Is.Empty);
			keyboard.Update();
			Assert.That(textInput.Take(), Is.Empty);
		}

		[Test]
		public void APressOnAnotherFieldThatTakesTheFocusRaisesItForThatOne()
		{
			focus = field;
			Press(150, 510);
			textInput.Take();
			engine.Takes = other;
			Press(150, 610);
			Assert.That(textInput.Take(), Is.EqualTo(new[] { "start 100,600 300x25" }));
			keyboard.Update();
			Assert.That(textInput.Take(), Is.Empty);
		}

		[Test]
		public void AReleaseThatGivesAFieldTheFocusRaisesTheKeyboard()
		{
			engine.TakesAtRelease = field;
			Press(150, 510);
			Assert.That(textInput.Take(), Is.Empty);
			Give(MouseInputEvent.Up, 150, 510);
			Assert.That(textInput.Take(), Is.EqualTo(new[] { "start 100,500 300x25" }));
			keyboard.Update();
			Assert.That(textInput.Take(), Is.Empty);
		}

		[Test]
		public void AReleaseThatFocusesAFieldElsewhereRaisesNothing()
		{
			engine.FocusedByRelease = field;
			Press(50, 50);
			Give(MouseInputEvent.Up, 50, 50);
			Assert.That(focus, Is.SameAs(field));
			Assert.That(textInput.Take(), Is.Empty);
		}

		[Test]
		public void AReleaseOnAFieldThatHadTheFocusRaisesNothing()
		{
			focus = field;
			Press(50, 50);
			Give(MouseInputEvent.Up, 150, 510);
			Assert.That(textInput.Take(), Is.Empty);
		}

		[Test]
		public void AMoveThatGivesAFieldTheFocusRaisesTheKeyboard()
		{
			engine.TakesAtMove = field;
			Press(150, 510);
			Assert.That(textInput.Take(), Is.Empty);
			Give(MouseInputEvent.Move, 180, 510);
			Assert.That(textInput.Take(), Is.EqualTo(new[] { "start 100,500 300x25" }));
			Give(MouseInputEvent.Up, 180, 510);
			Assert.That(textInput.Take(), Is.Empty);
		}

		[Test]
		public void AKeyThatGivesAFieldTheFocusRaisesTheKeyboard()
		{
			engine.FocusedByKey = field;
			PressKey();
			Assert.That(textInput.Take(), Is.EqualTo(new[] { "start 100,500 300x25" }));
			keyboard.Update();
			Assert.That(textInput.Take(), Is.Empty);
		}

		[Test]
		public void AKeyThatLeavesTheFocusWhereItWasRaisesNothing()
		{
			focus = field;
			PressKey();
			Assert.That(textInput.Take(), Is.Empty);
		}

		[Test]
		public void AKeyThatTakesTheFocusAwayLowersTheKeyboardOnlyOnce()
		{
			focus = field;
			Press(150, 510);
			Assert.That(textInput.Take(), Is.EqualTo(new[] { "start 100,500 300x25" }));
			engine.KeyTakesFocusAway = true;
			PressKey();
			Assert.That(focus, Is.Null);
			Assert.That(textInput.Take(), Is.Empty);
			keyboard.Update();
			Assert.That(textInput.Take(), Is.EqualTo(new[] { "stop" }));
		}

		[Test]
		public void AKeyThatMovesTheFocusToAnotherFieldRaisesItForThatOne()
		{
			focus = field;
			Press(150, 510);
			textInput.Take();
			engine.FocusedByKey = other;
			PressKey();
			Assert.That(textInput.Take(), Is.EqualTo(new[] { "start 100,600 300x25" }));
			keyboard.Update();
			Assert.That(textInput.Take(), Is.Empty);
		}

		[Test]
		public void APressWhereAFocusedFieldIsHiddenRaisesNothing()
		{
			// The compact lobby hides its chat, whose field keeps the focus that the lobby gave it as it opened.
			var chat = new ContainerWidget { IsVisible = () => false };
			chat.AddChild(field);
			focus = field;
			Press(150, 510);
			Assert.That(textInput.Take(), Is.Empty);
		}

		[Test]
		public void AKeyThatGivesAHiddenFieldTheFocusRaisesNothing()
		{
			field.IsVisible = () => false;
			engine.FocusedByKey = field;
			PressKey();
			Assert.That(textInput.Take(), Is.Empty);
		}

		[Test]
		public void HidingTheFieldLowersTheKeyboard()
		{
			// A foldable iPhone that closes over the lobby's chat as it is typed in hides the chat.
			var shown = true;
			var chat = new ContainerWidget { IsVisible = () => shown };
			chat.AddChild(field);
			focus = field;
			Press(150, 510);
			textInput.Take();
			shown = false;
			keyboard.Update();
			Assert.That(textInput.Take(), Is.EqualTo(new[] { "stop" }));
			keyboard.Update();
			Assert.That(textInput.Take(), Is.Empty);
		}

		void Press(int x, int y)
		{
			IInputHandler handler = keyboard;
			handler.OnMouseInput(
				new MouseInput(MouseInputEvent.Down, MouseButton.Left, new int2(x, y), int2.Zero, Modifiers.None, 1));
		}

		void PressKey()
		{
			IInputHandler handler = keyboard;
			handler.OnKeyInput(new KeyInput { Event = KeyInputEvent.Down, Key = Keycode.RETURN, MultiTapCount = 1 });
		}

		/// <summary>A move with no button held, the left button's up, or two mouse-wheel steps up.</summary>
		void Give(MouseInputEvent e, int x, int y)
		{
			IInputHandler handler = keyboard;
			var button = e == MouseInputEvent.Up ? MouseButton.Left : MouseButton.None;
			var delta = e == MouseInputEvent.Scroll ? new int2(0, 2) : int2.Zero;
			var tapCount = e == MouseInputEvent.Up ? 1 : 0;
			handler.OnMouseInput(new MouseInput(e, button, new int2(x, y), delta, Modifiers.None, tapCount));
		}

		sealed class RecordedTextInput : ITextInput
		{
			readonly List<string> calls = new();

			public string[] Take()
			{
				var taken = calls.ToArray();
				calls.Clear();
				return taken;
			}

			void ITextInput.Start(Rectangle field) =>
				calls.Add($"start {field.X},{field.Y} {field.Width}x{field.Height}");

			void ITextInput.Stop() => calls.Add("stop");
		}

		/// <summary>Hands every input on, and gives the keyboard's focus as the widgets in its fields take it.</summary>
		sealed class Engine : IInputHandler
		{
			readonly IInputHandler recorded;
			readonly Action<Widget> giveFocus;

			/// <summary>A widget that takes the keyboard's focus when it is pressed, as a text field does.</summary>
			public Widget Takes;

			/// <summary>A widget that a release on it gives the focus: a field in a list that holds its presses back.</summary>
			public Widget TakesAtRelease;

			/// <summary>A widget that every release gives the focus, as a button that opens a panel with a field does.</summary>
			public Widget FocusedByRelease;

			/// <summary>A widget that a move onto it gives the focus: a field that a drag across a list hands a press.</summary>
			public Widget TakesAtMove;

			/// <summary>A widget that every key gives the focus, as the chat key does.</summary>
			public Widget FocusedByKey;

			/// <summary>Whether every key takes the focus away, as Escape does in a field.</summary>
			public bool KeyTakesFocusAway;

			public Engine(IInputHandler recorded, Action<Widget> giveFocus)
			{
				this.recorded = recorded;
				this.giveFocus = giveFocus;
			}

			void IInputHandler.ModifierKeys(Modifiers mods) => recorded.ModifierKeys(mods);

			void IInputHandler.OnKeyInput(KeyInput input)
			{
				if (KeyTakesFocusAway)
					giveFocus(null);
				else if (FocusedByKey != null)
					giveFocus(FocusedByKey);

				recorded.OnKeyInput(input);
			}

			void IInputHandler.OnTextInput(string text) => recorded.OnTextInput(text);

			void IInputHandler.OnMouseInput(MouseInput input)
			{
				var taker = input.Event switch
				{
					MouseInputEvent.Down => Takes,
					MouseInputEvent.Up => TakesAtRelease,
					MouseInputEvent.Move => TakesAtMove,
					_ => null
				};

				if (taker != null && taker.RenderBounds.Contains(input.Location))
					giveFocus(taker);

				if (input.Event == MouseInputEvent.Up && FocusedByRelease != null)
					giveFocus(FocusedByRelease);

				recorded.OnMouseInput(input);
			}
		}
	}
}
