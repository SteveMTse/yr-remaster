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
using OpenRA.GameRules;
using OpenRA.Graphics;
using OpenRA.Mods.Cnc.Traits;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.RA2.Traits.SupportPowers;
using OpenRA.Mods.YR.Missions;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[TraitLocation(SystemActors.World)]
	[Desc("Plays a mission's triggers: each waits for events, and once they are met runs its actions. The original's maps",
		"give the data (docs/design/mission-player.md). Needs MissionTeams, MissionHouses, MissionGoals, MissionView and",
		"MissionSounds beside it, MissionActor on every unit and building, and a map that one person plays.")]
	public class MissionTriggersInfo : TraitInfo, Requires<SpawnMapActorsInfo>, IRulesetLoaded
	{
		[Desc("The lobby option that says which difficulty the mission is played at.")]
		public readonly string DifficultyOption = "difficulty";

		[Desc("The numbers of the mission's own variables that are on as it starts.")]
		public readonly int[] Locals = Array.Empty<int>();

		[Desc("The numbers of the campaign's variables that are on as the mission starts.")]
		public readonly int[] Globals = Array.Empty<int>();

		[Desc("The cell of each of the map's waypoints, by its number.")]
		public readonly Dictionary<int, CPos> Waypoints = new();

		[Desc("How far around a waypoint a trigger shows the player the map, or darkens it again.")]
		public readonly WDist RevealRadius = WDist.FromCells(8);

		[LocomotorReference]
		[Desc("The locomotor that says what one zone of the map is: the cells between which its units can go.")]
		public readonly string ZoneLocomotor = "foot";

		[ActorReference(dictionaryReference: LintDictionaryReference.Values)]
		[Desc("The crate that holds each thing that a trigger can put into one, by the thing's name.")]
		public readonly Dictionary<string, string> Crates = new();

		[WeaponReference]
		[Desc("The weapon of the blast that a trigger hurts with what is at a waypoint.")]
		public readonly string BlastWeapon = null;

		[WeaponReference]
		[Desc("The weapon that a trigger blows something up with at a waypoint.")]
		public readonly string ExplosionWeapon = null;

		[Desc("The damage types of the kill when a trigger destroys an actor.")]
		public readonly BitSet<DamageType> DeathTypes = default;

		[Desc("The condition that a building has without power, which a trigger gives one that it turns off.")]
		public readonly string UnpoweredCondition = null;

		[ActorReference(typeof(WeatherControlSupportPowerInfo))]
		[Desc("The actor whose weather device brings the lightning of the storms and strikes that triggers start,",
			"though nobody has the device.")]
		public readonly string StormDevice = null;

		[PaletteReference]
		[Desc("The palette of the animations that triggers play.")]
		public readonly string AnimationPalette = "effect";

		[FieldLoader.LoadUsing(nameof(LoadTags))]
		[Desc("The mission's tags, by ID, in the order in which they are looked at: how often each repeats, what carries it",
			"and the triggers that share it.")]
		public readonly IReadOnlyList<MissionTagInfo> Tags = Array.Empty<MissionTagInfo>();

		/// <summary>The blast's weapon, or null in a mission without one.</summary>
		public WeaponInfo Blast { get; private set; }

		/// <summary>The explosion's weapon, or null in a mission without one.</summary>
		public WeaponInfo Explosion { get; private set; }

		/// <summary>The storm device whose lightning triggers bring, or null in a mission without one.</summary>
		public WeatherControlSupportPowerInfo StormPower { get; private set; }

		public override object Create(ActorInitializer init) { return new MissionTriggers(init.Self, this); }

		void IRulesetLoaded<ActorInfo>.RulesetLoaded(Ruleset rules, ActorInfo info)
		{
			if (BlastWeapon != null)
				Blast = rules.Weapons[BlastWeapon.ToLowerInvariant()];

			if (ExplosionWeapon != null)
				Explosion = rules.Weapons[ExplosionWeapon.ToLowerInvariant()];

			if (StormDevice != null)
				StormPower = rules.Actors[StormDevice.ToLowerInvariant()].TraitInfo<WeatherControlSupportPowerInfo>();
		}

		static object LoadTags(MiniYaml yaml)
		{
			return MissionYaml.LoadNamed(yaml, nameof(Tags), id => new MissionTagInfo(id));
		}
	}

	public class MissionTriggers : IWorldLoaded, INotifyGameLoading, INotifyGameLoaded, ITick, IResolveOrder,
		INotifyOtherProduction, ISync
	{
		/// <summary>The order by which a selection, which only its own client sees, reaches every one.</summary>
		public const string SelectedOrder = "MissionActorSelected";

		/// <summary>What a field for a house holds where any will do.</summary>
		public const string Anyone = "Anyone";

		// From a cell's middle to its corners, so that no aircraft can slip through a row of cells.
		static readonly WDist OverflightRange = new(724);

		public readonly MissionTriggersInfo Info;
		public readonly World World;
		public readonly MissionState State;
		public readonly MissionCensus<Player> Census = new();
		public readonly MissionDiscovery Discovery;

		readonly Dictionary<string, Player> houses = new();
		int notPlayedShown;

		public MissionTriggers(Actor self, MissionTriggersInfo info)
		{
			Info = info;
			World = self.World;

			var difficulty = World.LobbyInfo.GlobalSettings.OptionOrDefault(info.DifficultyOption, "");
			State = new MissionState(info, difficulty, World.SharedRandom, this);
			Discovery = new MissionDiscovery(this);
		}

		/// <summary>The house that a person plays.</summary>
		public Player Human { get; private set; }

		public MissionTeams Teams { get; private set; }
		public MissionHouses Houses { get; private set; }
		public MissionGoals Goals { get; private set; }
		public MissionView View { get; private set; }
		public MissionSounds Sounds { get; private set; }

		/// <summary>Whether a saved game is being loaded, which ends with what was selected being selected again.</summary>
		public bool IsLoading { get; private set; }

		[Sync]
		public int Springs => State.Springs;

		[Sync]
		public int VariableHistory => State.Locals.History * 31 + State.Globals.History;

		[Sync]
		public int CountdownTicksLeft => State.Countdown.TicksLeft;

		void IWorldLoaded.WorldLoaded(World w, WorldRenderer wr)
		{
			foreach (var player in w.Players)
				houses.Add(player.InternalName, player);

			Human = w.Players.Single(p => p.Playable);
			Teams = w.WorldActor.Trait<MissionTeams>();
			Houses = w.WorldActor.Trait<MissionHouses>();
			Goals = w.WorldActor.Trait<MissionGoals>();
			View = w.WorldActor.Trait<MissionView>();
			Sounds = w.WorldActor.Trait<MissionSounds>();

			var placed = w.WorldActor.Trait<SpawnMapActors>().Actors;
			foreach (var tag in State.Tags)
			{
				foreach (var name in tag.Info.Actors)
					placed[name].Trait<MissionActor>().Carry(tag);

				WatchCells(tag);
				foreach (var trigger in tag.Triggers)
					trigger.WatchFromStart();
			}
		}

		void INotifyGameLoading.GameLoading(World w)
		{
			IsLoading = true;
		}

		void INotifyGameLoaded.GameLoaded(World w)
		{
			IsLoading = false;
		}

		/// <summary>The house with this name in the map.</summary>
		public Player House(string name)
		{
			return houses[name];
		}

		/// <summary>Whether a field for a house that holds <paramref name="house"/> means this player.</summary>
		public static bool Means(string house, Player player)
		{
			return player != null && (house == Anyone || house == player.InternalName);
		}

		public CPos Waypoint(int number)
		{
			return Info.Waypoints[number];
		}

		/// <summary>The cells that a trigger shows or darkens around a waypoint's cell.</summary>
		public PPos[] CellsAround(CPos cell)
		{
			return Shroud.ProjectedCellsInRange(World.Map, cell, Info.RevealRadius).ToArray();
		}

		/// <summary>Shows the player those cells of the map.</summary>
		public void Show(PPos[] cells)
		{
			Teams.Teleports.ChangeExplored(() =>
			{
				Human.Shroud.ExploreProjectedCells(cells);
				Discovery.Show(cells);
			});
		}

		/// <summary>Darkens those cells of the map for the player, but for what they and their allies see now.</summary>
		public void Darken(PPos[] cells)
		{
			Teams.Teleports.ChangeExplored(() =>
			{
				Human.Shroud.ResetExploration(cells);
				Discovery.Darken(cells);
			});
		}

		/// <summary>Tells the triggers that a house finished building or training something.</summary>
		public void ReportBuilt(Actor built)
		{
			State.RaiseWithAll(new MissionMoment(Occurrence.Built, source: built, sourceOwner: built.Owner));
		}

		void INotifyOtherProduction.UnitProducedByOther(
			Actor self, Actor producer, Actor produced, string productionType, TypeDictionary init)
		{
			// A cloning vat's copy comes of a soldier that the house trained, and is no other that it trained.
			if (producer.Info.HasTraitInfo<ClonesProducedUnitsInfo>())
				return;

			ReportBuilt(produced);
		}

		void IResolveOrder.ResolveOrder(Actor self, Order order)
		{
			if (order.OrderString == SelectedOrder && order.Target.Type == TargetType.Actor)
				order.Target.Actor.TraitOrDefault<MissionActor>()?.Raise(Occurrence.Selected, null, Human);
		}

		void ITick.Tick(Actor self)
		{
			Discovery.Tick();

			// The player can also give the mission up.
			if (Human.WinState != WinState.Undefined)
				State.End();

			State.Tick();
			for (; notPlayedShown < State.NotPlayed.Count; notPlayedShown++)
				TextNotificationsManager.Debug("Nothing plays {0} yet.", State.NotPlayed[notPlayedShown]);
		}

		void WatchCells(MissionTag tag)
		{
			var (id, cells) = (tag.Info.Id, tag.Info.Cells);

			if ((tag.ListensTo & Occurrence.Entered) != Occurrence.None)
				foreach (var cell in cells)
					WatchCell(id, cell, Occurrence.Entered);

			if ((tag.ListensTo & Occurrence.RowCrossed) != Occurrence.None)
				foreach (var cell in World.Map.AllCells.Where(c => cells.Any(t => t.Y == c.Y)))
					WatchCell(id, cell, Occurrence.RowCrossed);

			if ((tag.ListensTo & Occurrence.ColumnCrossed) != Occurrence.None)
				foreach (var cell in World.Map.AllCells.Where(c => cells.Any(t => t.X == c.X)))
					WatchCell(id, cell, Occurrence.ColumnCrossed);

			if ((tag.ListensTo & Occurrence.Overflown) != Occurrence.None)
				foreach (var cell in cells)
					World.ActorMap.AddProximityTrigger(World.Map.CenterOfCell(cell), OverflightRange, WDist.Zero,
						a => RaiseIfUnit(id, a, true, Occurrence.Overflown), null);
		}

		// Each cell is watched by itself, so that a unit that stood on one as a trigger was enabled is still noticed on
		// the next. What drives over a high bridge is on the bridge's own layer above the cell.
		void WatchCell(string tag, CPos cell, Occurrence occurrence)
		{
			var cells = World.GetCustomMovementLayers().ElementAtOrDefault(CustomMovementLayerType.ElevatedBridge) == null
				? new[] { cell }
				: new[] { cell, new CPos(cell.X, cell.Y, CustomMovementLayerType.ElevatedBridge) };

			World.ActorMap.AddCellTrigger(cells, a => RaiseIfUnit(tag, a, false, occurrence), null);
		}

		void RaiseIfUnit(string tag, Actor unit, bool flies, Occurrence occurrence)
		{
			// On the first tick the actor map reports everyone who stood there as the mission began, and nobody came.
			var force = unit.Info.TraitInfoOrDefault<MissionActorInfo>()?.Force ?? MissionForces.None;
			if (World.WorldTick > 1 && (force & MissionForces.Units) != MissionForces.None
				&& unit.OccupiesSpace is Aircraft == flies)
				State.Raise(State.Tag(tag), new MissionMoment(occurrence, source: unit, sourceOwner: unit.Owner));
		}
	}
}
