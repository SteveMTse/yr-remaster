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

	/// <summary>An action that shows a film in the original. Until ours can, the mission goes on without it.</summary>
	public abstract class MovieAction : MissionAction
	{
		[FieldLoader.Require]
		[Desc("The film.")]
		public readonly string Movie = null;

		public override void Run(MissionTrigger trigger) { }
	}

	[Desc("Stands for a film that fills the screen.")]
	public sealed class PlayMovieAction : MovieAction { }

	[Desc("Stands for a film in the corner of the screen.")]
	public sealed class PlayMovieInGameAction : MovieAction { }

	[Desc("Stands for a film in the corner of the screen during which the game stands still.")]
	public sealed class PlayMoviePausedAction : MovieAction { }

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
