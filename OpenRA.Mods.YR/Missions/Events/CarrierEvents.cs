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

using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>An event that something of one house has to bring about, or of any.</summary>
	public abstract class ByHouseEvent : MissionEvent
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.House)]
		[Desc("The house, or Anyone.")]
		public readonly string House = null;

		public override bool IsMet(MissionTrigger trigger, in MissionMoment moment)
		{
			return MissionTriggers.Means(House, moment.SourceOwner);
		}
	}

	[Desc("A unit of the house came onto a cell with the tag, or into a building with it: to garrison it, to capture it or",
		"as a spy.")]
	public sealed class EnteredByEvent : ByHouseEvent
	{
		public override Occurrence ListensTo => Occurrence.Entered;
	}

	[Desc("As EnteredBy, but an aircraft over a cell counts as well.")]
	public sealed class EnteredOrOverflownByEvent : ByHouseEvent
	{
		public override Occurrence ListensTo => Occurrence.Entered | Occurrence.Overflown;
	}

	[Desc("A unit of the house came onto the row of cells that the tagged one lies in.")]
	public sealed class CrossesHorizontalLineEvent : ByHouseEvent
	{
		public override Occurrence ListensTo => Occurrence.RowCrossed;
	}

	[Desc("A unit of the house came onto the column of cells that the tagged one lies in.")]
	public sealed class CrossesVerticalLineEvent : ByHouseEvent
	{
		public override Occurrence ListensTo => Occurrence.ColumnCrossed;
	}

	[Desc("A spy got into a carrier.")]
	public sealed class SpiedOnEvent : MissionEvent
	{
		public override Occurrence ListensTo => Occurrence.SpiedOn;

		public override bool IsMet(MissionTrigger trigger, in MissionMoment moment)
		{
			return true;
		}
	}

	[Desc("The house hit a carrier, or took it over with a controller.")]
	public sealed class AttackedByEvent : ByHouseEvent
	{
		public override Occurrence ListensTo => Occurrence.Attacked | Occurrence.Controlled;
	}

	[Desc("Someone who is no friend of its owner's hit a carrier, or took it over with a controller.")]
	public sealed class AttackedByAnyoneEvent : MissionEvent
	{
		public override Occurrence ListensTo => Occurrence.Attacked | Occurrence.Controlled;

		public override bool IsMet(MissionTrigger trigger, in MissionMoment moment)
		{
			return !moment.SourceOwner.IsAlliedWith(moment.CarrierOwner);
		}
	}

	[Desc("A carrier was damaged, by whatever it was.")]
	public sealed class FirstDamagedEvent : MissionEvent
	{
		public override Occurrence ListensTo => Occurrence.Attacked;

		public override bool IsMet(MissionTrigger trigger, in MissionMoment moment)
		{
			return true;
		}
	}

	/// <summary>A carrier was damaged in a way that counts, and has no more than a share of its health left.</summary>
	public abstract class HealthShareEvent : MissionEvent
	{
		public override Occurrence ListensTo => Occurrence.Attacked;

		/// <summary>The carrier has one in this many of its health points left, or less.</summary>
		protected abstract int OneIn { get; }

		/// <summary>Whether the damage counts, by what did it.</summary>
		protected virtual bool Counts(in MissionMoment moment)
		{
			return true;
		}

		public sealed override bool IsMet(MissionTrigger trigger, in MissionMoment moment)
		{
			return moment.CarrierHP <= moment.CarrierMaxHP / OneIn && Counts(moment);
		}
	}

	[Desc("A carrier was damaged, by whatever it was, and has a quarter of its health left or less.")]
	public sealed class QuarterHealthEvent : HealthShareEvent
	{
		protected override int OneIn => 4;
	}

	/// <summary>
	/// Somebody's fire damaged a carrier. The world's own damage, which a trigger's blast, radiation and a virus's gas do
	/// (D-122), and the carrier's to itself, which burning and a script that sets its health do, are nobody's.
	/// </summary>
	public abstract class HealthInCombatEvent : HealthShareEvent
	{
		protected sealed override bool Counts(in MissionMoment moment)
		{
			// An attack always has its source: the engine names whoever does damage, the world too.
			var source = moment.Source;
			return source != moment.Carrier && source != source.World.WorldActor;
		}
	}

	[Desc("Somebody's fire damaged a carrier, a friend's too, and it has half of its health left or less. The world's own",
		"damage doesn't count, nor the carrier's to itself.")]
	public sealed class HalfHealthInCombatEvent : HealthInCombatEvent
	{
		protected override int OneIn => 2;
	}

	[Desc("As HalfHealthInCombat, with a quarter of its health left or less.")]
	public sealed class QuarterHealthInCombatEvent : HealthInCombatEvent
	{
		protected override int OneIn => 4;
	}

	[Desc("A carrier is lost, however that came about: a sale counts, another side's taking it, and its going into a",
		"building for good, as an engineer does.")]
	public sealed class DestroyedEvent : MissionEvent
	{
		public override Occurrence ListensTo => Occurrence.Destroyed | Occurrence.Taken | Occurrence.UsedUp;

		public override bool IsMet(MissionTrigger trigger, in MissionMoment moment)
		{
			return true;
		}
	}

	[Desc("Someone who is no friend of its owner's killed a carrier.")]
	public sealed class DestroyedByAnyoneEvent : MissionEvent
	{
		public override Occurrence ListensTo => Occurrence.Destroyed;

		public override bool IsMet(MissionTrigger trigger, in MissionMoment moment)
		{
			return moment.SourceOwner != null && !moment.SourceOwner.IsAlliedWith(moment.CarrierOwner);
		}
	}

	[Desc("As Destroyed, but a carrier that goes into a building doesn't count.")]
	public sealed class DestroyedNotInfiltratedEvent : MissionEvent
	{
		public override Occurrence ListensTo => Occurrence.Destroyed | Occurrence.Taken;

		public override bool IsMet(MissionTrigger trigger, in MissionMoment moment)
		{
			return true;
		}
	}

	[Desc("The player discovered a carrier: it stood where they had explored the map by their own means, and nothing",
		"hid it from them.")]
	public sealed class DiscoveredByPlayerEvent : MissionEvent
	{
		public override Occurrence ListensTo => Occurrence.Discovered;

		public override void WatchFromStart(MissionTrigger trigger)
		{
			// Whoever carries the tag may come where the player explored before it came.
			trigger.Mission.Discovery.AwaitCarriers();
		}

		public override bool IsMet(MissionTrigger trigger, in MissionMoment moment)
		{
			return true;
		}
	}

	[Desc("The player selected a carrier.")]
	public sealed class SelectedByPlayerEvent : MissionEvent
	{
		public override Occurrence ListensTo => Occurrence.Selected;

		public override bool IsMet(MissionTrigger trigger, in MissionMoment moment)
		{
			return true;
		}
	}
}
