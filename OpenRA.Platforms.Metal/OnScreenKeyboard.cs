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
		/// <summary>Takes text for a field with these bounds, in the UI's units, and keeps the keyboard clear of it.</summary>
		void Start(Rectangle field);

		/// <summary>Takes no more text.</summary>
		void Stop();
	}

	/// <summary>
	/// Hands every input on to the engine, and raises iOS's keyboard only for a press that a text field took: one that
	/// lands inside the widget which has the keyboard's focus once the engine has handled the press
	/// (docs/design/touch-input.md). A press anywhere else lowers the keyboard, and so does that widget's losing the
	/// focus. The engine gives a text field the focus with no press too, as the lobby's chat field takes it when the
	/// lobby opens, and a keyboard that came up then would cover half of an iPhone's screen.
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

		/// <summary>Once a frame, after its input: lowers the keyboard if the widget that it came up for lost the focus.</summary>
		public void Update()
		{
			if (raisedFor != null && keyboardFocus() != raisedFor)
				Lower();
		}

		void IInputHandler.ModifierKeys(Modifiers mods) => Engine.ModifierKeys(mods);

		void IInputHandler.OnKeyInput(KeyInput input) => Engine.OnKeyInput(input);

		void IInputHandler.OnTextInput(string text) => Engine.OnTextInput(text);

		void IInputHandler.OnMouseInput(MouseInput input)
		{
			Engine.OnMouseInput(input);
			if (input.Event == MouseInputEvent.Down)
				Pressed(input.Location);
		}

		void Pressed(int2 location)
		{
			var focused = keyboardFocus();
			if (focused != null && focused.RenderBounds.Contains(location))
			{
				// Again for a field whose keyboard is up already: iOS's return key lowers it without a word to the engine.
				raisedFor = focused;
				textInput.Start(focused.RenderBounds);
			}
			else if (raisedFor != null)
				Lower();
		}

		void Lower()
		{
			raisedFor = null;
			textInput.Stop();
		}
	}
}
