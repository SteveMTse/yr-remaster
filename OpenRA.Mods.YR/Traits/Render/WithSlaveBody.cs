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

using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.Common.Traits.Render;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits.Render
{
	[Desc("Draws a soldier that harvests: a harvest sequence while it harvests, and a carry sequence in place of the move",
		"sequence while it holds resources.")]
	public class WithSlaveBodyInfo : WithInfantryBodyInfo, Requires<HarvesterInfo>
	{
		[SequenceReference]
		[Desc("Sequence to play while the soldier harvests.")]
		public readonly string HarvestSequence = "harvest";

		[SequenceReference]
		[Desc("Sequence to use in place of the move sequence while the soldier holds resources.")]
		public readonly string CarrySequence = "carry";

		public override object Create(ActorInitializer init) { return new WithSlaveBody(init, this); }
	}

	public class WithSlaveBody : WithInfantryBody, INotifyHarvestAction
	{
		readonly WithSlaveBodyInfo info;
		Harvester harvester;

		public WithSlaveBody(ActorInitializer init, WithSlaveBodyInfo info)
			: base(init, info)
		{
			this.info = info;
		}

		protected override void Created(Actor self)
		{
			base.Created(self);
			harvester = self.Trait<Harvester>();
		}

		protected override string NormalizeInfantrySequence(Actor self, string baseSequence)
		{
			// The base constructor plays the stand animation through this method, before this class's constructor and
			// Created run, so the harvester may not be known yet.
			if (harvester != null && baseSequence == GetDisplayInfo().MoveSequence && !harvester.IsEmpty)
				baseSequence = info.CarrySequence;

			return base.NormalizeInfantrySequence(self, baseSequence);
		}

		void INotifyHarvestAction.Harvested(Actor self, string resourceType)
		{
			// The harvester calls this for every load it takes, so a harvest sequence that is playing plays on.
			var sequence = NormalizeInfantrySequence(self, info.HarvestSequence);
			if (DefaultAnimation.CurrentSequence.Name != sequence)
				DefaultAnimation.PlayThen(sequence, () => PlayStandAnimation(self));
		}

		void INotifyHarvestAction.MovingToResources(Actor self, CPos targetCell) { }

		void INotifyHarvestAction.MovementCancelled(Actor self) { }
	}
}
