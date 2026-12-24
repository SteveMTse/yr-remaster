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

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>The things of a mission that its rules refer to by a name, an ID, a number or a key.</summary>
	public enum MissionPart
	{
		House, Trigger, Tag, Team, Script, Waypoint, Superweapon, Crate, Animation, Sound, Speech, Text, Music,

		/// <summary>One of the difficulties that the lobby offers for the mission.</summary>
		Difficulty,

		/// <summary>The type of an actor that counts among its house's forces, as MissionActor says. A lamp doesn't.</summary>
		Actor,

		/// <summary>The type of such an actor that is a building.</summary>
		Building,

		/// <summary>The type of such an actor that is none.</summary>
		Unit,

		/// <summary>The type of an actor that takes up ground as buildings do, be it a wall or a tree.</summary>
		Structure,

		/// <summary>A type whose level the mission may change, which every player's MissionTechLevels names.</summary>
		TechLevel,

		/// <summary>The type of an actor that is one of the original's particle systems.</summary>
		ParticleSystem
	}

	/// <summary>
	/// Marks a field that names one of a mission's parts, or several, so that the lint can tell when there is none such. A
	/// field that is null names nothing.
	/// </summary>
	[AttributeUsage(AttributeTargets.Field)]
	public sealed class MissionReferenceAttribute : Attribute
	{
		public readonly MissionPart To;

		public MissionReferenceAttribute(MissionPart to)
		{
			To = to;
		}
	}
}
