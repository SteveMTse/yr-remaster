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
using SDL2;

namespace OpenRA.Platforms.Metal.Tests
{
	[TestFixture]
	public class DesktopWindowTest
	{
		static bool TakesTheKeyboardBack(SDL.SDL_WindowEventID windowEvent)
		{
			var e = new SDL.SDL_Event { type = SDL.SDL_EventType.SDL_WINDOWEVENT };
			e.window.windowEvent = windowEvent;
			return DesktopWindow.TakesTheKeyboardBack(e);
		}

		[Test]
		public void TheWindowTakingTheKeyboardBackHasTheTextTakenAgain()
		{
			Assert.That(TakesTheKeyboardBack(SDL.SDL_WindowEventID.SDL_WINDOWEVENT_FOCUS_GAINED), Is.True);
		}

		[Test]
		public void TheWindowLosingTheKeyboardLeavesTheTextToTheNextUpdate()
		{
			Assert.That(TakesTheKeyboardBack(SDL.SDL_WindowEventID.SDL_WINDOWEVENT_FOCUS_LOST), Is.False);
		}

		[Test]
		public void OtherEventsLeaveTheTextAsItIs()
		{
			Assert.That(TakesTheKeyboardBack(SDL.SDL_WindowEventID.SDL_WINDOWEVENT_ENTER), Is.False);

			// An event's kinds share its bytes, so only its type says that it is the window's.
			var key = new SDL.SDL_Event { type = SDL.SDL_EventType.SDL_KEYDOWN };
			key.window.windowEvent = SDL.SDL_WindowEventID.SDL_WINDOWEVENT_FOCUS_GAINED;
			Assert.That(DesktopWindow.TakesTheKeyboardBack(key), Is.False);
		}
	}
}
