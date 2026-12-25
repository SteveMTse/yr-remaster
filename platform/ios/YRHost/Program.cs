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
using System.IO;
using System.Linq;
using System.Reflection;
using Eluant;
using ObjCRuntime;
using OpenAL;
using OpenRA.Mods.Cnc.Traits;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.Common.Widgets;
using OpenRA.Mods.RA2.Traits;
using OpenRA.Mods.YR.Installer;
using OpenRA.Mods.YR.Widgets.Logic;
using OpenRA.Platforms.Default;
using OpenRA.Platforms.Metal;
using OpenRA.Primitives;
using SDL2;

namespace OpenRA.Ios
{
	// On iOS, SDL runs the app's UIKit life cycle: Main hands the app over to it, and SDL calls RunGame on the main thread
	// once the app has launched. The game then runs its own loop there, as it does on the Mac. The host calls no Apple API
	// of its own: what it needs to know of the system it asks .NET and SDL (D-257).
	static class Program
	{
		// Wenbo's pick of the chrome's scale on an iPad (D-282).
		const string TabletUIScaleArgument = "Graphics.UIScale=1.25";

		// SDL keeps the native pointer made from this delegate for as long as the app runs, so the delegate must live as long.
		static readonly SDL.SDL_main_func RunGameCallback = RunGame;

		// Arguments that the app was launched with, each as --app-arg=VALUE, which is all that .NET's iOS runtime hands
		// Main (platform/ios/run-simulator.sh): the engine's settings and launch arguments, which take precedence over the
		// host's.
		static string[] launchArguments;

		static int Main(string[] args)
		{
			launchArguments = args;

			// Before the first call into any of the native libraries, which SDL_UIKitRunApp is.
			NativeLibraries.Install(new[]
			{
				typeof(SDL).Assembly,
				typeof(AL10).Assembly,
				typeof(LuaRuntime).Assembly,
				typeof(DefaultPlatform).Assembly,
				typeof(MetalPlatform).Assembly,
				typeof(Program).Assembly,
			});

			return SDL.SDL_UIKitRunApp(0, IntPtr.Zero, RunGameCallback);
		}

		[MonoPInvokeCallback(typeof(SDL.SDL_main_func))]
		static int RunGame(int argc, IntPtr argv)
		{
			// As the engine's launcher does: a fatal error is written to the exception log.
			AppDomain.CurrentDomain.UnhandledException += (_, e) => ExceptionHandler.HandleFatalError((Exception)e.ExceptionObject);

			RunStatus status;
			try
			{
				// The bundle is read only. The app's Documents folder holds the content, settings, logs and saves, and the
				// Finder shows it when the device is connected. It comes first, so that an error of the steps below is
				// logged there too; the engine then refuses Engine.SupportDir among the launch arguments.
				Platform.OverrideSupportDir(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments));

				// The engine would load these from files, which iOS doesn't run (D-252).
				Platform.BuiltInAssemblies = AssembliesOf(
					typeof(MobileInfo),
					typeof(ChronoshiftableInfo),
					typeof(CarrierChildInfo),
					typeof(GameFolderSourceResolver),
					typeof(MetalPlatform));

				StartServices();
				Lifecycle.Start(launchStartsAGame: launchArguments.Any(a => a.StartsWith("Launch.", StringComparison.Ordinal)));
				PerformanceLog.Start(launchArguments);
				var screen = LandscapeScreenSize();

				// A touch screen has no pointer that hovers. SDL leaves the mouse where the last touch was, at first in the
				// top-left corner, and the engine would scroll the map towards the edge it rests on for as long as it stays.
				// The gestures stand for the classic mouse style's clicks, a right-button drag that moves the view as far as
				// the fingers go, and a wheel that zooms without a key (docs/design/touch-input.md). They are given at every
				// launch, so that a change in the settings menu can't break a gesture. The UI takes the touch layout
				// (docs/design/ios-layouts.md).
				var args = new List<string>
				{
					"Game.Mod=yr", "Game.Platform=Metal", $"Graphics.FullscreenSize={screen.Width},{screen.Height}",
					"Game.ViewportEdgeScroll=False", "Game.UseClassicMouseStyle=True",
					"Game.UseAlternateScrollButton=False", "Game.MouseScroll=Standard", "Game.ZoomModifier=None",
					"Graphics.TouchLayout=True",
				};

				// An iPad's chrome starts at Wenbo's pick of its scale, asked for only before the engine has saved
				// any settings (in the file that Game.InitializeSettings reads), so that the settings menu can change
				// it. The engine drops a scale above 1 that leaves the safe area, divided by it, under 1024 by 720
				// points, as on the iPads smaller than 13 inches. An iPhone's screen, at the engine's scale of 1, is
				// compact, and its chrome keeps that scale (docs/design/adaptive-ui.md).
				var settingsSaved = File.Exists(Path.Combine(Platform.SupportDir, "settings.yaml"));
				if (!settingsSaved && !CompactScreen.IsCompact(screen.Height))
					args.Add(TabletUIScaleArgument);

				args.AddRange(launchArguments);

				// A finger scrolls a list by dragging its items (D-275).
				ScrollPanelWidget.ScrollByDragging = true;

				// The content installer asks for the game's folder in the Files app, as an iOS app may read no other (D-289).
				FolderAccess.Current = new FilesAppFolders();

				status = Game.InitializeAndRun(args.ToArray());
			}
			catch (Exception e)
			{
				ExceptionHandler.HandleFatalError(e);
				status = RunStatus.Error;
			}
			finally
			{
				Log.Dispose();
			}

			// SDL keeps an app running after its main function returns, with nothing left to show.
			Environment.Exit((int)status);
			return (int)status;
		}

		// Before the engine starts: the game's archives in Content/, most of the app's data, stay out of the device's backups,
		// and the audio session is set up before the engine opens its sound (docs/design/ios-port.md). The engine's logs open
		// with the engine, so a failure goes to the console, as the engine's own first lines do.
		static void StartServices()
		{
			var content = Path.Combine(Platform.SupportDir, "Content");
			Directory.CreateDirectory(content);
			var backups = Services.ExcludeFromBackup(content);
			if (backups != 0)
				Console.WriteLine($"Content/ can't be kept out of backups: error {backups}.");

			var audio = Services.StartAudioSession();
			if (audio != 0)
				Console.WriteLine($"The audio session refused its setup: error {audio}.");
		}

		// The screen's size in points, landscape, as the engine's full screen window takes it. The app runs in landscape
		// only (Info.plist), but iOS turns its scene only once it is active: until then SDL reports the screen in portrait,
		// the size that the engine's window would otherwise take, and keep. The engine starts SDL's video itself later and
		// finds it started; the Metal renderer asks nothing of SDL before that.
		static Size LandscapeScreenSize()
		{
			if (SDL.SDL_Init(SDL.SDL_INIT_VIDEO) != 0 || SDL.SDL_GetCurrentDisplayMode(0, out var mode) != 0)
				throw new InvalidOperationException("SDL can't tell the screen's size: " + SDL.SDL_GetError());

			return new Size(Math.Max(mode.w, mode.h), Math.Min(mode.w, mode.h));
		}

		// The assemblies of the given types, by their file names. Types rather than names, so that the compiler checks that
		// the app references each assembly and no trimming can take one away.
		static Dictionary<string, Assembly> AssembliesOf(params Type[] types)
		{
			return types.Select(t => t.Assembly).ToDictionary(a => a.GetName().Name + ".dll");
		}
	}
}
