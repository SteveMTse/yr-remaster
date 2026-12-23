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
using System.IO;
using System.Linq;
using OpenRA.FileSystem;
using OpenRA.Mods.Common;
using OpenRA.Mods.Common.FileFormats;
using OpenRA.Mods.Common.Terrain;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.RA2.UtilityCommands;
using OpenRA.Mods.YR.Missions;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.UtilityCommands
{
	/// <summary>
	/// Makes a mission's map of the original's: the ground, the overlays and whatever stands on it, each thing of its house
	/// and under the name that the mission's triggers know it by. What the map says beside, its players among it, comes from
	/// a file that tools/import/mission_map.py wrote (docs/design/mission-maps.md).
	/// </summary>
	public sealed class ImportMissionCommand : ImportRA2MapCommand, IUtilityCommand
	{
		const string Neutral = "Neutral";
		const int FullHealth = 256;

		// A map tells which picture of a wall it has. Each level of damage has one for every way to have walls beside it.
		const int PicturesPerLevel = 16;

		// The overlays that the decks of high bridges are made of, one for each step along the middle of the deck. The YAML
		// check makes sure that the art listing joins their actors to their neighbours (CheckHighBridgePieces).
		internal static readonly IReadOnlyDictionary<byte, string> HighBridges = new Dictionary<byte, string>
		{
			{ 0x18, "bridge1" },
			{ 0x19, "bridge2" },
			{ 0xED, "bridgb1" },
			{ 0xEE, "bridgb2" }
		};

		// The walls. Upstream's importer of maps lacks some of them, and doesn't read how damaged one is.
		static readonly Dictionary<byte, string> Walls = new()
		{
			{ 0x00, "gasand" },
			{ 0x02, "gawall" },
			{ 0x1A, "nawall" },
			{ 0xCB, "cafncb" },
			{ 0xCC, "cafncw" },
			{ 0xF0, "cakrmw" },
			{ 0xF1, "cafncp" },
			{ 0xF3, "gafwll" }
		};

		// At how much health, in percent, our walls show the pictures of each level.
		static readonly int[] HealthByLevel = { 100, 49, 24 };

		// The rocks of the Moon, whose theater upstream doesn't have.
		static readonly Dictionary<byte, string> Rocks = new()
		{
			{ 0xF4, "lunrk1" },
			{ 0xF5, "lunrk2" },
			{ 0xF6, "lunrk3" },
			{ 0xF7, "lunrk4" },
			{ 0xF8, "lunrk5" },
			{ 0xF9, "lunrk6" }
		};

		// What a map.yaml has that comes from the header, beside its bounds, which are set once the ground is there.
		static readonly string[] HeaderKeys =
		{
			"Title", "Author", "Categories", "Visibility", "Bounds", "Players", "Rules", "Weapons", "Sequences", "FluentMessages"
		};

		readonly Dictionary<CPos, HighBridgeWay> decks = new();
		readonly List<MiniYamlNode> walls = new();
		readonly SortedDictionary<string, int> leftOut = new(StringComparer.Ordinal);
		HashSet<string> types;
		HashSet<string> houses;

		string IUtilityCommand.Name => "--import-mission";

		bool IUtilityCommand.ValidateArguments(string[] args) => args.Length == 4;

		[Desc("MAP", "HEADER", "FOLDER", "Convert a mission's MAP into the FOLDER, which holds the files that its rules name. "
			+ "HEADER is a map.yaml that lacks the ground and the actors.")]
		void IUtilityCommand.Run(Utility utility, string[] args)
		{
			// HACK: The engine code assumes that Game.ModData is set.
			Game.ModData = utility.ModData;

			IniFile file;
			using (var stream = File.OpenRead(args[1]))
				file = new IniFile(stream);

			var header = new MiniYaml("", MiniYaml.FromFile(args[2]));
			var folder = new Folder(args[3]);
			var size = SizeOf(file);
			var map = NewMap(file, size, header);
			types = map.Rules.Actors.Keys.Concat(TypesOf(folder)).ToHashSet();
			houses = new MapPlayers(map.PlayerDefinitions).Players.Keys.ToHashSet();

			ReadTiles(map, file, size);
			foreach (var section in new[] { "Structures", "Units", "Infantry", "Aircraft" })
				ReadActors(map, file, section, size);

			ReadTerrainActors(map, file, size);
			ReadWaypoints(map, file, size);
			ReadOverlay(map, file, size);
			Place(map, walls);
			ReadLighting(map, file);
			AddDecks(map);

			var bounds = FieldLoader.GetValue<Rectangle>("Bounds", TextOf(header, "Bounds"));
			var bottom = LastRow(bounds, position => map.Unproject(position).Count > 0);
			map.SetBounds(new PPos(bounds.Left, bounds.Top), new PPos(bounds.Right - 1, bottom));
			map.Save(folder);

			foreach (var (what, count) in leftOut)
				Console.WriteLine($"left out: {count} of {what}");
		}

		void LeaveOut(string what, int count = 1)
		{
			leftOut[what] = leftOut.GetValueOrDefault(what) + count;
		}

		/// <summary>
		/// The last row of a map's bounds, or the last above it with ground in the row beneath. High ground is drawn further up,
		/// so where a map ends with it nothing fills its lowest rows, and the engine makes no preview of a map without ground
		/// right below its bounds (Map.GetCellSpaceBounds).
		/// </summary>
		public static int LastRow(Rectangle bounds, Func<PPos, bool> hasGround)
		{
			for (var row = bounds.Bottom - 1; row > bounds.Top; row--)
				for (var column = bounds.Left; column < bounds.Right; column++)
					if (hasGround(new PPos(column, row + 1)))
						return row;

			return bounds.Top;
		}

		static string TextOf(MiniYaml header, string key)
		{
			return header.NodeWithKey(key).Value.Value;
		}

		static int2 SizeOf(IniFile file)
		{
			var size = file.GetSection("Map").GetValue("Size", "").Split(',').Select(Exts.ParseInt32Invariant).ToArray();
			return new int2(size[2], size[3]);
		}

		Map NewMap(IniFile file, int2 size, MiniYaml header)
		{
			var unknown = header.Nodes.Select(node => node.Key).Except(HeaderKeys).ToArray();
			if (unknown.Length > 0)
				throw new InvalidDataException($"The header has {string.Join(", ", unknown)}, which no map is given.");

			var tileset = file.GetSection("Map").GetValue("Theater", "");
			if (!Game.ModData.DefaultTerrainInfo.TryGetValue(tileset, out var terrain))
				throw new InvalidDataException($"The mod has no tileset {tileset}.");

			var width = size.X + Cordon.Left + Cordon.Right;
			var height = 2 * size.Y + Cordon.Top + Cordon.Bottom;
			return new Map(Game.ModData, terrain, width, height)
			{
				Title = TextOf(header, "Title"),
				Author = TextOf(header, "Author"),
				RequiresMod = Game.ModData.Manifest.Id,
				Visibility = FieldLoader.GetValue<MapVisibility>("Visibility", TextOf(header, "Visibility")),
				Categories = FieldLoader.GetValue<string[]>("Categories", TextOf(header, "Categories")),
				PlayerDefinitions = header.NodeWithKey("Players").Value.Nodes,
				RuleDefinitions = header.NodeWithKey("Rules").Value,
				WeaponDefinitions = header.NodeWithKeyOrDefault("Weapons")?.Value,
				SequenceDefinitions = header.NodeWithKeyOrDefault("Sequences")?.Value,
				FluentMessageDefinitions = header.NodeWithKeyOrDefault("FluentMessages")?.Value
			};
		}

		/// <summary>The types that the rules in the map's folder have, which may be more than the mod's.</summary>
		static IEnumerable<string> TypesOf(IReadOnlyPackage folder)
		{
			return folder.Contents.Where(name => name.EndsWith(".yaml", StringComparison.Ordinal) && name != "map.yaml")
				.SelectMany(name => MiniYaml.FromStream(folder.GetStream(name), name))
				.Select(node => node.Key.ToLowerInvariant());
		}

		protected override void ReadTiles(Map map, IniFile file, int2 fullSize)
		{
			// The engine's importer lays clear ground without a word where the theater lacks a piece.
			base.ReadTiles(map, file, fullSize);

			var data = Convert.FromBase64String(string.Concat(file.GetSection("IsoMapPack5").Select(line => line.Value)));
			var ground = new byte[MissionMapFields.GroundSize((fullSize.X * 2 - 1) * fullSize.Y)];
			UnpackLZO(data, ground);

			var pieces = ((ITemplatedTerrainInfo)map.Rules.TerrainInfo).Templates;
			var lacking = MissionMapFields.PiecesOf(ground)
				.Count(cell => !pieces.ContainsKey(cell.Piece) && map.Tiles.Contains(ToMPos(cell.X, cell.Y, fullSize.X)));

			if (lacking > 0)
				LeaveOut("the ground's cells, whose piece the theater lacks", lacking);
		}

		protected override void ReadActors(Map map, IniFile file, string type, int2 fullSize)
		{
			var nodes = new List<MiniYamlNode>();
			foreach (var (key, line) in file.GetSection(type, true))
			{
				// Every line begins with the house, the type, the health and the cell.
				var fields = line.Split(',');
				var place = ToMPos(Exts.ParseInt32Invariant(fields[3]), Exts.ParseInt32Invariant(fields[4]), fullSize.X);
				var actor = NewActor(fields[1], place.ToCPos(map), fields[0]);
				if (actor == null)
					continue;

				foreach (var lacking in MissionMapFields.Lacking(type, fields))
					LeaveOut($"{lacking}, which ours don't have");

				var health = Exts.ParseInt32Invariant(fields[2]);
				if (health != FullHealth)
					actor.Add(new HealthInit(100 * health / FullHealth));

				actor.Add(new FacingInit(MissionMapFields.FacingOf(type, fields)));
				if (type == "Structures")
					AddMissionParts(actor, new MissionBuildingInit(), MissionMapFields.PartsOfBuilding(fields));
				else
					AddMissionParts(actor, new MissionUnitInit(), MissionMapFields.PartsOfUnit(type, fields));

				if (type == "Infantry" && SharesCell(map.Rules.Actors.GetValueOrDefault(actor.Type))
					&& MissionMapFields.SubCellOf(fields) is { } subCell)
					actor.Add(new SubCellInit(subCell));

				nodes.Add(new MiniYamlNode(MissionMapFields.NameOf(type) + key, actor.Save()));
			}

			Place(map, nodes);
		}

		/// <summary>
		/// Whether several of a type stand in one cell. The original has a place in its cell for each thing that it lists as
		/// infantry, be it a giant that ours give the whole cell. Null, a type that only the mission has, is a soldier.
		/// </summary>
		public static bool SharesCell(ActorInfo type)
		{
			return type == null || type.TraitInfoOrDefault<IOccupySpaceInfo>() is { SharesCell: true };
		}

		static void AddMissionParts(ActorReference actor, CompositeActorInit init, List<MiniYamlNode> parts)
		{
			if (parts.Count == 0)
				return;

			init.Initialize(new MiniYaml("", parts));
			actor.Add(init);
		}

		/// <summary>An actor of a type at a cell, or null if there is no such actor, which is noted.</summary>
		ActorReference NewActor(string type, CPos cell, string house)
		{
			var name = type.ToLowerInvariant();
			if (!types.Contains(name))
			{
				LeaveOut($"{name}, for which the mod has no actor");
				return null;
			}

			if (!houses.Contains(house))
				throw new InvalidDataException($"The map has no house {house}, which has a {type}.");

			return new ActorReference(name) { new LocationInit(cell), new OwnerInit(house) };
		}

		static void Place(Map map, IEnumerable<MiniYamlNode> nodes)
		{
			map.ActorDefinitions = map.ActorDefinitions.Concat(nodes).ToArray();
		}

		protected override void ReadTerrainActors(Map map, IniFile file, int2 fullSize)
		{
			ReadNumberedCells(map, file.GetSection("Terrain", true).Select(line => (line.Value, line.Key, "Terrain" + line.Key)), fullSize);
		}

		protected override void ReadWaypoints(Map map, IniFile file, int2 fullSize)
		{
			ReadNumberedCells(map, file.GetSection("Waypoints", true).Select(line => ("waypoint", line.Value, "Waypoint" + line.Key)), fullSize);
		}

		/// <summary>Places what a map lists by a single number for its cell: the row's thousandfold, and the column.</summary>
		void ReadNumberedCells(Map map, IEnumerable<(string Type, string Cell, string Name)> things, int2 fullSize)
		{
			var nodes = new List<MiniYamlNode>();
			foreach (var (type, number, name) in things)
			{
				var (row, column) = Math.DivRem(Exts.ParseInt32Invariant(number), 1000);
				var actor = NewActor(type, ToMPos(column, row, fullSize.X).ToCPos(map), Neutral);
				if (actor != null)
					nodes.Add(new MiniYamlNode(name, actor.Save()));
			}

			Place(map, nodes);
		}

		protected override bool TryHandleOverlayToActorInner(
			CPos cell, byte[] overlayPack, CellLayer<int> overlayIndex, byte overlayType, out ActorReference actorReference)
		{
			// Only TryHandleOtherOverlayInner is told how damaged a wall is.
			actorReference = null;
			if (Walls.ContainsKey(overlayType))
				return false;

			if (Rocks.TryGetValue(overlayType, out var rock))
			{
				actorReference = NewActor(rock, cell, Neutral);
				return true;
			}

			if (!HighBridges.TryGetValue(overlayType, out var type))
				return base.TryHandleOverlayToActorInner(cell, overlayPack, overlayIndex, overlayType, out actorReference);

			decks.Add(cell, type.EndsWith('1') ? HighBridgeWay.X : HighBridgeWay.Y);
			actorReference = NewActor(type, cell, Neutral);
			return true;
		}

		protected override bool TryHandleOtherOverlayInner(
			Map map, CPos cell, byte[] overlayDataPack, CellLayer<int> overlayIndex, byte overlayType)
		{
			if (!Walls.TryGetValue(overlayType, out var type))
				return false;

			var wall = NewActor(type, cell, Neutral);
			if (wall == null)
				return true;

			var health = HealthOfWall(overlayDataPack[overlayIndex[cell]]);
			if (health < HealthByLevel[0])
				wall.Add(new HealthInit(health));

			walls.Add(new MiniYamlNode($"Wall{walls.Count}", wall.Save()));
			return true;
		}

		/// <summary>The health, in percent, of a wall that a map gives this picture.</summary>
		public static int HealthOfWall(byte picture)
		{
			return HealthByLevel[Math.Min(picture / PicturesPerLevel, HealthByLevel.Length - 1)];
		}

		/// <summary>Tells the world of each high bridge, so that units can cross on its deck.</summary>
		void AddDecks(Map map)
		{
			var bridges = HighBridgeDecks.Find(decks, cell => map.Height.Contains(cell) ? map.Height[cell] : (byte)0);
			var cut = decks.Count - bridges.Sum(bridge => bridge.Length - 1);
			if (cut > 0)
				LeaveOut("the deck of a high bridge that leads nowhere, which is only seen", cut);

			if (bridges.Count == 0)
				return;

			var traits = new List<MiniYamlNode> { new("ElevatedBridgeLayer", "") };
			traits.AddRange(bridges.Select((bridge, i) => new MiniYamlNode($"ElevatedBridgePlaceholder@{i}", "", new[]
			{
				new MiniYamlNode("Location", FieldSaver.FormatValue(bridge.Location)),
				new MiniYamlNode("Orientation", bridge.Way.ToString()),
				new MiniYamlNode("Length", FieldSaver.FormatValue(bridge.Length)),
				new MiniYamlNode("Height", FieldSaver.FormatValue(bridge.Height))
			})));

			map.RuleDefinitions = map.RuleDefinitions.WithNodesAppended(new[] { new MiniYamlNode("World", "", traits) });
		}
	}
}
