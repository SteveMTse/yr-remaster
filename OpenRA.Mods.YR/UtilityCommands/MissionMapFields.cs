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
using OpenRA.Mods.YR.Missions;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.UtilityCommands
{
	/// <summary>
	/// What stands where in the lines of a mission's map that place something, and in its pack of the ground: a line's
	/// fields have no names. Every line begins with the house, the type, the health and the cell.
	/// </summary>
	public static class MissionMapFields
	{
		const int NoGroup = -1;

		// A unit's veterancy is a number of hundredths, and each whole one is a rank.
		const int Rank = 100;

		// The bytes that the pack of the ground has for a cell, and the piece that it calls clear ground.
		const int CellSize = 11;
		const int ClearGround = 0xFFFF;

		static readonly Dictionary<string, Layout> Units = new()
		{
			{ "Units", new Layout("Unit", Facing: 5, Posture: 6, Veterancy: 8, Recruited: 12) },
			{ "Infantry", new Layout("Infantry", Facing: 7, Posture: 6, Veterancy: 9, Recruited: 12) },
			{ "Aircraft", new Layout("Aircraft", Facing: 5, Posture: 6, Veterancy: 8, Recruited: 10) }
		};

		// What a line says of a thing that ours don't have: the field, what it holds of a thing without that, and its name.
		static readonly Dictionary<string, (int Field, string Usual, string Name)[]> Unread = new()
		{
			{
				"Structures", new[]
				{
					(9, "1", "power switched off"),
					(10, "0", "an upgrade"),
					(11, "0", "a searchlight"),
					(16, "0", "its name shown")
				}
			},
			{ "Units", new[] { (10, "0", "a place on a bridge"), (11, "-1", "a unit to follow") } },
			{ "Infantry", new[] { (11, "0", "a place on a bridge") } },
			{ "Aircraft", Array.Empty<(int, string, string)>() }
		};

		// The original's words for what a unit does at first. One with any other does as its house's units do.
		static readonly Dictionary<string, Posture> Postures = new(StringComparer.OrdinalIgnoreCase)
		{
			{ "Guard", Posture.Guard },
			{ "Sticky", Posture.Sticky },
			{ "Area Guard", Posture.AreaGuard },
			{ "Hunt", Posture.Hunt },
			{ "Sleep", Posture.Sleep },
			{ "Harmless", Posture.Harmless }
		};

		/// <summary>What the things of a section are called in the map.yaml, before their key.</summary>
		public static string NameOf(string section)
		{
			return section == "Structures" ? "Structure" : Units[section].Name;
		}

		/// <summary>What the line of a section says of its thing that ours don't have.</summary>
		public static IEnumerable<string> Lacking(string section, string[] fields)
		{
			return Unread[section].Where(unread => fields[unread.Field] != unread.Usual).Select(unread => unread.Name);
		}

		public static WAngle FacingOf(string section, string[] fields)
		{
			var field = section == "Structures" ? 5 : Units[section].Facing;
			return WAngle.FromFacing((byte)(224 - Exts.ParseByteInvariant(fields[field])));
		}

		/// <summary>Where in its cell a soldier stands, or null if the line leaves that open.</summary>
		public static SubCell? SubCellOf(string[] fields)
		{
			return Exts.ParseInt32Invariant(fields[5]) switch
			{
				2 => (SubCell)3,
				3 => (SubCell)1,
				4 => (SubCell)2,
				_ => null
			};
		}

		/// <summary>The fields of a <see cref="MissionBuildingInit"/> that a building's line asks for.</summary>
		public static List<MiniYamlNode> PartsOfBuilding(string[] fields)
		{
			var parts = new List<MiniYamlNode>();
			if (fields[15] == "0")
				parts.Add(new MiniYamlNode(nameof(MissionBuildingInit.IsRepaired), "false"));

			if (fields[7] == "0")
				parts.Add(new MiniYamlNode(nameof(MissionBuildingInit.IsSold), "false"));

			return parts;
		}

		/// <summary>The fields of a <see cref="MissionUnitInit"/> that a unit's line asks for.</summary>
		public static List<MiniYamlNode> PartsOfUnit(string section, string[] fields)
		{
			var layout = Units[section];
			var parts = new List<MiniYamlNode>();
			if (Postures.TryGetValue(fields[layout.Posture], out var posture))
				parts.Add(new MiniYamlNode(nameof(MissionUnitInit.Posture), posture.ToString()));

			var rank = Exts.ParseInt32Invariant(fields[layout.Veterancy]) / Rank;
			if (rank > 0)
				parts.Add(new MiniYamlNode(nameof(MissionUnitInit.Rank), FieldSaver.FormatValue(rank)));

			var group = fields[layout.Veterancy + 1];
			if (Exts.ParseInt32Invariant(group) != NoGroup)
				parts.Add(new MiniYamlNode(nameof(MissionUnitInit.Group), group));

			if (fields[layout.Recruited] == "0")
				parts.Add(new MiniYamlNode(nameof(MissionUnitInit.IsRecruited), "false"));

			return parts;
		}

		/// <summary>The bytes of the unpacked ground of so many cells, with those that say that no more follow.</summary>
		public static int GroundSize(int cells)
		{
			return cells * CellSize + 4;
		}

		/// <summary>The cells of an unpacked ground that have one of the theater's pieces, and which.</summary>
		public static IEnumerable<(int X, int Y, ushort Piece)> PiecesOf(byte[] ground)
		{
			for (var start = 0; start + CellSize <= ground.Length; start += CellSize)
			{
				var piece = BitConverter.ToUInt16(ground, start + 4);
				if (piece != ClearGround)
					yield return (BitConverter.ToUInt16(ground, start), BitConverter.ToUInt16(ground, start + 2), piece);
			}
		}

		// The numbers of the fields of a section's units; the group follows the veterancy.
		sealed record Layout(string Name, int Facing, int Posture, int Veterancy, int Recruited);
	}
}
