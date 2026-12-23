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
using OpenRA.Graphics;
using OpenRA.Mods.YR.Graphics;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[TraitLocation(SystemActors.World)]
	[Desc("Holds the radiation that weapons leave on the ground, as the original's radiation sites: each fades evenly to",
		"nothing in steps over a time that its level sets, and harms the units on its cells (docs/design/radiation.md).")]
	public class RadiationLayerInfo : TraitInfo, IRulesetLoaded
	{
		// The most whole cells that a site may reach: the layer counts its shares exactly up to there.
		public const int MaxSpread = 32;

		[Desc("Ticks that a site lasts for each level of its radiation.")]
		public readonly int DurationMultiple = 1;

		[Desc("Ticks between the steps in which a site's radiation fades.")]
		public readonly int LevelDelay = 1;

		[Desc("The most radiation that a site may hold, and that harms a unit.")]
		public readonly int LevelMax = 1;

		[Desc("Ticks of the game between the times that radiation harms the units on it.")]
		public readonly int ApplicationDelay = 1;

		[Desc("Percentage of the radiation under a unit that it loses as hit points each time.")]
		public readonly int LevelFactor = 0;

		[Desc("Colour of the ground that has radiation.")]
		public readonly Color Color = Color.FromArgb(0, 255, 0);

		[Desc("Alpha of a cell with the least radiation: enough to show on grass (D-244).")]
		public readonly int Darkest = 48;

		[Desc("Alpha of a cell with the most radiation: little enough to show the ground under it (D-244).")]
		public readonly int Brightest = 144;

		[Desc("Height above the ground at which the tint is drawn.")]
		public readonly int ZOffset = 512;

		public override object Create(ActorInitializer init) { return new RadiationLayer(init.World, this); }

		void IRulesetLoaded<ActorInfo>.RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			Require(nameof(DurationMultiple), DurationMultiple, 1, int.MaxValue);
			Require(nameof(LevelDelay), LevelDelay, 1, int.MaxValue);
			Require(nameof(LevelMax), LevelMax, 1, int.MaxValue);
			Require(nameof(ApplicationDelay), ApplicationDelay, 1, int.MaxValue);
			Require(nameof(LevelFactor), LevelFactor, 0, int.MaxValue);
			Require(nameof(Darkest), Darkest, 0, 255);
			Require(nameof(Brightest), Brightest, Darkest, 255);

			// A site's duration is a level times DurationMultiple, a cell's share the reach times a level times the steps,
			// and a unit's harm a level times LevelFactor: each has to fit the whole numbers that hold it.
			var duration = (long)LevelMax * DurationMultiple;
			var share = (decimal)MaxSpread * WDist.FromCells(1).Length * LevelMax * (duration / LevelDelay);
			var harm = (long)LevelMax * LevelFactor;
			if (duration > int.MaxValue || share > long.MaxValue || harm > int.MaxValue)
				throw new YamlException($"RadiationLayer: LevelMax {LevelMax}, DurationMultiple {DurationMultiple} and "
					+ $"LevelFactor {LevelFactor} are too large to count exactly.");
		}

		static void Require(string field, int value, int least, int most)
		{
			if (value < least || value > most)
				throw new YamlException(most == int.MaxValue
					? $"RadiationLayer's {field} must be at least {least}, was {value}."
					: $"RadiationLayer's {field} must be from {least} to {most}, was {value}.");
		}
	}

	public sealed class RadiationLayer : ITick, ITickRender, IRender, ISync
	{
		public readonly RadiationLayerInfo Info;
		readonly Map map;
		readonly RadiationField field;

		// What the player has seen of the radiation: cells that changed are drawn anew once they are in sight.
		readonly HashSet<CPos> changed = new();
		readonly List<CPos> seen = new();
		readonly Dictionary<CPos, RadiationCell> shown = new();
		readonly List<IRenderable> renderables = new();

		public RadiationLayer(World world, RadiationLayerInfo info)
		{
			Info = info;
			map = world.Map;
			field = new RadiationField(info.DurationMultiple, info.LevelDelay, info.LevelMax, cell => changed.Add(cell));
		}

		// The sites hold what harms the units, so a game whose sites differ goes out of sync.
		[Sync]
		public int SiteCount => field.SiteCount;

		/// <summary>The radiation under a unit on the cell, held to the most.</summary>
		public int LevelAt(CPos cell) { return field.LevelAt(cell); }

		/// <summary>
		/// Leaves a shot's radiation on the cell it hits, reaching as many whole cells as the spread, from one to
		/// <see cref="RadiationLayerInfo.MaxSpread"/>.
		/// </summary>
		public void Irradiate(CPos cell, int spread, int level)
		{
			if (spread < 1 || spread > RadiationLayerInfo.MaxSpread)
				throw new ArgumentOutOfRangeException(nameof(spread), spread, "A site reaches from one cell to MaxSpread.");

			if (level <= 0 || !map.Contains(cell) || field.Strengthen(cell, spread, level))
				return;

			var reach = WDist.FromCells(spread).Length;
			field.Create(cell, spread, reach, level, CellsReached(cell, spread, reach));
		}

		ReachedCell[] CellsReached(CPos center, int spread, int reach)
		{
			var cells = new List<ReachedCell>();
			foreach (var cell in map.FindTilesInCircle(center, spread))
			{
				var share = RadiationField.ShareAt(cell - center, reach);
				if (share > 0)
					cells.Add(new ReachedCell(cell, share));
			}

			return cells.ToArray();
		}

		void ITick.Tick(Actor self) { field.Tick(); }

		void ITickRender.TickRender(WorldRenderer wr, Actor self)
		{
			if (changed.Count == 0)
				return;

			var world = self.World;
			foreach (var cell in changed)
				if (!world.FogObscures(cell))
					seen.Add(cell);

			if (seen.Count == 0)
				return;

			foreach (var cell in seen)
			{
				changed.Remove(cell);
				var level = field.LevelAt(cell);
				if (level == 0)
					shown.Remove(cell);
				else if (shown.TryGetValue(cell, out var shownCell))
					shownCell.Alpha = AlphaOf(level);
				else
					shown.Add(cell, new RadiationCell(map, cell, Info.Color, AlphaOf(level), Info.ZOffset));
			}

			seen.Clear();
			renderables.Clear();
			renderables.AddRange(shown.Values);
		}

		int AlphaOf(int level)
		{
			return Info.Darkest + (int)((long)(Info.Brightest - Info.Darkest) * (level - 1) / Math.Max(Info.LevelMax - 1, 1));
		}

		IEnumerable<IRenderable> IRender.Render(Actor self, WorldRenderer wr) { return renderables; }

		IEnumerable<Rectangle> IRender.ScreenBounds(Actor self, WorldRenderer wr) { return Array.Empty<Rectangle>(); }
	}
}
