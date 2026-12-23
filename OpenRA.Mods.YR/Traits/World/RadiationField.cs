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

namespace OpenRA.Mods.YR.Traits
{
	/// <summary>A cell that a radiation site reaches, and how much nearer to the site's own cell it is than the reach.</summary>
	public readonly struct ReachedCell
	{
		public readonly CPos Cell;
		public readonly int Share;

		public ReachedCell(CPos cell, int share)
		{
			Cell = cell;
			Share = share;
		}
	}

	/// <summary>
	/// The radiation sites of a game and the radiation that they give each cell, as the original's do, in whole numbers
	/// (docs/design/radiation.md). A site fades evenly to nothing in steps over a time that its level sets.
	/// </summary>
	public sealed class RadiationField
	{
		sealed class Site
		{
			public readonly CPos Center;
			public readonly int Spread;
			public readonly int Reach;
			public readonly ReachedCell[] Cells;

			// What the site gives each of its cells now, to be taken back when it changes.
			public readonly int[] Given;

			public int Level;
			public int Duration;
			public int TimeLeft;
			public int Steps;
			public int TicksToStep;

			public Site(CPos center, int spread, int reach, ReachedCell[] cells)
			{
				Center = center;
				Spread = spread;
				Reach = reach;
				Cells = cells;
				Given = new int[cells.Length];
			}

			public bool Spent => TimeLeft <= 0;
		}

		static readonly Predicate<Site> IsSpent = site => site.Spent;

		static readonly int CellLength = WDist.FromCells(1).Length;

		readonly int durationMultiple;
		readonly int levelDelay;
		readonly int levelMax;
		readonly Action<CPos> changed;

		// The sites in the order they came, which is the order they fade in.
		readonly List<Site> sites = new();

		// What all the sites give a cell; read by cell only, never walked. Many sites may reach one cell, each with as
		// much as the most, so the sum is held in 64 bits and only what harms is held to the most.
		readonly Dictionary<CPos, long> levels = new();

		// `changed` is told of each cell whose radiation changes.
		public RadiationField(int durationMultiple, int levelDelay, int levelMax, Action<CPos> changed)
		{
			this.durationMultiple = durationMultiple;
			this.levelDelay = levelDelay;
			this.levelMax = levelMax;
			this.changed = changed;
		}

		public int SiteCount => sites.Count;

		/// <summary>
		/// How much nearer to a site's own cell than its reach a cell is, by the offset between them in cells, or none
		/// beyond the reach. Distance runs over the grid of cells, whatever the ground's height (docs/design/radiation.md).
		/// </summary>
		public static int ShareAt(CVec offset, int reach)
		{
			var distance = (int)Exts.ISqrt((long)offset.LengthSquared * CellLength * CellLength);
			return distance < reach ? reach - distance : 0;
		}

		/// <summary>The radiation that harms a unit on the cell: what every site that reaches it gives, held to the most.</summary>
		public int LevelAt(CPos cell)
		{
			return levels.TryGetValue(cell, out var level) ? (int)Math.Min(level, levelMax) : 0;
		}

		/// <summary>
		/// Adds a shot's level to the site of the same spread whose own cell this is, as the original does: what is left of
		/// the site, plus the shot's, held to the most, starting its time anew. Returns false if there is no such site.
		/// </summary>
		public bool Strengthen(CPos center, int spread, int level)
		{
			for (var i = 0; i < sites.Count; i++)
			{
				var site = sites[i];
				if (site.Center != center || site.Spread != spread)
					continue;

				var left = (int)((long)site.Level * site.TimeLeft / site.Duration);
				Start(site, left + Math.Min(level, levelMax - left));
				if (site.Spent)
					sites.RemoveAt(i);

				return true;
			}

			return false;
		}

		/// <summary>
		/// Makes a site on the cell with the shot's level, held to the most, that reaches the cells given; a cell's share
		/// comes to nothing at the distance <paramref name="reach"/>.
		/// </summary>
		public void Create(CPos center, int spread, int reach, int level, ReachedCell[] cells)
		{
			var site = new Site(center, spread, reach, cells);
			Start(site, Math.Min(level, levelMax));
			if (!site.Spent)
				sites.Add(site);
		}

		/// <summary>
		/// Takes a tick off each site's time, which a shot that strengthens it reads, and a step off its level when one
		/// comes. A site is gone once its time is up, even between steps.
		/// </summary>
		public void Tick()
		{
			var spent = false;
			foreach (var site in sites)
			{
				site.TimeLeft--;
				if (site.Spent)
				{
					Give(site, 0);
					spent = true;
					continue;
				}

				if (--site.TicksToStep > 0)
					continue;

				site.TicksToStep = levelDelay;
				Give(site, site.TimeLeft / levelDelay);
			}

			if (spent)
				sites.RemoveAll(IsSpent);
		}

		// A level whose duration is shorter than one step makes no site: it would have no steps to fade in.
		void Start(Site site, int level)
		{
			site.Level = level;
			site.Duration = level * durationMultiple;
			site.Steps = site.Duration / levelDelay;
			site.TimeLeft = site.Steps > 0 ? site.Duration : 0;
			site.TicksToStep = levelDelay;
			Give(site, site.Steps);
		}

		void Give(Site site, int stepsLeft)
		{
			var cells = site.Cells;
			for (var i = 0; i < cells.Length; i++)
			{
				var cell = cells[i];
				var given = stepsLeft > 0
					? (int)((long)cell.Share * site.Level * stepsLeft / ((long)site.Reach * site.Steps))
					: 0;

				var change = given - site.Given[i];
				if (change == 0)
					continue;

				site.Given[i] = given;
				levels.TryGetValue(cell.Cell, out var level);
				level += change;
				if (level == 0)
					levels.Remove(cell.Cell);
				else
					levels[cell.Cell] = level;

				changed(cell.Cell);
			}
		}
	}
}
