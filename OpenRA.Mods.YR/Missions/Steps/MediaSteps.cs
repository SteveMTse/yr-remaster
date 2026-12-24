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

namespace OpenRA.Mods.YR.Missions
{
	[Desc("The player hears a speech, wherever they look, as with the action PlaySpeech. The team goes on at once.")]
	public sealed class PlaySpeechStep : MissionStep
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Speech)]
		[Desc("The speech.")]
		public readonly string Speech = null;

		public override void Begin(MissionTeam team)
		{
			team.Teams.Mission.Sounds.Say(Speech);
		}
	}

	[Desc("The player hears a sound, wherever they look, as with the action PlaySound. The team goes on at once.")]
	public sealed class PlaySoundStep : MissionStep
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Sound)]
		[Desc("The sound.")]
		public readonly string Sound = null;

		public override void Begin(MissionTeam team)
		{
			team.Teams.Mission.Sounds.Play(Sound);
		}
	}
}
