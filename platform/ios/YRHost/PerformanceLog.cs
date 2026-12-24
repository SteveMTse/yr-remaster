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
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Threading;

namespace OpenRA.Ios
{
	// While the engine's benchmark runs (Launch.Benchmark=PREFIX), what the device sees of the game, one line a second,
	// in PREFIX + "device.csv" beside the engine's series in Logs/ (D-260): the frames that the engine drew, its tick,
	// and from the services the app's memory and the device's state. A thread of its own writes it, so that the game's
	// thread does no more than in any other game, and flushes each line, as iOS may end the app before the game ends.
	static class PerformanceLog
	{
		const string BenchmarkArgument = "Launch.Benchmark=";
		const string Header = "time [ms],tick,frames,footprint [MiB],available [MiB],thermal state,low power";

		// Game.LocalTick reads the engine's order manager, which comes with the mod: the log reads it once a game has
		// started, as the engine keeps this event across mods.
		static volatile bool gameStarted;

		// Before the engine starts, once Platform.SupportDir is the app's.
		public static void Start(IEnumerable<string> launchArguments)
		{
			// The engine takes the last of a repeated launch argument.
			var argument = launchArguments.LastOrDefault(a => a.StartsWith(BenchmarkArgument, StringComparison.Ordinal));
			var prefix = argument?[BenchmarkArgument.Length..];
			if (string.IsNullOrEmpty(prefix))
				return;

			Game.AfterGameStart += () => gameStarted = true;
			var logs = Path.Combine(Platform.SupportDir, "Logs");
			Directory.CreateDirectory(logs);
			var path = Path.Combine(logs, prefix + "device.csv");
			new Thread(() => Write(path)) { IsBackground = true, Name = "Performance log" }.Start();
		}

		static void Write(string path)
		{
			try
			{
				using var writer = new StreamWriter(path, append: false) { AutoFlush = true };
				writer.WriteLine(Header);
				var clock = Stopwatch.StartNew();
				var frames = Volatile.Read(ref Game.RenderFrame);
				var next = 1000L;
				var footprintFailed = false;
				while (true)
				{
					// To the next whole second of the clock, so that a late line doesn't delay those after it.
					var wait = next - clock.ElapsedMilliseconds;
					if (wait > 0)
						Thread.Sleep((int)wait);

					var time = clock.ElapsedMilliseconds;
					var frame = Volatile.Read(ref Game.RenderFrame);
					var tick = gameStarted ? Game.LocalTick : 0;
					var result = Services.ReadDeviceLoad(out var load);

					// A read that fails once fails each second after, so one line tells it.
					if (result != 0 && !footprintFailed)
					{
						Console.WriteLine($"The performance log can't read the app's footprint: error {result}.");
						footprintFailed = true;
					}

					var footprintMiB = load.Footprint >> 20;
					var availableMiB = load.Available >> 20;
					writer.WriteLine(FormattableString.Invariant(
						$"{time},{tick},{frame - frames},{footprintMiB},{availableMiB},{load.ThermalState},{load.LowPower}"));
					frames = frame;

					// The clock runs on while iOS suspends the app: after a time away, the next line comes at the next whole
					// second, not one at once for each second missed.
					next = Math.Max(next + 1000, (time / 1000 + 1) * 1000);
				}
			}
			catch (Exception e)
			{
				// An exception on this thread would end the app, and the run that the log measures with it.
				Console.WriteLine($"The performance log stopped: {e}");
			}
		}
	}
}
