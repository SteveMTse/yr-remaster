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
using OpenRA.Mods.Common;
using OpenRA.Mods.Common.Effects;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Missions;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[TraitLocation(SystemActors.World)]
	[Desc("Makes the teams of a mission, gives them their members and has them follow their scripts. The original's maps",
		"give the data (docs/design/mission-player.md). Needs MissionActor on every unit.")]
	public class MissionTeamsInfo : TraitInfo, Requires<MissionTriggersInfo>
	{
		[FieldLoader.Require]
		[Desc("How near the place that its team goes to a member counts as having come.")]
		public readonly WDist StrayDistance = WDist.Zero;

		[Desc("The ticks between two searches for the members that a team lacks.")]
		public readonly int RecruitInterval = 25;

		[Desc("How many cells around its waypoint a team is brought in at.")]
		public readonly int ArrivalRange = 10;

		[Desc("How many cells from the middle of an enemy's base a team gathers.")]
		public readonly int SafeDistance = 12;

		[Desc("The image of the flash in which a unit that comes by chronosphere appears.")]
		public readonly string ChronosphereImage = "chrono";

		[SequenceReference(nameof(ChronosphereImage))]
		[Desc("The sequence of that flash.")]
		public readonly string ChronosphereSequence = "warpout";

		[PaletteReference]
		[Desc("The palette of that flash.")]
		public readonly string ChronospherePalette = "effect";

		[Desc("The sound that goes with it.")]
		public readonly string ChronosphereSound = "schrmov.wav";

		[FieldLoader.LoadUsing(nameof(LoadScripts))]
		[Desc("What teams do, step by step, by ID.")]
		public readonly IReadOnlyList<MissionScriptInfo> Scripts = new List<MissionScriptInfo>();

		[FieldLoader.LoadUsing(nameof(LoadTypes))]
		[Desc("The kinds of team, by ID.")]
		public readonly IReadOnlyList<MissionTeamInfo> Types = new List<MissionTeamInfo>();

		public override object Create(ActorInitializer init) { return new MissionTeams(init.Self, this); }

		static object LoadScripts(MiniYaml yaml)
		{
			return MissionYaml.LoadNamed(yaml, nameof(Scripts), id => new MissionScriptInfo(id));
		}

		static object LoadTypes(MiniYaml yaml)
		{
			return MissionYaml.LoadNamed(yaml, nameof(Types), id => new MissionTeamInfo(id));
		}
	}

	public class MissionTeams : ITick, INotifyOtherProduction
	{
		public readonly MissionTeamsInfo Info;
		public readonly World World;
		public readonly MissionTriggers Mission;

		readonly Dictionary<string, MissionTeamInfo> types;
		readonly Dictionary<string, MissionScriptInfo> scripts;
		readonly List<MissionTeam> teams = new();
		int recruitTicks;

		public MissionTeams(Actor self, MissionTeamsInfo info)
		{
			Info = info;
			World = self.World;
			Mission = self.Trait<MissionTriggers>();
			types = info.Types.ToDictionary(t => t.Id);
			scripts = info.Scripts.ToDictionary(s => s.Id);
		}

		/// <summary>The teams there are, the oldest first.</summary>
		public IReadOnlyList<MissionTeam> Teams => teams;

		/// <summary>What the rules say of a type of team.</summary>
		public MissionTeamInfo Type(string id)
		{
			return types[id];
		}

		/// <summary>Has a house, or without one the type's own, make a team of a type, of the units that it has first.</summary>
		public MissionTeam Create(string type, Player owner = null)
		{
			var team = Add(type, owner);
			Recruit(team);
			return team;
		}

		/// <summary>
		/// Brings a whole team in, at the free cells nearest to one, and has it begin its script. Without a house it is its
		/// type's own, and without a cell it comes to its type's waypoint.
		/// </summary>
		public MissionTeam Reinforce(string type, Player owner = null, CPos? at = null, bool byChronosphere = false)
		{
			var team = Add(type, owner);
			var cell = at ?? Mission.Waypoint(team.Info.Waypoint.Value);
			var arrivals = team.Info.Members.Select(m => CreateMember(m, team.Owner, cell, team.Info.Level)).ToList();
			foreach (var arrival in arrivals)
				arrival.Trait<MissionActor>().Join(team, arrival.Info.Name);

			World.AddFrameEndTask(w =>
			{
				if (team.Info.ArrivesLoaded)
					foreach (var carrier in arrivals.Where(a => a.Info.HasTraitInfo<CargoInfo>()).ToArray())
						Fill(carrier, arrivals);

				foreach (var arrival in arrivals)
				{
					if (!arrival.Info.HasTraitInfo<AircraftInfo>())
						SetDown(arrival, cell);

					w.Add(arrival);
					if (byChronosphere)
						ShowChronosphere(arrival.CenterPosition);
				}

				team.Start();
			});

			return team;
		}

		/// <summary>Breaks up every team of a type.</summary>
		public void Destroy(string type)
		{
			foreach (var team in teams)
				if (team.Info.Id == type)
					team.End();
		}

		/// <summary>Puts a unit that goes by ground on the free cell nearest to one; it stays where it is if none is near.</summary>
		public void SetDown(Actor unit, CPos cell)
		{
			var position = unit.Trait<IPositionable>();
			foreach (var near in World.Map.FindTilesInCircle(cell, Info.ArrivalRange))
			{
				var subCell = position.GetAvailableSubCell(near);
				if (subCell == SubCell.Invalid)
					continue;

				position.SetPosition(unit, near, subCell);
				return;
			}
		}

		/// <summary>Whether an actor is as near a cell as a team needs its members to come.</summary>
		public bool IsNear(Actor actor, CPos cell)
		{
			var way = actor.CenterPosition - World.Map.CenterOfCell(cell);
			return way.HorizontalLengthSquared <= Info.StrayDistance.LengthSquared;
		}

		void ITick.Tick(Actor self)
		{
			var recruits = --recruitTicks <= 0;
			if (recruits)
				recruitTicks = Info.RecruitInterval;

			// What a team does may spring a trigger that makes another.
			for (var i = 0; i < teams.Count; i++)
			{
				if (recruits)
					Recruit(teams[i]);

				teams[i].Tick();
			}

			for (var i = teams.Count - 1; i >= 0; i--)
			{
				if (!teams[i].IsOver)
					continue;

				foreach (var member in teams[i].Members.ToArray())
					member.Trait<MissionActor>().LeaveTeam();

				teams.RemoveAt(i);
			}
		}

		void INotifyOtherProduction.UnitProducedByOther(
			Actor self, Actor producer, Actor produced, string productionType, TypeDictionary init)
		{
			// What a person builds is theirs to order about.
			if (produced.Owner == Mission.Human)
				return;

			var type = produced.Info.Name;
			var team = teams.FirstOrDefault(t => t.Owner == produced.Owner && t.Lacking.Contains(type));
			if (team != null)
				produced.TraitOrDefault<MissionActor>()?.Join(team, type);
		}

		void ShowChronosphere(WPos position)
		{
			World.Add(new SpriteEffect(
				position, World, Info.ChronosphereImage, Info.ChronosphereSequence, Info.ChronospherePalette));

			Game.Sound.Play(SoundType.World, Info.ChronosphereSound, position);
		}

		MissionTeam Add(string type, Player owner)
		{
			var info = types[type];
			var script = info.Script == null ? null : scripts[info.Script];
			var team = new MissionTeam(info, script, Mission.State, owner ?? Mission.House(info.House), this);
			teams.Add(team);
			return team;
		}

		void Recruit(MissionTeam team)
		{
			foreach (var type in team.Lacking.ToArray())
			{
				var candidates = World.ActorsWithTrait<MissionActor>()
					.Where(c => c.Actor.Info.Name == type && c.Actor.Owner == team.Owner && c.Trait.CanJoin(team));

				var recruit = team.Info.Waypoint is int waypoint
					? candidates.MinByOrDefault(c => (c.Actor.Location - Mission.Waypoint(waypoint)).LengthSquared)
					: candidates.FirstOrDefault();

				recruit.Trait?.Join(team, type);
			}
		}

		Actor CreateMember(string type, Player owner, CPos cell, int level)
		{
			var inits = new TypeDictionary { new OwnerInit(owner), new LocationInit(cell) };
			var aircraft = World.Map.Rules.Actors[type].TraitInfoOrDefault<AircraftInfo>();
			if (aircraft != null)
				inits.Add(new CenterPositionInit(World.Map.CenterOfCell(cell) + new WVec(0, 0, aircraft.CruiseAltitude.Length)));

			var member = World.CreateActor(false, type, inits);
			member.TraitOrDefault<GainsExperience>()?.GiveLevels(level, true);
			return member;
		}

		// Has an arrival take those aboard that fit, who then don't arrive by themselves.
		static void Fill(Actor carrier, List<Actor> arrivals)
		{
			if (!arrivals.Contains(carrier))
				return;

			var cargo = carrier.Trait<Cargo>();
			foreach (var passenger in arrivals.ToArray())
			{
				var info = passenger.Info.TraitInfoOrDefault<PassengerInfo>();
				if (passenger == carrier || info == null || !cargo.Info.Types.Contains(info.CargoType) || !cargo.CanLoad(passenger))
					continue;

				cargo.Load(carrier, passenger);
				arrivals.Remove(passenger);
			}
		}
	}
}
