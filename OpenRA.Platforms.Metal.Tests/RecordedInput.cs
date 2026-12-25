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

namespace OpenRA.Platforms.Metal.Tests
{
	/// <summary>
	/// An input handler that writes down what it is given, each input as a short phrase, so that a test can compare
	/// what a gesture gave with what it should give:
	///   "move none 10,20 by 0,0"   a move with no button held, to 10,20, by 0,0 since the location given before;
	///   "move left 30,20 by 20,0"  the same with the left button held;
	///   "down left 10,20 x1"       the left button down at 10,20, the first tap of a series;
	///   "up right 15,20 x1"        the right button up at 15,20;
	///   "scroll 2 at 15,20"        two mouse-wheel steps up at 15,20;
	///   "scroll 0 at 15,20 by 0,-7.5"  a scroll at 15,20 that carries a distance, here 7.5 up, and no step;
	///   "key down MENU x1"         the context-menu key down.
	/// Modifiers other than none are added at the end, as in "down left 10,20 x1 with Shift".
	/// </summary>
	sealed class RecordedInput : IInputHandler
	{
		readonly List<string> inputs = new();

		/// <summary>What has been given since the last call, which it forgets.</summary>
		public string[] Take()
		{
			var taken = inputs.ToArray();
			inputs.Clear();
			return taken;
		}

		void IInputHandler.ModifierKeys(Modifiers mods) { }

		void IInputHandler.OnTextInput(string text) { }

		void IInputHandler.OnKeyInput(KeyInput input)
		{
			var phrase = $"key {Word(input.Event)} {input.Key} x{input.MultiTapCount}";
			inputs.Add(WithModifiers(phrase, input.Modifiers));
		}

		void IInputHandler.OnMouseInput(MouseInput input)
		{
			var at = $"{input.Location.X},{input.Location.Y}";
			var phrase = input.Event switch
			{
				MouseInputEvent.Move => $"move {Word(input.Button)} {at} by {input.Delta.X},{input.Delta.Y}",
				MouseInputEvent.Scroll => $"scroll {input.Delta.Y} at {at}{Distance(input.ScrollDistance)}",
				_ => $"{Word(input.Event)} {Word(input.Button)} {at} x{input.MultiTapCount}",
			};

			inputs.Add(WithModifiers(phrase, input.Modifiers));
		}

		static string Word(object value) => value.ToString().ToLowerInvariant();

		static string Distance(float2 distance) => distance == float2.Zero ? ""
			: FormattableString.Invariant($" by {distance.X},{distance.Y}");

		static string WithModifiers(string phrase, Modifiers modifiers) =>
			modifiers == Modifiers.None ? phrase : $"{phrase} with {modifiers}";
	}
}
