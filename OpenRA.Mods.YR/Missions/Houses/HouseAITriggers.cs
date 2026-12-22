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
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>Has a computer's house make teams of its own accord, as the mission's AI triggers say.</summary>
	public sealed class HouseAITriggers
	{
		readonly MissionHouse house;
		readonly MissionHouses houses;
		readonly MissionTeams teams;
		readonly AITriggerBook book;

		readonly int teamDelay;
		readonly int mostTeams;
		readonly int mostDefensiveTeams;

		// Those that the triggers made and that aren't over yet, in the order in which they did. How one ends counts for its
		// trigger also if its script has given it to another house.
		readonly List<(MissionTeam Team, MissionAITriggerInfo Trigger)> made = new();
		int ticksLeft;

		public HouseAITriggers(MissionHouse house, MissionHouses houses, MissionTeams teams)
		{
			this.house = house;
			this.houses = houses;
			this.teams = teams;

			var info = houses.Info;
			var difficulty = teams.Mission.State.Difficulty;
			teamDelay = info.TeamDelays.GetValueOrDefault(difficulty);
			mostTeams = info.MostTeams.GetValueOrDefault(difficulty);
			mostDefensiveTeams = info.MostDefensiveTeams.GetValueOrDefault(difficulty);
			ticksLeft = teamDelay;

			book = new AITriggerBook(
				info.AITriggers.Where(t => IsFor(t, difficulty)), info.SuccessWeight, info.FailureWeight, info.RecordPercent);
		}

		/// <summary>
		/// Takes note of the teams whose time is over, and breaks up those that weren't full in time. One that the house can't
		/// fill counts as a failure, so that its trigger is drawn less often: it would keep the house from making others.
		/// </summary>
		public void Review()
		{
			var now = teams.Mission.State.Now;
			foreach (var (team, _) in made)
				if (!team.HasStarted && now - team.MadeAt >= houses.Info.UnfilledTeamTime)
					team.End();

			foreach (var (team, trigger) in made)
				if (team.IsOver)
					book.Report(trigger, team.HasSucceeded);

			made.RemoveAll(m => m.Team.IsOver);
		}

		/// <summary>Lets a tick go by. Now and then, the house draws one of the triggers that hold, and makes its teams.</summary>
		public void Tick()
		{
			if (--ticksLeft > 0)
				return;

			ticksLeft = teamDelay;
			if (made.Count(m => IsOwn(m.Team)) >= mostTeams)
				return;

			var trigger = book.Draw(Holds, teams.Mission.State.Random);
			if (trigger == null)
				return;

			foreach (var type in trigger.Teams.Where(CanMake).ToArray())
				made.Add((teams.Create(type, house.Player), trigger));
		}

		bool IsFor(MissionAITriggerInfo trigger, string difficulty)
		{
			return (trigger.House == null || trigger.House == house.Player.InternalName)
				&& trigger.TechLevel <= house.Info.TechLevel
				&& (trigger.Side == AISide.Any || houses.Info.Sides[trigger.Side] == house.Player.Faction.Side)
				&& (trigger.Difficulties.Count == 0 || trigger.Difficulties.Contains(difficulty));
		}

		bool Holds(MissionAITriggerInfo trigger)
		{
			if (trigger.DefendsBase && made.Count(m => m.Trigger.DefendsBase && IsOwn(m.Team)) >= mostDefensiveTeams)
				return false;

			return trigger.Teams.Any(CanMake) && IsMet(trigger);
		}

		/// <summary>Whether a team still is the house's. One that its script gave to another leaves room for the next.</summary>
		bool IsOwn(MissionTeam team)
		{
			return team.Owner == house.Player;
		}

		/// <summary>Whether there are fewer teams of a type than the type allows, whichever houses made them.</summary>
		bool CanMake(string type)
		{
			var most = teams.Type(type).Max;
			return most < 0 || teams.Teams.Count(t => t.Info.Id == type) < most;
		}

		bool IsMet(MissionAITriggerInfo trigger)
		{
			switch (trigger.Condition)
			{
				case AICondition.Always:
					return true;

				case AICondition.OwnerOwns:
					return trigger.IsMetBy(CountType(house.Player, trigger));

				case AICondition.NeutralOwns:
					return trigger.IsMetBy(house.Player.World.Players.Where(p => p.NonCombatant).Sum(p => CountType(p, trigger)));

				case AICondition.IronCurtainReady:
					return IsNearlyReady("IronCurtainSpecial");

				case AICondition.ChronosphereReady:
					return IsNearlyReady("ChronoSphereSpecial");

				default:
					var enemy = houses.Enemy(house.Player);
					return enemy != null && IsMetBy(enemy, trigger);
			}
		}

		bool IsMetBy(Player enemy, MissionAITriggerInfo trigger)
		{
			switch (trigger.Condition)
			{
				case AICondition.EnemyPowerLow:
					return enemy.PlayerActor.Trait<PowerManager>().ExcessPower < 0;

				case AICondition.EnemyPowerOut:
					return enemy.PlayerActor.Trait<PowerManager>().PowerProvided == 0;

				case AICondition.EnemyCredits:
					return trigger.IsMetBy(enemy.PlayerActor.Trait<PlayerResources>().GetCashAndResources());

				default:
					return trigger.IsMetBy(CountType(enemy, trigger));
			}
		}

		bool IsNearlyReady(string superweapon)
		{
			return house.Superweapons.IsCharged(superweapon, houses.Info.NearlyReadyPercent);
		}

		int CountType(Player owner, MissionAITriggerInfo trigger)
		{
			return teams.Mission.Census.CountType(owner, trigger.Type);
		}
	}
}
