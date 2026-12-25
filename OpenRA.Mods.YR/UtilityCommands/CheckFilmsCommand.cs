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
using OpenRA.FileSystem;
using OpenRA.Mods.YR.FileFormats.Bink;

namespace OpenRA.Mods.YR.UtilityCommands
{
	/// <summary>
	/// Decodes films to their ends as the game plays them, and says whether every frame and its sound decoded, whether
	/// the sound's blocks join as the transform's orientation says they should, whether the pictures keep to the sound,
	/// and whether the frames decoded fast enough (docs/design/bink-films.md, Verification). It prints no measure of a
	/// film, only verdicts.
	/// </summary>
	public sealed class CheckFilmsCommand : IUtilityCommand
	{
		// Below this, the end of a sound block and the start of the next, which hold the same moment, aren't alike. Blocks
		// that don't follow each other agree near 0, and a block turned upside down near -1. Decoded right, the two ends
		// differ by their quantization noise, which at a coarsely quantized block's edge can be as loud as the sound.
		const double LeastAgreement = 0.3;

		// The share of a frame's time on screen within which decoding it keeps well inside real time.
		const double FastShare = 0.1;

		string IUtilityCommand.Name => "--check-films";

		bool IUtilityCommand.ValidateArguments(string[] args)
		{
			return args.Length >= 1;
		}

		[Desc("[FILM...]", "Decode the films named, or else every .bik file of the mounted packages, to the end, picture and",
			"sound. Prints PASS or FAIL for each, then whether all passed and whether all decoded fast enough.")]
		void IUtilityCommand.Run(Utility utility, string[] args)
		{
			var modData = Game.ModData = utility.ModData;
			var films = args.Length > 1 ? args.Skip(1).ToList() : FilmsOf(modData.ModFiles);
			var allPass = films.Count > 0;
			var fastOnAverage = true;
			var fastEach = true;
			foreach (var film in films)
			{
				var check = Check(modData.DefaultFileSystem, film);
				allPass &= check.Fault == null;
				fastOnAverage &= check.MeanShare < FastShare;
				fastEach &= check.SlowestShare < 1;
				Console.WriteLine(check.Fault == null ? $"PASS {film}" : $"FAIL {film}: {check.Fault}");
			}

			Console.WriteLine($"every film passes: {allPass}");
			Console.WriteLine($"a frame decodes on average in under a tenth of its time on screen: {fastOnAverage}");
			Console.WriteLine($"every frame decodes within its time on screen: {fastEach}");
			if (!allPass)
				Environment.ExitCode = 1;
		}

		/// <summary>Decodes <paramref name="film"/> of <paramref name="files"/> to its end, picture and sound.</summary>
		public static FilmCheck Check(IReadOnlyFileSystem files, string film)
		{
			if (!files.TryOpen(film, out var stream))
				return new FilmCheck("no package holds it");

			using (stream)
			{
				if (!BinkHeader.TryRead(stream, out var header))
					return new FilmCheck("its header isn't one of a film the decoder reads");

				if (header.AudioTracks.Length > 0 && header.AudioTracks[0].UsesDct)
					return new FilmCheck("its sound is coded with the DCT");

				// The game would play it silent (BinkVideo.DecodeSound).
				if (header.AudioTracks.Length > 0 && header.AudioTracks[0].SampleRate == 0)
					return new FilmCheck("its sound has no sample rate");

				// The engine's players take a whole number of frames a second, and time a film's pictures by its sound.
				if (header.AudioTracks.Length > 0 && header.RateNumerator % header.RateDenominator != 0)
					return new FilmCheck("its rate isn't a whole number of frames a second, so its pictures drift from its sound");

				var check = CheckPicture(stream, header);
				return check.Fault == null && header.AudioTracks.Length > 0 ? CheckSound(stream, header) ?? check : check;
			}
		}

		static List<string> FilmsOf(FileSystem.FileSystem files)
		{
			return files.MountedPackages
				.SelectMany(package => package.Contents)
				.Where(name => name.EndsWith(".bik", StringComparison.OrdinalIgnoreCase))
				.Distinct(StringComparer.OrdinalIgnoreCase)
				.OrderBy(name => name, StringComparer.OrdinalIgnoreCase)
				.ToList();
		}

		static FilmCheck CheckPicture(Stream stream, BinkHeader header)
		{
			var video = new BinkVideo(stream, 0, header, true);
			var frameSeconds = (double)header.RateDenominator / header.RateNumerator;
			var clock = new Stopwatch();
			var total = TimeSpan.Zero;
			var slowest = TimeSpan.Zero;
			for (var frame = 1; frame < header.FrameCount; frame++)
			{
				clock.Restart();
				video.AdvanceFrame();
				var took = clock.Elapsed;
				total += took;
				if (took > slowest)
					slowest = took;
			}

			var timed = Math.Max(header.FrameCount - 1, 1);
			return new FilmCheck(video.BrokenFrames > 0 ? "a frame breaks the format" : null)
			{
				MeanShare = total.TotalSeconds / timed / frameSeconds,
				SlowestShare = slowest.TotalSeconds / frameSeconds
			};
		}

		// Null if the sound decodes whole: each part to the length it states, and its blocks joined.
		static FilmCheck CheckSound(Stream stream, BinkHeader header)
		{
			var track = header.AudioTracks[0];
			var sound = new BinkAudioDecoder(track.SampleRate, track.Channels);
			var packet = new byte[header.LargestFrame];
			for (var frame = 0; frame < header.FrameCount; frame++)
			{
				var length = header.FrameLength(frame);
				stream.Position = header.FrameStart(frame);
				stream.ReadBytes(packet, 0, length);
				if (!header.TrySplitFrame(new ArraySegment<byte>(packet, 0, length), out var part, out _))
					return new FilmCheck("a frame's parts run past its end");

				if (part.Count == 0)
					continue;

				sound.StartPacket(part);
				while (sound.TryDecodeBlock(out _)) { }

				if (sound.SamplesOwed > 0)
					return new FilmCheck("a sound packet decodes to less than it states");
			}

			return sound.OverlapAgreement < LeastAgreement ? new FilmCheck("the sound's blocks don't join") : null;
		}
	}

	/// <summary>What decoding a film to its end found.</summary>
	public sealed class FilmCheck
	{
		/// <summary>What is wrong with the film; null if it decodes whole.</summary>
		public readonly string Fault;

		public FilmCheck(string fault)
		{
			Fault = fault;
		}

		/// <summary>How long a frame took to decode on average, as a share of its time on screen.</summary>
		public double MeanShare { get; init; }

		/// <summary>How long the slowest frame took to decode, as a share of its time on screen.</summary>
		public double SlowestShare { get; init; }
	}
}
