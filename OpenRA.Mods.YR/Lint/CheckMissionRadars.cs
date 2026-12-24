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
using System.Reflection;
using OpenRA.Mods.Cnc.Traits;
using OpenRA.Mods.Common.Lint;
using OpenRA.Mods.YR.Traits;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Lint
{
	/// <summary>
	/// Checks that a mission follows each darkening of the map by a spy as the engine has it: a building on which a spy
	/// who gets in darkens its owner's map, by the engine's <c>InfiltrateForExploration</c>, has <c>MissionRadar</c> for
	/// the same spies, and no other building has it. The engine keeps that trait's info to itself, so
	/// <c>MissionRadar</c> names the spies again, and this check finds the engine's by its name.
	/// </summary>
	public class CheckMissionRadars : ILintRulesPass
	{
		// A renamed type or field fails the lint loudly rather than going unchecked.
		static readonly Type DarkensInfoType =
			typeof(InfiltratesInfo).Assembly.GetType("OpenRA.Mods.Cnc.Traits.InfiltrateForExplorationInfo", throwOnError: true);
		static readonly FieldInfo DarkensTypes = DarkensInfoType.GetField("Types")
			?? throw new InvalidOperationException("The engine's InfiltrateForExplorationInfo no longer has Types.");

		void ILintRulesPass.Run(Action<string> emitError, Action<string> emitWarning, ModData modData, Ruleset rules)
		{
			// Only a mission keeps what the player explores.
			if (rules.Actors[SystemActors.World].HasTraitInfo<MissionTriggersInfo>())
				Check(emitError, rules.Actors.Values);
		}

		/// <summary>
		/// Reports each of the <paramref name="actors"/> on which a spy darkens its owner's map where no
		/// <c>MissionRadar</c> follows it for the same spies, and each with a <c>MissionRadar</c> where none darkens it.
		/// </summary>
		public static void Check(Action<string> emitError, IEnumerable<ActorInfo> actors)
		{
			foreach (var actor in actors)
			{
				var radar = actor.TraitInfoOrDefault<MissionRadarInfo>();
				var isDarkened = false;
				foreach (var info in actor.TraitInfos<TraitInfo>())
				{
					if (info.GetType() != DarkensInfoType)
						continue;

					isDarkened = true;
					var types = (BitSet<TargetableType>)DarkensTypes.GetValue(info);
					if (radar == null)
						emitError($"Actor type `{actor.Name}`: spies of the types {types} darken its owner's map, "
							+ "but it has no MissionRadar to tell a mission so.");
					else if (radar.Types != types)
						emitError($"Actor type `{actor.Name}`: spies of the types {types} darken its owner's map, "
							+ $"but its MissionRadar follows those of {radar.Types}.");
				}

				if (radar != null && !isDarkened)
					emitError($"Actor type `{actor.Name}` has a MissionRadar, but no spy darkens its owner's map there.");
			}
		}
	}
}
