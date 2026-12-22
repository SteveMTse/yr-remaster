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
using OpenRA.Mods.Common.Traits;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	/// <summary>Which of its side's soldiers a crew member is.</summary>
	public enum CrewMember { Crew, Engineer, Technician }

	[Desc("Lets the building's crew out when it is sold or destroyed, as many as its refund pays for at its owner's",
		"side's SurvivorDivisor (D-155). A sale lets them all out, with one engineer at most; a destruction lets out one",
		"for each cell that its chance spares, until they are spent. A building captured once lets out half as many,",
		"and fewer when destroyed.")]
	public sealed class BuildingCrewInfo : TraitInfo, Requires<BuildingInfo>, IRulesetLoaded
	{
		[Desc("The share of the building's value, in percent, that its refund is.")]
		public readonly int RefundPercent = 50;

		[Desc("The chance, in percent, that a crew member of a building never captured is an engineer. A sale lets one",
			"engineer out at most.")]
		public readonly int EngineerChance = 0;

		[Desc("The chance, in percent, that a crew member of an armed building is a technician.")]
		public readonly int ArmedTechnicianChance = 15;

		[Desc("The fewest that a crewed building lets out.")]
		public readonly int MinimumCount = 1;

		[Desc("The most that a building lets out.")]
		public readonly int MaximumCount = 5;

		[Desc("A destroyed building's cell lets a crew member out by a chance of one in this many.")]
		public readonly int SurvivalOdds = 3;

		[Desc("The same, for a building captured once.")]
		public readonly int CapturedSurvivalOdds = 9;

		public override object Create(ActorInitializer init) { return new BuildingCrew(init.Self, this); }

		void IRulesetLoaded<ActorInfo>.RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			Require(ai, nameof(MinimumCount), MinimumCount, 1, int.MaxValue);
			if (MaximumCount < MinimumCount)
				throw new YamlException(
					$"{ai.Name}: BuildingCrew's MaximumCount must be at least its MinimumCount, {MinimumCount}, was {MaximumCount}.");

			Require(ai, nameof(SurvivalOdds), SurvivalOdds, 1, int.MaxValue);
			Require(ai, nameof(CapturedSurvivalOdds), CapturedSurvivalOdds, 1, int.MaxValue);
			Require(ai, nameof(RefundPercent), RefundPercent, 0, 100);
			Require(ai, nameof(EngineerChance), EngineerChance, 0, 100);
			Require(ai, nameof(ArmedTechnicianChance), ArmedTechnicianChance, 0, 100);
		}

		static void Require(ActorInfo ai, string field, int value, int least, int most)
		{
			if (value < least || value > most)
			{
				var range = most == int.MaxValue ? $"at least {least}" : $"from {least} to {most}";
				throw new YamlException($"{ai.Name}: BuildingCrew's {field} must be {range}, was {value}.");
			}
		}
	}

	public sealed class BuildingCrew : INotifySold, INotifyKilled, INotifyCapture
	{
		readonly BuildingCrewInfo info;
		readonly int refund;
		readonly bool armed;

		// The foundation's cells in row-major order of their cell coordinates, Y then X, as the original walks them.
		readonly CPos[] cells;

		// A draw of 0 to 99 from the simulation's shared random, for each chance in turn.
		readonly Func<int> roll;

		bool captured;

		// Set once the crew has left, by a sale or by a death, so that a building sold and killed in one tick, in
		// either order, lets them out once, as Ares marks a sold building crewless.
		bool crewLeft;

		int TechnicianChance => armed ? info.ArmedTechnicianChance : 0;

		public BuildingCrew(Actor self, BuildingCrewInfo info)
		{
			this.info = info;
			var random = self.World.SharedRandom;
			roll = () => random.Next(100);
			refund = self.GetSellValue() * info.RefundPercent / 100;
			armed = self.Info.HasTraitInfo<ArmamentInfo>();
			cells = self.Info.TraitInfo<BuildingInfo>().Tiles(self.Location).OrderBy(c => c.Y).ThenBy(c => c.X).ToArray();
		}

		/// <summary>How many a building lets out: its refund over the divisor, the divisor doubled once captured, within the bounds.</summary>
		public static int Count(int refund, int divisor, bool captured, int minimum, int maximum)
		{
			if (divisor <= 0)
				return 0;

			var count = refund / divisor;
			return (captured ? count / 2 : count).Clamp(minimum, maximum);
		}

		/// <summary>
		/// Which soldier one crew member is. Each chance draws a roll of 0 to 99 only when it can pass, an engineer's
		/// first, as the original draws them. None is an engineer while barred: a captured building's, or a sale's
		/// after its first.
		/// </summary>
		public static CrewMember Choose(bool engineerBarred, int engineerChance, int technicianChance, Func<int> roll)
		{
			if (!engineerBarred && engineerChance > 0 && roll() < engineerChance)
				return CrewMember.Engineer;

			if (technicianChance > 0 && roll() < technicianChance)
				return CrewMember.Technician;

			return CrewMember.Crew;
		}

		void INotifySold.Selling(Actor self) { }

		void INotifySold.Sold(Actor self)
		{
			if (crewLeft)
				return;

			crewLeft = true;
			var side = SideOf(self.Owner);
			if (side == null)
				return;

			var random = self.World.SharedRandom;
			var count = Count(refund, side.SurvivorDivisor, captured, info.MinimumCount, info.MaximumCount);
			var crew = new List<(string, CPos)>(count);
			var standable = new Dictionary<string, List<CPos>>();
			var engineerOut = false;
			for (var i = 0; i < count; i++)
			{
				// A sale lets one engineer out at most: the original draws again for a member that would be a second.
				// Drawing the rest as for a captured building gives the same odds, without the loop.
				var kind = Choose(captured || engineerOut, info.EngineerChance, TechnicianChance, roll);
				engineerOut |= kind == CrewMember.Engineer;

				// A member with no cell of the foundation to stand on, as a naval yard's on the water, is lost, as the
				// original deletes a sold building's survivor that it can't place.
				var member = TypeOf(side, kind);
				if (!standable.TryGetValue(member, out var free))
					standable[member] = free = cells.Where(c => CanStand(self.World, member, c)).ToList();

				if (free.Count > 0)
					crew.Add((member, free.Random(random)));
			}

			LetOut(self, crew);
		}

		void INotifyKilled.Killed(Actor self, AttackInfo e)
		{
			// An erased building is killed out of the world (D-049), and leaves nobody behind.
			if (crewLeft || !self.IsInWorld)
				return;

			crewLeft = true;
			var side = SideOf(self.Owner);
			if (side == null)
				return;

			var random = self.World.SharedRandom;
			var count = Count(refund, side.SurvivorDivisor, captured, info.MinimumCount, info.MaximumCount);
			var odds = captured ? info.CapturedSurvivalOdds : info.SurvivalOdds;
			var crew = new List<(string, CPos)>(count);
			foreach (var cell in cells)
			{
				if (crew.Count == count)
					break;

				if (random.Next(odds) != 0)
					continue;

				// The original's survivor on a cell where it can't stand is lost, and doesn't count.
				var member = TypeOf(side, Choose(captured, info.EngineerChance, TechnicianChance, roll));
				if (CanStand(self.World, member, cell))
					crew.Add((member, cell));
			}

			LetOut(self, crew);
		}

		void INotifyCapture.OnCapture(Actor self, Actor captor, Player oldOwner, Player newOwner, BitSet<CaptureType> captureTypes)
		{
			captured = true;
		}

		// No crew for an owner who has lost or doesn't play, or whose faction belongs to no side with a crew.
		static SideCrewInfo SideOf(Player owner)
		{
			if (owner.NonCombatant || owner.WinState == WinState.Lost)
				return null;

			foreach (var side in owner.PlayerActor.Info.TraitInfos<SideCrewInfo>())
				if (side.Side == owner.Faction.Side)
					return side;

			return null;
		}

		static string TypeOf(SideCrewInfo side, CrewMember kind)
		{
			return kind switch
			{
				CrewMember.Engineer => side.Engineer,
				CrewMember.Technician => side.Technician,
				_ => side.Crew,
			};
		}

		static bool CanStand(World world, string actor, CPos cell)
		{
			var mobile = world.Map.Rules.Actors[actor].TraitInfoOrDefault<MobileInfo>();
			return mobile == null || mobile.CanEnterCell(world, null, cell, SubCell.FullCell, null, BlockedByActor.None);
		}

		static void LetOut(Actor self, List<(string Actor, CPos Cell)> crew)
		{
			if (crew.Count == 0)
				return;

			var owner = self.Owner;
			self.World.AddFrameEndTask(w =>
			{
				foreach (var (actor, cell) in crew)
				{
					var unit = w.CreateActor(true, actor, new TypeDictionary { new OwnerInit(owner), new LocationInit(cell) });

					// Off the building's ruin or its cleared ground, as the engine's EjectOnDeath does for pilots.
					if (unit.Info.HasTraitInfo<IMoveInfo>())
						unit.QueueActivity(false, new Nudge(unit));
				}
			});
		}
	}
}
