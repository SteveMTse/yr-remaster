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
using System.Linq;
using OpenRA.Graphics;
using OpenRA.Mods.Common.Activities;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Graphics;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Shows the owner, its allies and observers the attack orders of enemy units within range: a dashed line from each",
		"unit to the target of each attack order it carries out, in the colour of the unit's owner (D-094). A target a",
		"unit takes up on its own carries no order and draws no line.")]
	public sealed class RevealsAttackOrdersInfo : ConditionalTraitInfo
	{
		[Desc("How far from the actor's centre a unit may stand to have its attack orders shown.")]
		public readonly WDist Range = WDist.FromCells(10);

		[Desc("The width of each line, in pixels.")]
		public readonly int LineWidth = 1;

		[Desc("The width of the mark at each line's target end, in pixels.")]
		public readonly int MarkerWidth = 2;

		[Desc("The length of each dash, and of each gap between two, in pixels.")]
		public readonly int DashLength = 6;

		public override object Create(ActorInitializer init) { return new RevealsAttackOrders(this); }

		public override void RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			if (Range.Length < 0)
				throw new YamlException($"{ai.Name}: RevealsAttackOrders' Range is less than none.");

			if (LineWidth < 1)
				throw new YamlException($"{ai.Name}: RevealsAttackOrders' LineWidth is less than a pixel.");

			if (MarkerWidth < 0)
				throw new YamlException($"{ai.Name}: RevealsAttackOrders' MarkerWidth is less than none.");

			if (DashLength < 1)
				throw new YamlException($"{ai.Name}: RevealsAttackOrders' DashLength is less than a pixel.");

			base.RulesetLoaded(rules, ai);
		}
	}

	public sealed class RevealsAttackOrders : ConditionalTrait<RevealsAttackOrdersInfo>, IRenderAnnotations
	{
		// Only drawing reads these, so they need not agree between computers.
		readonly List<(Actor Attacker, Target Target)> shownOrders = new();
		int shownOrdersTick = -1;

		// The colours each kind of unit's attacks draw their lines in, which its rules fix, so they are looked up once
		// for each kind rather than for each line of each unit.
		readonly Dictionary<ActorInfo, Color[]> attackColors = new();

		public RevealsAttackOrders(RevealsAttackOrdersInfo info)
			: base(info) { }

		/// <summary>
		/// Adds to <paramref name="orders"/> each attack order that an enemy unit of the actor's owner within range carries
		/// out, as the unit and the order's target, while the trait is enabled.
		/// </summary>
		public void CollectOrders(Actor self, List<(Actor Attacker, Target Target)> orders)
		{
			if (IsTraitDisabled)
				return;

			foreach (var unit in self.World.FindActorsInCircle(self.CenterPosition, Info.Range))
			{
				if (unit.IsDead || self.Owner.RelationshipWith(unit.Owner) != PlayerRelationship.Enemy)
					continue;

				// The activities a unit carries out and has queued, as the engine walks them to draw a selected unit's lines.
				for (var activity = unit.CurrentActivity; activity != null; activity = activity.NextActivity)
				{
					// A unit that enters its target, to take it or to plant a charge on it, and a harvester gathering resources
					// may draw their lines in an attack's colour, but carry out no attack.
					if (activity.IsCanceling || activity is Enter or FindAndDeliverResources)
						continue;

					foreach (var node in activity.TargetLineNodes(unit))
						if (node.Target.Type != TargetType.Invalid && IsAttackOrder(AttackColors(unit), node.Color))
							orders.Add((unit, node.Target));
				}
			}
		}

		// Drawn with the annotations, as the engine draws a selected unit's order lines: that pass comes after the shroud
		// and draws in the screen's pixels, which the lines are measured in; the world's pass draws in the world's.
		IEnumerable<IRenderable> IRenderAnnotations.RenderAnnotations(Actor self, WorldRenderer wr)
		{
			if (IsTraitDisabled || !self.Owner.IsAlliedWith(self.World.LocalPlayer))
				yield break;

			// Orders change only as the world ticks, so they are gathered once a tick rather than every frame.
			if (self.World.WorldTick != shownOrdersTick)
			{
				shownOrders.Clear();
				CollectOrders(self, shownOrders);
				shownOrdersTick = self.World.WorldTick;
			}

			foreach (var (attacker, target) in shownOrders)
			{
				// A paused game draws without ticking but still carries out orders, so either unit may have died since the
				// orders were gathered.
				if (attacker.IsDead || target.Type == TargetType.Invalid)
					continue;

				yield return new DashedLineRenderable(attacker.CenterPosition, target.CenterPosition, attacker.Owner.Color,
					Info.LineWidth, Info.MarkerWidth, Info.DashLength);
			}
		}

		Color[] AttackColors(Actor unit)
		{
			if (!attackColors.TryGetValue(unit.Info, out var colors))
			{
				colors = unit.Info.TraitInfos<AttackBaseInfo>().Select(a => a.TargetLineColor).ToArray();
				attackColors.Add(unit.Info, colors);
			}

			return colors;
		}

		// An attack a player orders draws its line in the colour of the unit's attack trait; one the unit takes up on
		// its own draws none, and other orders use colours of their own.
		static bool IsAttackOrder(Color[] attackColors, Color color)
		{
			foreach (var attackColor in attackColors)
				if (attackColor == color)
					return true;

			return false;
		}

		bool IRenderAnnotations.SpatiallyPartitionable => false;
	}
}
