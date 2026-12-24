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
using System.Linq;
using Eluant;
using OpenRA.Mods.Common;
using OpenRA.Mods.Common.Scripting;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Missions;
using OpenRA.Mods.YR.Traits;
using OpenRA.Primitives;
using OpenRA.Scripting;

namespace OpenRA.Mods.YR.Scripting
{
	[ScriptGlobal("Mission")]
	public class MissionGlobal : ScriptGlobal
	{
		readonly MissionTriggers mission;

		public MissionGlobal(ScriptContext context)
			: base(context)
		{
			mission = context.World.WorldActor.TraitOrDefault<MissionTriggers>();
		}

		MissionTriggers Mission => mission ?? throw new LuaException("This map has no MissionTriggers.");

		[Desc("Calls the function each time that the trigger springs, also when something forces it, before its actions run.",
			"Never, if the mission's difficulty doesn't have the trigger.")]
		public void OnSprung(string trigger, [ScriptEmmyTypeOverride("fun()")] LuaFunction func)
		{
			CheckExists(trigger);
			var onSprung = (LuaFunction)func.CopyReference();
			Mission.State.Sprung += sprung =>
			{
				if (sprung.Info.Id != trigger)
					return;

				try
				{
					onSprung.Call().Dispose();
				}
				catch (Exception e)
				{
					Context.FatalError(e);
				}
			};
		}

		[Desc("Springs the trigger, whatever its events say and whether it is enabled or not.")]
		public void Force(string trigger)
		{
			var found = Find(trigger);
			found?.Tag.Force(found);
		}

		[Desc("Has the trigger look at its events from now on.")]
		public void Enable(string trigger)
		{
			Find(trigger)?.Enable();
		}

		[Desc("Has the trigger look at nothing any more.")]
		public void Disable(string trigger)
		{
			Find(trigger)?.Disable();
		}

		[Desc("Whether the trigger looks at its events now.")]
		public bool IsEnabled(string trigger)
		{
			return Find(trigger)?.IsEnabled ?? false;
		}

		[Desc("The actors that carry the trigger's tag now.")]
		public Actor[] Carriers(string trigger)
		{
			return Find(trigger)?.Tag.Carriers.ToArray() ?? Array.Empty<Actor>();
		}

		[Desc("The cells that carry the trigger's tag.")]
		public CPos[] Cells(string trigger)
		{
			return Find(trigger)?.Tag.Info.Cells ?? Array.Empty<CPos>();
		}

		[Desc("Whether something takes up the cell: a unit on it, or a part of a building that stands on it. False off the map.",
			"Unlike the actors in a circle around the cell, this also sees the cells of a building far from its centre.")]
		public bool IsTaken(CPos cell)
		{
			// The actor map takes a cell off an isometric map for one on it, so the map is asked first.
			return Context.World.Map.Contains(cell) && Context.World.ActorMap.AnyActorsAt(cell);
		}

		[Desc("Whether the mission's variable of this number is set.")]
		public bool Local(int number)
		{
			return Mission.State.Locals[number];
		}

		[Desc("Sets or clears the mission's variable of this number.")]
		public void SetLocal(int number, bool value)
		{
			Mission.State.Locals[number] = value;
		}

		[Desc("The cell of the waypoint of this number.")]
		public CPos Waypoint(int number)
		{
			return Mission.Waypoint(number);
		}

		[Desc("Destroys an actor as a superweapon of the player's would: what its tag's triggers hear is that they did it.")]
		public void Kill(Actor target, Player by)
		{
			target.Kill(by.PlayerActor, Mission.Info.DeathTypes);
		}

		[Desc("Has a player finish a building at the end of the tick, at the nearest place to a cell where it can stand",
			"then, as far out as the map's grid lets a search go, as if they had built it and placed it there, whatever it",
			"costs or needs: the triggers hear that they finished it, and func, if given, is called with it; neither happens",
			"if there is no room left by then. Returns whether there is room for it now. Throws for a type that is no",
			"building, or without an owner.")]
		public bool Build(string type, Player owner, CPos cell,
			[ScriptEmmyTypeOverride("fun(building: actor)")] LuaFunction func = null)
		{
			if (owner == null)
				throw new LuaException($"Nobody to finish {type}.");

			var actors = Context.World.Map.Rules.Actors;
			if (type == null || !actors.TryGetValue(type, out var info) || !info.HasTraitInfo<BuildingInfo>())
				throw new LuaException($"{type ?? "nil"} is no building.");

			// A house that has only ships at sea finds room for its building only on land farther off than a base's few cells.
			var buildings = Mission.Houses.Of(owner).Buildings;
			var range = Context.World.Map.Grid.MaximumTileSearchRange;
			if (buildings.NearestPlace(type, cell, range) == null)
				return false;

			// Whatever else goes up in this tick stands only at its end, so the place is found then, as a player's is.
			var callback = (LuaFunction)func?.CopyReference();
			Context.World.AddFrameEndTask(w =>
			{
				var place = buildings.NearestPlace(type, cell, range);
				var building = place == null ? null : w.CreateActor(type, new TypeDictionary
				{
					new LocationInit(place.Value),
					new OwnerInit(owner),
					new FactionInit(owner.Faction.InternalName),
					new PlaceBuildingInit(),
				});

				if (callback != null)
					Tell(callback, building);
			});

			return true;
		}

		[Desc("Whether the mission counts the actor among a house's forces of this kind, as the events that ask what a house",
			"has left do: Infantry, Vehicles, Ships, Aircraft, Units, Buildings, Factories or All.")]
		public bool CountsAmong(Actor actor, string forces)
		{
			if (forces == nameof(MissionForces.None) || !Enum.GetNames<MissionForces>().Contains(forces))
				throw new LuaException($"No forces are called {forces}.");

			var member = actor.TraitOrDefault<MissionActor>();
			return member != null && (member.Forces & Enum.Parse<MissionForces>(forces)) != MissionForces.None;
		}

		// Null if the mission has the trigger, but not at this difficulty.
		MissionTrigger Find(string trigger)
		{
			CheckExists(trigger);
			return Mission.State.Trigger(trigger);
		}

		void CheckExists(string trigger)
		{
			if (!Mission.Info.Tags.Any(tag => tag.Triggers.Any(t => t.Id == trigger)))
				throw new LuaException($"The mission has no trigger {trigger}.");
		}

		void Tell(LuaFunction callback, Actor building)
		{
			// The copy of the script's function is let go also where the building found no room in the end.
			using (callback)
			{
				if (building == null)
					return;

				try
				{
					using (var argument = building.ToLuaValue(Context))
						callback.Call(argument).Dispose();
				}
				catch (Exception e)
				{
					Context.FatalError(e);
				}
			}
		}
	}
}
