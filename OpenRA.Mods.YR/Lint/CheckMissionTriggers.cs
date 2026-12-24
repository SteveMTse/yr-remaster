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
using System.Reflection;
using OpenRA.Mods.Common.Lint;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Missions;
using OpenRA.Mods.YR.Traits;
using OpenRA.Mods.YR.Traits.Render;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Lint
{
	/// <summary>What a mission's map holds that the mission's data may name.</summary>
	public sealed class MissionMap
	{
		/// <summary>The names of the map's players.</summary>
		public IReadOnlyCollection<string> Players { get; init; }

		/// <summary>The type and the cell of each actor placed on the map, by its name.</summary>
		public IReadOnlyDictionary<string, (string Type, CPos Cell)> Actors { get; init; }

		/// <summary>Whether a cell lies on the map, be it in the border that nobody sees.</summary>
		public Func<CPos, bool> HasCell { get; init; }

		/// <summary>Whether a cell lies inside the border.</summary>
		public Func<CPos, bool> Contains { get; init; }

		/// <summary>Whether a bridge lies over a cell that tells the triggers when it falls.</summary>
		public Func<CPos, bool> HasBridge { get; init; }

		/// <summary>What an actor of this type counts as in a mission: null unless the rules give one such MissionActor.</summary>
		public Func<string, MissionForces?> ForcesOf { get; init; }

		/// <summary>Whether an actor of this type stands on the ground as buildings do, be it a wall.</summary>
		public Func<string, bool> IsStructure { get; init; }

		/// <summary>Whether the rules have an actor of this type, whatever it counts as.</summary>
		public Func<string, bool> HasType { get; init; }

		/// <summary>Whether an actor of this type can jump from a plane.</summary>
		public Func<string, bool> CanJump { get; init; }

		/// <summary>Whether the mod or the map has a text with this key.</summary>
		public Func<string, bool> HasText { get; init; }

		/// <summary>Whether the rules have a music track with this key.</summary>
		public Func<string, bool> HasMusic { get; init; }

		/// <summary>Whether an actor of this type is one of the original's particle systems.</summary>
		public Func<string, bool> IsParticleSystem { get; init; }

		/// <summary>Whether the map's sequences have the animation.</summary>
		public Func<string, bool> HasAnimation { get; init; }

		/// <summary>The difficulties that the lobby offers.</summary>
		public IReadOnlyCollection<string> Difficulties { get; init; }

		/// <summary>The types whose level a trigger may change.</summary>
		public IReadOnlyCollection<string> TechLevels { get; init; }

		/// <summary>Whether the world has ChronoScreen.</summary>
		public bool HasChronoScreen { get; init; }

		/// <summary>The whole map with its border, by which the parts are measured that a mission shows.</summary>
		public Rectangle Area { get; init; }

		/// <summary>The waypoint at which the view starts, if the mission sets one.</summary>
		public int? HomeWaypoint { get; init; }
	}

	/// <summary>
	/// Checks that a mission's data names nothing that the mission doesn't have. The original's map becomes the mission's
	/// map and its data by two importers, and a name that only one of them knows would stop the game in the middle of the
	/// mission.
	/// </summary>
	public class CheckMissionTriggers : ILintMapPass
	{
		void ILintMapPass.Run(Action<string> emitError, Action<string> emitWarning, ModData modData, Map map)
		{
			var world = map.Rules.Actors[SystemActors.World];
			var triggers = world.TraitInfoOrDefault<MissionTriggersInfo>();
			if (triggers == null)
				return;

			var actors = new Dictionary<string, (string Type, CPos Cell)>();
			foreach (var kv in map.ActorDefinitions)
			{
				var actor = new ActorReference(kv.Value.Value, kv.Value.ToDictionary());
				actors.Add(kv.Key, (actor.Type.ToLowerInvariant(), actor.GetOrDefault<LocationInit>()?.Value ?? CPos.Zero));
			}

			var bridges = new HashSet<CPos>();
			foreach (var (type, cell) in actors.Values)
				if (map.Rules.Actors.TryGetValue(type, out var info) && info.HasTraitInfo<MissionBridgeInfo>())
					bridges.UnionWith(MissionBridgeInfo.Cells(info, cell));

			var culture = modData.Manifest.FluentCulture;
			var modTexts = new FluentBundle(culture, modData.Manifest.FluentMessages, modData.DefaultFileSystem, _ => { });
			var mapTexts = new FluentBundle(culture, TextFiles(map), map, _ => { });

			var missionMap = new MissionMap
			{
				Players = new MapPlayers(map.PlayerDefinitions).Players.Keys,
				Actors = actors,
				HasCell = map.Tiles.Contains,
				Contains = map.Contains,
				HasBridge = bridges.Contains,
				ForcesOf = type => map.Rules.Actors.TryGetValue(type, out var info)
					? info.TraitInfoOrDefault<MissionActorInfo>()?.Force
					: null,
				IsStructure = type => map.Rules.Actors.TryGetValue(type, out var info) && info.HasTraitInfo<BuildingInfo>(),
				HasType = map.Rules.Actors.ContainsKey,
				CanJump = type => map.Rules.Actors.TryGetValue(type, out var info) && TeamPlanes.CanJump(info),
				HasText = key => modTexts.HasMessage(key) || mapTexts.HasMessage(key),
				HasMusic = map.Rules.Music.ContainsKey,
				IsParticleSystem = type => map.Rules.Actors.TryGetValue(type, out var info)
					&& info.HasTraitInfo<IParticleSystemInfo>(),
				HasAnimation = name => map.Sequences.Images.Contains(name)
					&& map.Sequences.HasSequence(name, PlayAnimationAction.Sequence),
				Difficulties = world.TraitInfos<ScriptLobbyDropdownInfo>()
					.Where(option => option.ID == triggers.DifficultyOption)
					.SelectMany(option => option.Values.Keys)
					.ToArray(),
				TechLevels = map.Rules.Actors[SystemActors.Player].TraitInfoOrDefault<MissionTechLevelsInfo>()?.Levels.Keys.ToArray()
					?? Array.Empty<string>(),
				HasChronoScreen = world.HasTraitInfo<ChronoScreenInfo>(),
				Area = new Rectangle(0, 0, map.MapSize.X, map.MapSize.Y),
				HomeWaypoint = world.TraitInfoOrDefault<MissionViewInfo>()?.HomeWaypoint
			};

			Check(emitError, emitWarning, missionMap, triggers, InfoOrEmpty<MissionTeamsInfo>(world),
				InfoOrEmpty<MissionHousesInfo>(world), InfoOrEmpty<MissionGoalsInfo>(world), InfoOrEmpty<MissionSoundsInfo>(world));
		}

		static string[] TextFiles(Map map)
		{
			var files = map.FluentMessageDefinitions?.Value;
			return files != null ? FieldLoader.GetValue<string[]>("value", files) : Array.Empty<string>();
		}

		static T InfoOrEmpty<T>(ActorInfo world)
			where T : TraitInfo, new()
		{
			return world.TraitInfoOrDefault<T>() ?? new T();
		}

		/// <summary>
		/// Reports, in the order of the rules, each cell, actor, type and player that the data of a mission names and
		/// <paramref name="map"/> doesn't have, each field marked with <see cref="MissionReferenceAttribute"/> that names
		/// a part which the mission doesn't have, and whatever nothing plays yet. Warns of what stops nothing, but can't
		/// come about.
		/// </summary>
		public static void Check(Action<string> emitError, Action<string> emitWarning, MissionMap map,
			MissionTriggersInfo triggers, MissionTeamsInfo teams, MissionHousesInfo houses, MissionGoalsInfo goals,
			MissionSoundsInfo sounds)
		{
			bool CountsAs(string type, MissionForces forces) =>
				map.ForcesOf(type) is { } counted && (counted & forces) != MissionForces.None;

			var has = new Dictionary<MissionPart, Func<string, bool>>
			{
				{ MissionPart.House, map.Players.ToHashSet().Contains },
				{ MissionPart.Trigger, triggers.Tags.SelectMany(t => t.Triggers).Select(t => t.Id).ToHashSet().Contains },
				{ MissionPart.Tag, triggers.Tags.Select(t => t.Id).ToHashSet().Contains },
				{ MissionPart.Team, teams.Types.Select(t => t.Id).ToHashSet().Contains },
				{ MissionPart.Script, teams.Scripts.Select(s => s.Id).ToHashSet().Contains },
				{ MissionPart.Waypoint, triggers.Waypoints.Keys.Select(n => n.ToStringInvariant()).ToHashSet().Contains },
				{ MissionPart.Superweapon, houses.Superweapons.ContainsKey },
				{ MissionPart.Crate, triggers.Crates.ContainsKey },
				{ MissionPart.Animation, map.HasAnimation },
				{ MissionPart.Sound, sounds.Sounds.Select(s => s.Id).ToHashSet().Contains },
				{ MissionPart.Speech, sounds.Speeches.ContainsKey },
				{ MissionPart.Music, map.HasMusic },
				{ MissionPart.Text, map.HasText },
				{ MissionPart.Difficulty, map.Difficulties.Contains },
				{ MissionPart.Actor, type => CountsAs(type, MissionForces.All) },
				{ MissionPart.Building, type => CountsAs(type, MissionForces.Buildings) },
				{ MissionPart.Unit, type => CountsAs(type, MissionForces.Units) },
				{ MissionPart.Structure, map.IsStructure },
				{ MissionPart.TechLevel, map.TechLevels.Contains },
				{ MissionPart.ParticleSystem, map.IsParticleSystem }
			};

			var check = new MissionCheck(emitError, emitWarning, map, has, teams, triggers);
			check.Tags(triggers.Tags);
			check.Waypoints(triggers.Waypoints);
			if (map.HomeWaypoint is int home && !triggers.Waypoints.ContainsKey(home))
				emitError($"The view starts at waypoint {home}, which the mission doesn't have.");

			foreach (var script in teams.Scripts)
				check.Script(script);

			foreach (var type in teams.Types)
				check.TeamType(type);

			check.References("MissionHouses", houses);
			foreach (var house in houses.Houses)
				check.House(house);

			foreach (var trigger in houses.AITriggers)
				check.AITrigger(trigger, houses.Sides);

			foreach (var goal in goals.Goals)
				check.References($"Goal {goal.Id}", goal);
		}

		/// <summary>Looks at one mission's data part by part.</summary>
		sealed class MissionCheck
		{
			readonly Action<string> emitError;
			readonly Action<string> emitWarning;
			readonly MissionMap map;
			readonly Dictionary<MissionPart, Func<string, bool>> has;

			// The types of team without a waypoint of their own.
			readonly HashSet<string> comeNowhere;

			// Those that belong to whichever house makes them.
			readonly HashSet<string> ofNoHouse;

			// Those that a trigger makes or brings in, and not only a house by itself.
			readonly HashSet<string> ofTriggers;
			readonly MissionTriggersInfo triggers;

			public MissionCheck(Action<string> emitError, Action<string> emitWarning, MissionMap map,
				Dictionary<MissionPart, Func<string, bool>> has, MissionTeamsInfo teams, MissionTriggersInfo triggers)
			{
				this.emitError = emitError;
				this.emitWarning = emitWarning;
				this.map = map;
				this.has = has;
				comeNowhere = teams.Types.Where(t => t.Waypoint == null).Select(t => t.Id).ToHashSet();
				ofNoHouse = teams.Types.Where(t => t.House == null).Select(t => t.Id).ToHashSet();
				ofTriggers = triggers.Tags.SelectMany(t => t.Triggers).SelectMany(t => t.Actions).OfType<TeamAction>()
					.Where(a => MakesTeam(a)).Select(a => a.Team).ToHashSet();
				this.triggers = triggers;
			}

			public void Tags(IEnumerable<MissionTagInfo> tags)
			{
				var tagOf = new Dictionary<string, string>();
				foreach (var tag in tags)
				{
					Carriers(tag);
					foreach (var trigger in tag.Triggers)
					{
						if (!tagOf.TryAdd(trigger.Id, tag.Id))
							emitError($"Trigger {trigger.Id} belongs to two tags, {tagOf[trigger.Id]} and {tag.Id}.");

						Trigger(trigger);
					}
				}
			}

			void Carriers(MissionTagInfo tag)
			{
				foreach (var cell in tag.Cells)
				{
					if (!map.HasCell(cell))
						emitError($"Tag {tag.Id} is carried by the cell {cell}, which lies outside the map.");
					else if (!map.Contains(cell))
						emitWarning($"Tag {tag.Id} is carried by the cell {cell}, which lies in the map's border.");
				}

				var awaitsFall = tag.Triggers.SelectMany(t => t.Events).OfType<BridgeDestroyedEvent>().Any();
				if (awaitsFall && !tag.Cells.Any(map.HasBridge))
					emitWarning($"Tag {tag.Id} waits for a bridge to fall, and over its cells lies none that can.");

				foreach (var name in tag.Actors)
				{
					if (!map.Actors.TryGetValue(name, out var actor))
						emitError($"Tag {tag.Id} is carried by the actor {name}, which the map doesn't have.");
					else if (map.ForcesOf(actor.Type) == null)
						emitError($"Tag {tag.Id} is carried by the actor {name}, a {actor.Type}, which has no MissionActor.");
				}
			}

			void Trigger(MissionTriggerInfo trigger)
			{
				var place = $"Trigger {trigger.Id}";
				References(place, trigger);

				for (var i = 0; i < trigger.Events.Count; i++)
				{
					var e = trigger.Events[i];
					NamedPart($"{place}'s event {i}", e, "Event", (e as NotPlayedEvent)?.Name);
				}

				for (var i = 0; i < trigger.Actions.Count; i++)
				{
					var action = trigger.Actions[i];
					NamedPart($"{place}'s action {i}", action, "Action", (action as NotPlayedAction)?.Name);
					if (action is ReinforceAction reinforce && comeNowhere.Contains(reinforce.Team))
						emitError($"{place}'s action {i}, Reinforce, brings in the team {reinforce.Team}, which has no waypoint.");

					if (MakesTeam(action) && action is TeamAction { Team: var team } && trigger.House == null && ofNoHouse.Contains(team))
						emitError($"{place}'s action {i} makes the team {team}, and neither of them has a house.");

					if (action is Damage100Action && triggers.BlastWeapon == null)
						emitError($"{place}'s action {i}, Damage100, needs a BlastWeapon in MissionTriggers.");

					if (action is ExplosionAction && triggers.ExplosionWeapon == null)
						emitError($"{place}'s action {i}, Explosion, needs an ExplosionWeapon in MissionTriggers.");

					if (action is TurnOffBuildingAction && triggers.UnpoweredCondition == null)
						emitError($"{place}'s action {i}, TurnOffBuilding, needs an UnpoweredCondition in MissionTriggers.");

					if (action is IStormAction && triggers.StormDevice == null)
					{
						var name = action.GetType().Name[..^"Action".Length];
						emitError($"{place}'s action {i}, {name}, needs a StormDevice in MissionTriggers.");
					}

					if (action is ResizeViewAction { Bounds: var view } && (!map.Area.Contains(view) || view.Width < 2 || view.Height < 1))
						emitError($"{place}'s action {i}, ResizeView, shows {view}, which is no part of the map.");

					if (action is ChronoScreenAction && !map.HasChronoScreen)
						emitError($"{place}'s action {i}, ChronoScreen, needs the world to have ChronoScreen.");
				}
			}

			static bool MakesTeam(MissionAction action)
			{
				return action is CreateTeamAction or ReinforceAction or ReinforceWaypointAction;
			}

			public void Waypoints(IReadOnlyDictionary<int, CPos> waypoints)
			{
				foreach (var (number, cell) in waypoints)
				{
					// The actor that marks a waypoint on the map tells whether both importers put it in the same place.
					var name = $"Waypoint{number}";
					if (map.Actors.TryGetValue(name, out var actor) && actor.Cell != cell)
						emitError($"Waypoint {number} lies at {cell}, but the map's actor {name} stands at {actor.Cell}.");
				}
			}

			public void Script(MissionScriptInfo script)
			{
				for (var i = 0; i < script.Steps.Count; i++)
				{
					var step = script.Steps[i];
					var place = $"Script {script.Id}'s step {i}";
					NamedPart(place, step, "Step", (step as NotPlayedStep)?.Name);

					// The line after the last one ends the script.
					var lines = script.Steps.Count + 1;
					if (step is JumpToLineStep jump && (jump.Line < 1 || jump.Line > lines))
						emitError($"{place}, JumpToLine, goes to line {jump.Line}, where 1 to {lines} are possible.");
				}
			}

			public void TeamType(MissionTeamInfo type)
			{
				References($"Team {type.Id}", type);
				if (type.ArrivesByPlane)
					foreach (var member in type.Members.Distinct().Where(m => !map.CanJump(m)))
						emitWarning($"Team {type.Id} arrives by plane, from which its member {member} can't jump.");
			}

			public void House(MissionHouseInfo house)
			{
				if (!map.Players.Contains(house.Id))
					emitError($"The house {house.Id} isn't a player of the map.");

				for (var i = 0; i < house.Base.Count; i++)
					References($"House {house.Id}'s planned building {i}", house.Base[i]);
			}

			public void AITrigger(MissionAITriggerInfo trigger, IReadOnlyDictionary<AISide, string> sides)
			{
				var place = $"AI trigger {trigger.Id}";
				References(place, trigger);
				if (trigger.Side != AISide.Any && !sides.ContainsKey(trigger.Side))
					emitError($"{place} is for the side {trigger.Side}, which Sides doesn't name.");
			}

			/// <summary>Looks at an event, an action or a step, which the rules name by its class without the suffix.</summary>
			void NamedPart(string place, object part, string suffix, string notPlayed)
			{
				if (notPlayed != null)
					emitError($"{place} stands for {notPlayed}, which nothing plays yet.");

				References($"{place}, {part.GetType().Name[..^suffix.Length]},", part);
			}

			/// <summary>Looks at each field of <paramref name="holder"/> that names a part of the mission.</summary>
			public void References(string place, object holder)
			{
				foreach (var field in holder.GetType().GetFields())
				{
					var reference = field.GetCustomAttribute<MissionReferenceAttribute>();
					if (reference == null)
						continue;

					foreach (var name in NamesIn(field.GetValue(holder)).Distinct())
					{
						if (has[reference.To](name) || (name == MissionTriggers.Anyone && holder is ByHouseEvent))
							continue;

						// The game's own AI triggers have teams that ask for what no factory makes. Such a one is made and
						// broken up again, as in the original.
						if (holder is MissionTeamInfo team && field.Name == nameof(team.Members) && map.HasType(name)
							&& !ofTriggers.Contains(team.Id))
						{
							emitWarning($"{place} is never full, since no house builds its member {name}.");
							continue;
						}

						// The original's missions also send teams to a kind of building that our rules don't have.
						if (holder is MissionStep && reference.To == MissionPart.Building && !map.HasType(name))
						{
							emitWarning($"{place} finds nothing, since there is no {name}.");
							continue;
						}

						var part = reference.To.ToString().ToLowerInvariant();
						emitError($"{place} names the {part} {name} in {field.Name}, which the mission doesn't have.");
					}
				}
			}

			static IEnumerable<string> NamesIn(object value)
			{
				return value switch
				{
					null => Array.Empty<string>(),
					int number => new[] { number.ToStringInvariant() },
					string name => new[] { name },
					_ => (IEnumerable<string>)value
				};
			}
		}
	}
}
