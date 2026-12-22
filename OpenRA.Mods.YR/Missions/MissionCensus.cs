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
using System.Numerics;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>
	/// What every house of a mission has and what it lost, kept as its units and buildings come and go, so that the
	/// triggers that ask on every tick don't have to look through the world.
	/// </summary>
	/// <typeparam name="THouse">What tells one house from another.</typeparam>
	public sealed class MissionCensus<THouse>
	{
		static readonly int Kinds = BitOperations.PopCount((uint)MissionForces.All);

		readonly Dictionary<THouse, Tally> tallies = new();
		readonly Dictionary<string, int> everyones = new();

		public void Add(THouse house, MissionForces forces, string type)
		{
			Change(house, forces, type, 1);
		}

		public void Remove(THouse house, MissionForces forces, string type)
		{
			Change(house, forces, type, -1);
		}

		/// <summary>Counts something of the house's as lost to an enemy, beside its removal.</summary>
		public void Lose(THouse house, MissionForces forces)
		{
			AddEach(TallyOf(house).Lost, forces, 1);
		}

		/// <summary>How many of these forces the house has.</summary>
		public int Count(THouse house, MissionForces forces)
		{
			return tallies.TryGetValue(house, out var tally) ? Sum(tally.Here, forces) : 0;
		}

		/// <summary>How many of these forces the house has lost since the mission began.</summary>
		public int CountLost(THouse house, MissionForces forces)
		{
			return tallies.TryGetValue(house, out var tally) ? Sum(tally.Lost, forces) : 0;
		}

		/// <summary>How many of this type the house has.</summary>
		public int CountType(THouse house, string type)
		{
			return tallies.TryGetValue(house, out var tally) ? tally.Types.GetValueOrDefault(type) : 0;
		}

		/// <summary>How many of this type there are, whoever has them.</summary>
		public int CountType(string type)
		{
			return everyones.GetValueOrDefault(type);
		}

		void Change(THouse house, MissionForces forces, string type, int by)
		{
			var tally = TallyOf(house);
			AddEach(tally.Here, forces, by);
			tally.Types[type] = tally.Types.GetValueOrDefault(type) + by;
			everyones[type] = everyones.GetValueOrDefault(type) + by;
		}

		Tally TallyOf(THouse house)
		{
			if (!tallies.TryGetValue(house, out var tally))
				tallies.Add(house, tally = new Tally());

			return tally;
		}

		static void AddEach(int[] counts, MissionForces forces, int by)
		{
			for (var kind = 0; kind < Kinds; kind++)
				if (((int)forces & 1 << kind) != 0)
					counts[kind] += by;
		}

		static int Sum(int[] counts, MissionForces forces)
		{
			var sum = 0;
			for (var kind = 0; kind < Kinds; kind++)
				if (((int)forces & 1 << kind) != 0)
					sum += counts[kind];

			return sum;
		}

		sealed class Tally
		{
			public readonly int[] Here = new int[Kinds];
			public readonly int[] Lost = new int[Kinds];
			public readonly Dictionary<string, int> Types = new();
		}
	}
}
