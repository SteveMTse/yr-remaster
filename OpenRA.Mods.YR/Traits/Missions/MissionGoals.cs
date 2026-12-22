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
using OpenRA.Graphics;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Missions;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[TraitLocation(SystemActors.World)]
	[Desc("Gives the player a mission's goals as its triggers spring, and ends the mission",
		"(docs/design/mission-player.md). Needs MissionObjectives on the player.")]
	public class MissionGoalsInfo : TraitInfo, Requires<MissionTriggersInfo>, IRulesetLoaded
	{
		[FieldLoader.LoadUsing(nameof(LoadGoals))]
		[Desc("The goals, by ID, in the order in which the player is shown those that come together.")]
		public readonly IReadOnlyList<MissionGoalInfo> Goals = new List<MissionGoalInfo>();

		public override object Create(ActorInitializer init) { return new MissionGoals(this); }

		void IRulesetLoaded<ActorInfo>.RulesetLoaded(Ruleset rules, ActorInfo info)
		{
			// The engine wins and loses a game by its required objectives alone.
			if (!Goals.Any(g => g.IsRequired && g.GivenBy.Length == 0))
				throw new YamlException("MissionGoals needs a required goal that is there from the start.");
		}

		static object LoadGoals(MiniYaml yaml)
		{
			return MissionYaml.LoadNamed(yaml, nameof(Goals), id => new MissionGoalInfo(id));
		}
	}

	public class MissionGoals : IWorldLoaded
	{
		readonly MissionGoalsInfo info;
		readonly Dictionary<MissionGoalInfo, int> objectiveIds = new();
		MissionTriggers mission;
		MissionObjectives objectives;
		MissionGoalBook book;

		public MissionGoals(MissionGoalsInfo info)
		{
			this.info = info;
		}

		void IWorldLoaded.WorldLoaded(World w, WorldRenderer wr)
		{
			mission = w.WorldActor.Trait<MissionTriggers>();
			objectives = mission.Human.PlayerActor.Trait<MissionObjectives>();
			book = new MissionGoalBook(info.Goals, Add, goal => objectives.MarkCompleted(mission.Human, objectiveIds[goal]));
			mission.State.Sprung += trigger => book.Note(trigger.Info.Id);
		}

		/// <summary>Ends the mission, won or lost; nothing if it has ended already, or if the player gave it up.</summary>
		public void End(bool isWon)
		{
			if (mission.Human.WinState != WinState.Undefined)
				return;

			mission.State.End();
			if (isWon)
				book.Win();
			else
				objectives.MarkFailed(mission.Human, objectiveIds[book.FirstOpen]);
		}

		void Add(MissionGoalInfo goal)
		{
			// The engine's list of objectives puts the two types apart under their names.
			var type = goal.IsRequired ? "Primary" : "Secondary";
			var text = string.Join(" ", goal.Text.Select(line => FluentProvider.GetMessage(line)));
			objectiveIds.Add(goal, objectives.Add(mission.Human, text, type, goal.IsRequired));
		}
	}
}
