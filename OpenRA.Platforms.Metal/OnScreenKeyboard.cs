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
using OpenRA.Primitives;
using OpenRA.Widgets;

namespace OpenRA.Platforms.Metal
{
	/// <summary>Text input as SDL takes it, which shows iOS's keyboard while it runs.</summary>
	interface ITextInput
	{
		/// <summary>Takes text for a field with these bounds, in the UI's units; the keyboard keeps clear of it.</summary>
		void Start(Rectangle field);

		/// <summary>Takes no more text.</summary>
		void Stop();
	}

	/// <summary>
	/// Hands every input on to the engine, and raises iOS's keyboard only for a field that a touch or a key gave the
	/// keyboard's focus (docs/design/touch-input.md), once the engine has handled the input:
	/// - a press that lands inside the widget which has the focus;
	/// - a release or a move that gives the focus to a widget it lands inside: a list that a finger drags holds a
	///   press on its items back, and gives it to the item with the release, or with a move across the list
	///   (engine patch 0131);
	/// - a key that gives a widget the focus, as the chat key does. Keys come from a hardware keyboard, with which iOS
	///   shows no keyboard of its own, so this lets what is typed reach the field.
	/// A press anywhere else lowers the keyboard, and so does that widget's losing the focus or ceasing to show.
	/// The engine gives a text field the focus by itself too, as the lobby's chat field takes it when the lobby
	/// opens, and a keyboard that came up then would cover half of an iPhone's screen. A field keeps the focus
	/// while the layout hides it, as a compact screen hides the lobby's chat, so it raises the keyboard only while
	/// it shows.
	/// </summary>
	sealed class OnScreenKeyboard : IInputHandler
	{
		readonly ITextInput textInput;
		readonly Func<Widget> keyboardFocus;

		// The widget that the keyboard was raised for, while it is up.
		Widget raisedFor;

		public OnScreenKeyboard(ITextInput textInput, Func<Widget> keyboardFocus)
		{
			this.textInput = textInput;
			this.keyboardFocus = keyboardFocus;
		}

		/// <summary>The engine's handler of the frame's input, which every input is handed on to.</summary>
		public IInputHandler Engine { get; set; }

		/// <summary>Once a frame, after its input: lowers the keyboard if its widget lost the focus or hides.</summary>
		public void Update()
		{
			if (raisedFor != null && (keyboardFocus() != raisedFor || !Shows(raisedFor)))
				Lower();
		}

		void IInputHandler.ModifierKeys(Modifiers mods) => Engine.ModifierKeys(mods);

		void IInputHandler.OnKeyInput(KeyInput input)
		{
			var focusBefore = keyboardFocus();
			Engine.OnKeyInput(input);
			var focused = keyboardFocus();
			if (focused != null && focused != focusBefore && Shows(focused))
				Raise(focused);
		}

		void IInputHandler.OnTextInput(string text) => Engine.OnTextInput(text);

		void IInputHandler.OnMouseInput(MouseInput input)
		{
			var focusBefore = keyboardFocus();
			Engine.OnMouseInput(input);
			var focused = keyboardFocus();
			var onFocused = focused != null && Shows(focused) && focused.RenderBounds.Contains(input.Location);
			if (input.Event == MouseInputEvent.Down)
			{
				if (onFocused)
					Raise(focused);
				else if (raisedFor != null)
					Lower();
			}
			else if (onFocused && focused != focusBefore)
				Raise(focused);
		}

		// Again for a field whose keyboard is up already: iOS's return key lowers it without telling this.
		void Raise(Widget field)
		{
			raisedFor = field;
			textInput.Start(field.RenderBounds);
		}

		void Lower()
		{
			raisedFor = null;
			textInput.Stop();
		}

		// A widget shows only while all of its parents do: the layout hides a container, not the field inside it.
		static bool Shows(Widget widget)
		{
			for (var shown = widget; shown != null; shown = shown.Parent)
				if (!shown.IsVisible())
					return false;

			return true;
		}
	}
}
