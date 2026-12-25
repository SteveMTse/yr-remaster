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
	/// <summary>
	/// Takes text on a desktop while the window has the keyboard and a widget that shows has its focus, for that
	/// widget's bounds (D-262). A focus that the engine gives by itself counts as well: the lobby's chat field takes it
	/// as the lobby opens, and takes text from then on, as it always has.
	/// </summary>
	sealed class FocusedFieldText
	{
		readonly ITextInput textInput;
		readonly Func<Widget> keyboardFocus;
		readonly Func<bool> windowHasFocus;

		// The widget that text is taken for, and its bounds as it was started, while text is taken.
		Widget textWidget;
		Rectangle textBounds;
		bool startAgain;

		public FocusedFieldText(ITextInput textInput, Func<Widget> keyboardFocus, Func<bool> windowHasFocus)
		{
			this.textInput = textInput;
			this.keyboardFocus = keyboardFocus;
			this.windowHasFocus = windowHasFocus;
		}

		/// <summary>
		/// Once a frame, after its input. No text is taken while the window is away: as the window takes the keyboard
		/// back, a Mac's SDL would start any text that it was taking anew, with its caret at the window's corner until the
		/// frame's end. So the text starts here, with the field's place, and again for a field that moves.
		/// </summary>
		public void Update()
		{
			var focused = keyboardFocus();
			if (windowHasFocus() && focused != null && focused.Shows())
			{
				var bounds = focused.RenderBounds;
				if (focused != textWidget || bounds != textBounds || startAgain)
				{
					textWidget = focused;
					textBounds = bounds;
					textInput.Start(bounds);
				}
			}
			else if (textWidget != null)
			{
				textWidget = null;
				textInput.Stop();
			}

			startAgain = false;
		}

		/// <summary>
		/// SDL may have started the text anew, at the window's corner, or the field's place in the window's points may
		/// have moved: the next update that takes text starts it again, with the field's place.
		/// </summary>
		public void TakeTextAgain() => startAgain = true;
	}
}
