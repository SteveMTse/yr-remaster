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

using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Missions
{
	[Desc("The player reads a text.")]
	public sealed class ShowTextAction : MissionAction
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Text)]
		[Desc("Its key.")]
		public readonly string Text = null;

		public override void Run(MissionTrigger trigger)
		{
			TextNotificationsManager.AddMissionLine(null, FluentProvider.GetMessage(Text));
		}
	}

	[Desc("The player hears a speech.")]
	public sealed class PlaySpeechAction : MissionAction
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Speech)]
		[Desc("The speech.")]
		public readonly string Speech = null;

		public override void Run(MissionTrigger trigger)
		{
			trigger.Mission.Sounds.Say(Speech);
		}
	}

	[Desc("The player hears a sound, wherever they look.")]
	public sealed class PlaySoundAction : MissionAction
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Sound)]
		[Desc("The sound.")]
		public readonly string Sound = null;

		public override void Run(MissionTrigger trigger)
		{
			trigger.Mission.Sounds.Play(Sound);
		}
	}

	[Desc("A sound is heard at a waypoint.")]
	public sealed class PlaySoundAtAction : PlaceAction
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Sound)]
		[Desc("The sound.")]
		public readonly string Sound = null;

		protected override void Act(CPos cell, MissionTriggers mission)
		{
			mission.Sounds.PlayAt(Sound, cell);
		}
	}

	[Desc("The sounds that a trigger plays at a waypoint stop.")]
	public sealed class StopSoundsAtAction : PlaceAction
	{
		protected override void Act(CPos cell, MissionTriggers mission)
		{
			mission.Sounds.StopAt(cell);
		}
	}

	/// <summary>An action that plays a film. One that can't play to its end is passed over, and the mission goes on.</summary>
	public abstract class MovieAction : MissionAction
	{
		[FieldLoader.Require]
		[Desc("The film, by its name in the game's list of films.")]
		public readonly string Movie = null;

		public override void Run(MissionTrigger trigger)
		{
			Play(trigger.Mission.World.WorldActor.Trait<MissionFilms>(), FilmPlayer.FileOf(Movie));
		}

		protected abstract void Play(MissionFilms films, string file);
	}

	[Desc("A film fills the screen, the game held until it ends.")]
	public sealed class PlayMovieAction : MovieAction
	{
		protected override void Play(MissionFilms films, string file)
		{
			films.PlayFullscreen(file);
		}
	}

	[Desc("A film plays in the radar as the game goes on.")]
	public sealed class PlayMovieInGameAction : MovieAction
	{
		protected override void Play(MissionFilms films, string file)
		{
			films.PlayInRadar(file, false);
		}
	}

	[Desc("A film plays in the radar, the game held until it ends.")]
	public sealed class PlayMoviePausedAction : MovieAction
	{
		protected override void Play(MissionFilms films, string file)
		{
			films.PlayInRadar(file, true);
		}
	}

	[Desc("The player hears a music track.")]
	public sealed class PlayMusicAction : MissionAction
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Music)]
		[Desc("The music.")]
		public readonly string Music = null;

		public override void Run(MissionTrigger trigger)
		{
			var world = trigger.Mission.World;
			var music = world.Map.Rules.Music[Music];
			if (music.Exists)
				world.WorldActor.Trait<MusicPlaylist>().Play(music);
		}
	}
}
