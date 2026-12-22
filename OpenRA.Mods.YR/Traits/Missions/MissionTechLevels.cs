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
using OpenRA.Mods.Common.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[TraitLocation(SystemActors.Player)]
	[Desc("What a player's house may build as far as a mission's triggers change it: a type can be built while its level is",
		"0 or more and no higher than the house's. Such a type asks for the prerequisite ~mission.<type>.")]
	public class MissionTechLevelsInfo : TraitInfo, ITechTreePrerequisiteInfo, Requires<TechTreeInfo>
	{
		const string Prefix = "mission.";

		[ActorReference(dictionaryReference: LintDictionaryReference.Keys)]
		[Desc("The level of each such type as the mission starts, by the type's name.")]
		public readonly Dictionary<string, int> Levels = new();

		/// <summary>What a type whose level a mission changes asks for.</summary>
		public static string PrerequisiteOf(string type)
		{
			return Prefix + type;
		}

		IEnumerable<string> ITechTreePrerequisiteInfo.Prerequisites(ActorInfo info)
		{
			return Levels.Keys.Select(PrerequisiteOf);
		}

		public override object Create(ActorInitializer init) { return new MissionTechLevels(init.Self, this); }
	}

	public class MissionTechLevels : ITechTreePrerequisite
	{
		readonly Actor self;
		readonly Dictionary<string, int> levels;
		readonly int houseLevel;
		string[] provided;

		public MissionTechLevels(Actor self, MissionTechLevelsInfo info)
		{
			this.self = self;
			levels = new Dictionary<string, int>(info.Levels);

			// The house's plan is asked for in the rules: the world makes its players before it has any houses.
			var houses = self.World.Map.Rules.Actors[SystemActors.World].TraitInfoOrDefault<MissionHousesInfo>();
			houseLevel = houses?.Houses.FirstOrDefault(h => h.Id == self.Owner.InternalName)?.TechLevel ?? 0;
			provided = Provided();
		}

		IEnumerable<string> ITechTreePrerequisite.ProvidesPrerequisites => provided;

		/// <summary>Whether the triggers let the house build a type, which they do with one whose level they never change.</summary>
		public bool Allows(string type)
		{
			return !levels.TryGetValue(type, out var level) || Allows(level);
		}

		public void Set(string type, int level)
		{
			levels[type] = level;
			provided = Provided();
			self.Trait<TechTree>().Update();
		}

		bool Allows(int level)
		{
			return level >= 0 && level <= houseLevel;
		}

		string[] Provided()
		{
			return levels.Where(l => Allows(l.Value)).Select(l => MissionTechLevelsInfo.PrerequisiteOf(l.Key))
				.OrderBy(name => name, StringComparer.Ordinal).ToArray();
		}
	}
}
