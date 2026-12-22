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

using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[TraitLocation(SystemActors.Player)]
	[Desc("The crew that a side's buildings let out (D-155): its soldier, engineer and technician, and how much of a",
		"building's refund each of them stands for. Put one on the player actor for each side; a side without one lets",
		"nobody out.")]
	public sealed class SideCrewInfo : TraitInfo<SideCrew>, IRulesetLoaded
	{
		[FieldLoader.Require]
		[Desc("The side, as the factions' Side names it.")]
		public readonly string Side = null;

		[ActorReference]
		[FieldLoader.Require]
		[Desc("The side's soldier, who makes up most of a crew.")]
		public readonly string Crew = null;

		[ActorReference]
		[FieldLoader.Require]
		[Desc("The engineer that a building which builds buildings may let out.")]
		public readonly string Engineer = null;

		[ActorReference]
		[FieldLoader.Require]
		[Desc("The technician that an armed building may let out.")]
		public readonly string Technician = null;

		[Desc("How much of a building's refund one crew member stands for. Zero or less gives no crew.")]
		public readonly int SurvivorDivisor = 0;

		void IRulesetLoaded<ActorInfo>.RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			foreach (var other in ai.TraitInfos<SideCrewInfo>())
				if (other != this && other.Side == Side)
					throw new YamlException($"{ai.Name}: two SideCrews are for the side `{Side}`.");
		}
	}

	public sealed class SideCrew { }
}
