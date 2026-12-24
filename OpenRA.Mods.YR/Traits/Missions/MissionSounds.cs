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

using System.Collections.Generic;
using System.Linq;
using OpenRA.Mods.YR.Missions;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[TraitLocation(SystemActors.World)]
	[Desc("The sounds and the speeches that a mission's triggers play, by the names that the original gives them",
		"(docs/design/mission-player.md).")]
	public class MissionSoundsInfo : TraitInfo
	{
		[FieldLoader.LoadUsing(nameof(LoadSounds))]
		[Desc("The sounds, by name.")]
		public readonly IReadOnlyList<MissionSoundInfo> Sounds = new List<MissionSoundInfo>();

		[Desc("The file of each speech, by name.")]
		public readonly Dictionary<string, string> Speeches = new();

		public override object Create(ActorInitializer init) { return new MissionSounds(init.Self.World, this); }

		static object LoadSounds(MiniYaml yaml)
		{
			return MissionYaml.LoadNamed(yaml, nameof(Sounds), id => new MissionSoundInfo(id));
		}
	}

	/// <summary>Nothing here may reach the simulation: what is heard differs from one machine to the next.</summary>
	public class MissionSounds : ITick
	{
		sealed class PlacedSound
		{
			public readonly MissionSoundInfo Info;
			public readonly CPos Cell;
			public int PauseTicks;

			/// <summary>What is heard of it; null without a sound device, or while the sounds are turned off.</summary>
			public ISound Played;

			public PlacedSound(MissionSoundInfo info, CPos cell)
			{
				Info = info;
				Cell = cell;
			}

			public bool IsSilent => Played == null || Played.Complete;
		}

		readonly World world;
		readonly MissionSoundsInfo info;
		readonly Dictionary<string, MissionSoundInfo> sounds;
		readonly List<PlacedSound> placed = new();
		readonly SpeechQueue speeches = new();
		ISound speech;

		public MissionSounds(World world, MissionSoundsInfo info)
		{
			this.world = world;
			this.info = info;
			sounds = info.Sounds.ToDictionary(s => s.Id);
		}

		/// <summary>Has a speech spoken after those that wait already, unless it is one of them or is just being spoken.</summary>
		public void Say(string name)
		{
			speeches.Add(info.Speeches[name]);
		}

		/// <summary>Plays a sound that belongs to no place.</summary>
		public void Play(string name)
		{
			PlayEverywhere(sounds[name]);
		}

		/// <summary>Plays a sound at a place.</summary>
		public void PlayAt(string name, CPos cell)
		{
			var sound = new PlacedSound(sounds[name], cell);
			placed.Add(sound);
			PlayAgain(sound);
		}

		/// <summary>Plays a sound once at a place, as an animation that starts there does: nothing plays it again or stops it.</summary>
		public void PlayOnceAt(string name, CPos cell)
		{
			PlayOnce(sounds[name], cell);
		}

		/// <summary>Stops what <see cref="PlayAt"/> plays at a place.</summary>
		public void StopAt(CPos cell)
		{
			foreach (var sound in placed)
				if (sound.Cell == cell)
					Game.Sound.StopSound(sound.Played);

			placed.RemoveAll(s => s.Cell == cell);
		}

		void ITick.Tick(Actor self)
		{
			placed.RemoveAll(s => s.IsSilent && !s.Info.IsLooped);
			foreach (var sound in placed)
				if (sound.IsSilent && --sound.PauseTicks < 0)
					PlayAgain(sound);

			if (speech != null && !speech.Complete)
				return;

			var next = speeches.Next();
			speech = next != null ? Game.Sound.Play(SoundType.UI, next) : null;
		}

		void PlayAgain(PlacedSound sound)
		{
			sound.Played = PlayOnce(sound.Info, sound.Cell);
			sound.PauseTicks = Common.Util.RandomInRange(Game.CosmeticRandom, sound.Info.Pause);
		}

		ISound PlayOnce(MissionSoundInfo sound, CPos cell)
		{
			return sound.IsHeardEverywhere ? PlayEverywhere(sound) : Game.Sound.Play(
				SoundType.World, FileOf(sound), world.Map.CenterOfCell(cell), sound.Volume / 100f);
		}

		static ISound PlayEverywhere(MissionSoundInfo sound)
		{
			return Game.Sound.Play(SoundType.World, FileOf(sound), sound.Volume / 100f);
		}

		static string FileOf(MissionSoundInfo sound)
		{
			return sound.Files.Random(Game.CosmeticRandom);
		}
	}
}
