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
using System.Runtime.InteropServices;
using ObjCRuntime;
using OpenRA.Mods.YR.Traits;
using SDL2;

namespace OpenRA.Ios
{
	// The app's life cycle on iOS (docs/design/ios-port.md): a single-player game is saved and paused as the app leaves the
	// screen, goes on as it returns, and is resumed at the next start if iOS ended the app in the background. The world
	// trait ResumableGame does the game's part.
	static class Lifecycle
	{
		// SDL keeps the native pointer made from this delegate for as long as the app runs, so the delegate must live as long.
		static readonly SDL.SDL_EventFilter WatchCallback = Watch;

		// Before the engine starts. Unless the launch arguments start a game of their own, a game that iOS ended the app with
		// is resumed once the menu's map has loaded, at the tick after it, as the Load menu would load it. The engine drops
		// what was asked of its ticks before the mod loaded, but not who waits for the menu's map.
		public static void Start(bool launchStartsAGame)
		{
			SDL.SDL_AddEventWatch(WatchCallback, IntPtr.Zero);
			if (!launchStartsAGame)
				Game.OnShellmapLoaded += ResumeOnce;
		}

		// The menu's map loads again whenever a game ends; only the first time is the app's start.
		static void ResumeOnce()
		{
			Game.OnShellmapLoaded -= ResumeOnce;
			Game.RunAfterTick(() => ResumableGame.ResumeInterruptedGame(Game.ModData));
		}

		// SDL calls a watch as it queues each event. It queues the app's events inside UIKit's own calls to the app, on the main
		// thread, so the background time is asked for before UIKit lets iOS suspend the app. The game's loop, which goes on
		// until then, does the rest at its next tick.
		[MonoPInvokeCallback(typeof(SDL.SDL_EventFilter))]
		static int Watch(IntPtr userdata, IntPtr sdlEvent)
		{
			// Every SDL event starts with its type.
			switch ((SDL.SDL_EventType)Marshal.ReadInt32(sdlEvent))
			{
				case SDL.SDL_EventType.SDL_APP_WILLENTERBACKGROUND:
					Services.BeginBackgroundWork();
					Game.RunAfterTick(Leave);
					break;

				case SDL.SDL_EventType.SDL_APP_DIDENTERFOREGROUND:
					Game.RunAfterTick(Return);
					break;
			}

			// SDL ignores what a watch returns.
			return 1;
		}

		static void Leave()
		{
			var game = ResumableGame.Current;
			if (game == null || !game.Leave(Services.EndBackgroundWork))
				Services.EndBackgroundWork();
		}

		static void Return()
		{
			ResumableGame.Current?.Return();

			// In case the save never came: the time is iOS's to take back once the app is in front.
			Services.EndBackgroundWork();
		}
	}
}
