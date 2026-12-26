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
using System.Linq;
using OpenRA.Activities;
using OpenRA.Mods.Common;
using OpenRA.Mods.Common.Activities;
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

		[Desc("For how many ticks a unit that is teleported may take to end what it can't break off. After that it stays",
			"where it is.")]
		public readonly int TeleportPatience = 750;

		[FieldLoader.Require]
		[ActorReference(typeof(ParaDropInfo))]
		[Desc("The plane that reinforcements jump from.")]
		public readonly string Plane = null;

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

		// The teams that jump from a plane, which begin their script once all of them have landed.
		readonly List<(MissionTeam Team, Actor[] Jumpers)> jumps = new();

		int recruitTicks;

		public MissionTeams(Actor self, MissionTeamsInfo info)
		{
			Info = info;
			World = self.World;
			Mission = self.Trait<MissionTriggers>();
			Teleports = new MissionTeleports(this);
			types = info.Types.ToDictionary(t => t.Id);
			scripts = info.Scripts.ToDictionary(s => s.Id);
		}

		/// <summary>The teams there are, the oldest first.</summary>
		public IReadOnlyList<MissionTeam> Teams => teams;

		/// <summary>The units that a trigger has stand elsewhere at once.</summary>
		public MissionTeleports Teleports { get; }

		/// <summary>What the rules say of a type of team.</summary>
		public MissionTeamInfo Type(string id)
		{
			return types[id];
		}

		/// <summary>What the rules say of a script.</summary>
		public MissionScriptInfo Script(string id)
		{
			return scripts[id];
		}

		/// <summary>Has a house make a team of a type, of the units that it has first.</summary>
		public MissionTeam Create(string type, Player owner)
		{
			var team = Add(type, owner, true);
			Recruit(team);
			return team;
		}

		/// <summary>
		/// Brings a house a whole team, at the free cells nearest to one or by plane, and has it begin its script. Without a
		/// cell it comes to its type's waypoint.
		/// </summary>
		public MissionTeam Reinforce(string type, Player owner, CPos? at = null, bool byChronosphere = false)
		{
			var team = Add(type, owner, false);
			var cell = at ?? Mission.Waypoint(team.Info.Waypoint.Value);
			var arrivals = team.Info.Members.Select(m => CreateMember(m, team.Owner, cell, team.Info.Level)).ToList();
			foreach (var arrival in arrivals)
				arrival.Trait<MissionActor>().Join(team, arrival.Info.Name);

			World.AddFrameEndTask(w =>
			{
				var jumpers = Array.Empty<Actor>();
				if (team.Info.ArrivesByPlane && !byChronosphere)
				{
					jumpers = arrivals.Where(a => TeamPlanes.CanJump(a.Info)).ToArray();
					arrivals.RemoveAll(a => TeamPlanes.CanJump(a.Info));
					TeamPlanes.Send(team, jumpers, cell);
				}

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

				if (jumpers.Length > 0)
					jumps.Add((team, jumpers));
				else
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

		/// <summary>
		/// Does with a unit that a member of a team has just taken over by mind control what the team's type says. One that the
		/// player takes over is theirs to order about.
		/// </summary>
		public void TakeOver(MissionTeam team, Actor unit)
		{
			if (!unit.IsInWorld || unit.IsDead || unit.Owner != team.Owner || Mission.Houses.IsPersons(team.Owner))
				return;

			var actor = unit.Trait<MissionActor>();
			switch (team.Info.MindControlled)
			{
				case ControlledUnits.Recruit:
					if (!team.IsOver)
						actor.Join(team, null);

					break;

				case ControlledUnits.Grind:
					Send(unit, new EnterGrinderStep());
					break;

				case ControlledUnits.BioReactor:
					Send(unit, new EnterBioReactorStep());
					break;

				case ControlledUnits.Hunt:
					unit.TraitOrDefault<MissionPosture>()?.Take(Posture.Hunt);
					break;
			}
		}

		/// <summary>
		/// Puts a unit that goes by ground or water on the free cell nearest to one, and returns whether there is one near: it
		/// stays where it is if not.
		/// </summary>
		public bool SetDown(Actor unit, CPos cell)
		{
			var position = unit.Trait<IPositionable>();
			foreach (var near in World.Map.FindTilesInCircle(cell, Info.ArrivalRange))
			{
				var subCell = position.GetAvailableSubCell(near);
				if (subCell == SubCell.Invalid)
					continue;

				position.SetPosition(unit, near, subCell);
				return true;
			}

			return false;
		}

		/// <summary>Whether an actor is as near a cell as a team needs its members to come.</summary>
		public bool IsNear(Actor actor, CPos cell)
		{
			var way = actor.CenterPosition - World.Map.CenterOfCell(cell);
			return way.HorizontalLengthSquared <= Info.StrayDistance.LengthSquared;
		}

		void ITick.Tick(Actor self)
		{
			Teleports.Tick();

			var recruits = --recruitTicks <= 0;
			if (recruits)
				recruitTicks = Info.RecruitInterval;

			for (var i = jumps.Count - 1; i >= 0; i--)
			{
				var (jumping, jumpers) = jumps[i];
				if (!jumpers.All(j => HasLanded(j, jumping)))
					continue;

				jumping.Start();
				jumps.RemoveAt(i);
			}

			foreach (var team in teams)
			{
				if (recruits)
					Recruit(team);

				if (!Teleports.HoldsUp(team))
					team.Tick();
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
			// What a person builds isn't meant for a team, though one may take it as it does any other unit of theirs.
			if (Mission.Houses.IsPersons(produced.Owner))
				return;

			var type = produced.Info.Name;
			var team = teams.FirstOrDefault(t => t.Owner == produced.Owner && t.Lacking.Contains(type));
			if (team != null)
				produced.TraitOrDefault<MissionActor>()?.Join(team, type);
		}

		// Whom the team lost on the way down, or to a person's order since, it doesn't wait for.
		static bool HasLanded(Actor jumper, MissionTeam team)
		{
			return jumper.IsDead || jumper.Trait<MissionActor>().Team != team || (jumper.IsInWorld && jumper.IsAtGroundLevel());
		}

		static void Send(Actor unit, EnterStep step)
		{
			if (!TeamOrders.PackUp(unit))
			{
				step.Send(unit);
				return;
			}

			// One that is only just deploying doesn't pack up yet, and is asked again in the next tick.
			unit.QueueActivity(new Wait(1));
			unit.QueueActivity(new CallFunc(() => Send(unit, step)));
		}

		/// <summary>Shows the chronosphere flash at a position.</summary>
		public void ShowChronosphere(WPos position)
		{
			World.Add(new SpriteEffect(
				position, World, Info.ChronosphereImage, Info.ChronosphereSequence, Info.ChronospherePalette));

			Game.Sound.Play(SoundType.World, Info.ChronosphereSound, position);
		}

		MissionTeam Add(string type, Player owner, bool startsWhenFull)
		{
			var info = types[type];
			var script = info.Script == null ? null : Script(info.Script);
			var team = new MissionTeam(info, script, Mission.State, owner, this, startsWhenFull);
			teams.Add(team);
			return team;
		}

		// The nearest to the team's waypoint come first, or the oldest if it has none.
		void Recruit(MissionTeam team)
		{
			// As in Red Alert's source, one of a person's house takes nobody more once it has begun its script.
			if (team.Lacking.Count == 0 || (team.HasStarted && Mission.Houses.IsPersons(team.Owner)))
				return;

			var recruits = World.ActorsWithTrait<MissionActor>()
				.Where(c => c.Actor.Owner == team.Owner && team.Lacking.Contains(c.Actor.Info.Name) && c.Trait.CanJoin(team))
				.ToList();

			if (team.Info.Waypoint is int waypoint)
			{
				var place = Mission.Waypoint(waypoint);
				recruits = recruits.OrderBy(c => (c.Actor.Location - place).LengthSquared).ToList();
			}

			foreach (var recruit in recruits)
				if (team.Lacking.Contains(recruit.Actor.Info.Name))
					recruit.Trait.Join(team, recruit.Actor.Info.Name);
		}

		Actor CreateMember(string type, Player owner, CPos cell, int level)
		{
			var inits = new TypeDictionary { new OwnerInit(owner), new LocationInit(cell) };
			var aircraft = World.Map.Rules.Actors[type].TraitInfoOrDefault<AircraftInfo>();
			if (aircraft != null)
				inits.Add(new CenterPositionInit(World.Map.CenterOfCell(cell) + new WVec(0, 0, aircraft.CruiseAltitude.Length)));

			// The team's rank is the one its member has, not one on top of what a spied barracks or factory gave it.
			var member = World.CreateActor(false, type, inits);
			var experience = member.TraitOrDefault<GainsExperience>();
			if (experience != null && level > experience.Level)
				experience.GiveLevels(level - experience.Level, true);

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
