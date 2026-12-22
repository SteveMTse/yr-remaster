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

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>What an AI trigger asks of the world.</summary>
	public enum AICondition
	{
		Always,

		/// <summary>How many of a type the house's enemy has.</summary>
		EnemyOwns,

		/// <summary>How many of a type the house has itself.</summary>
		OwnerOwns,

		/// <summary>How many of a type nobody's house has.</summary>
		NeutralOwns,

		/// <summary>Whether the enemy uses more power than it makes.</summary>
		EnemyPowerLow,

		/// <summary>Whether the enemy makes no power at all.</summary>
		EnemyPowerOut,

		/// <summary>How much the enemy has to spend.</summary>
		EnemyCredits,

		IronCurtainReady,
		ChronosphereReady
	}

	/// <summary>How what an AI trigger counted has to compare with its amount.</summary>
	public enum AIComparison { Less, AtMost, Exactly, AtLeast, More, Not }

	/// <summary>The side that a house has to be of for an AI trigger.</summary>
	public enum AISide { Any, Allied, Soviet, Yuri }

	/// <summary>
	/// One AI trigger, as the mission's rules give it: the teams that a computer's house may make of its own accord, when,
	/// and how likely.
	/// </summary>
	public sealed class MissionAITriggerInfo
	{
		[FieldLoader.Ignore]
		public readonly string Id;

		[Desc("What the map calls the AI trigger, for reports.")]
		public readonly string Name = null;

		[MissionReference(MissionPart.House)]
		[Desc("The house that it is for. Without one it is for every house.")]
		public readonly string House = null;

		[FieldLoader.Require]
		[MissionReference(MissionPart.Team)]
		[Desc("The types of the teams that the house makes, one or two.")]
		public readonly string[] Teams = Array.Empty<string>();

		[Desc("The technology that a house needs for it.")]
		public readonly int TechLevel = 0;

		[Desc("What has to hold.")]
		public readonly AICondition Condition = AICondition.Always;

		[MissionReference(MissionPart.Actor)]
		[Desc("What is counted, if the condition asks who owns a type.")]
		public readonly string Type = null;

		[Desc("How the count, or the credits, has to compare with the amount.")]
		public readonly AIComparison Comparison = AIComparison.Less;

		[Desc("The amount.")]
		public readonly int Amount = 0;

		[Desc("How likely a house is to draw it among those whose conditions hold, as the mission starts.")]
		public readonly int Weight = 0;

		[Desc("The weight that failures leave it.")]
		public readonly int LeastWeight = 0;

		[Desc("The weight that successes take it to.")]
		public readonly int MostWeight = 0;

		[Desc("The side that it is for.")]
		public readonly AISide Side = AISide.Any;

		[Desc("Whether its teams are there to defend their house's base.")]
		public readonly bool DefendsBase = false;

		[MissionReference(MissionPart.Difficulty)]
		[Desc("The difficulties that it exists in. Empty for all.")]
		public readonly HashSet<string> Difficulties = new();

		public MissionAITriggerInfo(string id)
		{
			Id = id;
		}

		/// <summary>Whether what was counted compares with the amount as the trigger asks.</summary>
		public bool IsMetBy(int count)
		{
			return Comparison switch
			{
				AIComparison.Less => count < Amount,
				AIComparison.AtMost => count <= Amount,
				AIComparison.Exactly => count == Amount,
				AIComparison.AtLeast => count >= Amount,
				AIComparison.More => count > Amount,
				_ => count != Amount
			};
		}
	}
}
