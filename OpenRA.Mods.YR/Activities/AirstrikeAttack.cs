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

using OpenRA.Activities;
using OpenRA.Mods.Common;
using OpenRA.Mods.Common.Activities;
using OpenRA.Mods.Common.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Activities
{
	// A strike plane's attack on what its caller marked. The plane attacks as a forced attack would, because the
	// designator fired only at what its owner may attack: held to its own rules, it could never fire at a building that
	// isn't an enemy's, and would circle it without end. A forced attack goes on whoever the target comes to belong to,
	// though, and a mark made on an enemy's building was made because it was an enemy's: so the attack ends once the
	// target leaves the relationships the mark was made under, as when the caller's side captures the building before the
	// team arrives, and the plane goes on to what is queued after it.
	public class AirstrikeAttack : Activity
	{
		readonly PlayerRelationship heldRelationships;
		Target target;

		public AirstrikeAttack(in Target target, PlayerRelationship heldRelationships)
		{
			this.target = target;
			this.heldRelationships = heldRelationships;
			ChildHasPriority = false;
		}

		// The relationships a strike holds to: those the designator attacks without force, when the mark was one of
		// those, or else those a forced attack may hit. A target no one owns, such as the ground, needs force.
		public static PlayerRelationship HeldRelationships(PlayerRelationship atMark, ArmamentInfo designator)
		{
			return atMark != PlayerRelationship.None && designator.TargetRelationships.HasRelationship(atMark)
				? designator.TargetRelationships
				: designator.ForceTargetRelationships;
		}

		// The player the target belongs to as a viewer last saw it, or null for a target no one owns.
		public static Player Owner(in Target target)
		{
			return target.Type switch
			{
				TargetType.Actor => target.Actor.Owner,
				TargetType.FrozenActor => target.FrozenActor.Owner,
				_ => null,
			};
		}

		protected override void OnFirstRun(Actor self)
		{
			QueueChild(new FlyAttack(self, AttackSource.AttackMove, target, true, null));
		}

		public override bool Tick(Actor self)
		{
			// Recalculated as FlyAttack recalculates its own copy, so a building replaced by another is followed, and one
			// in the fog is judged by its owner when the plane's side last saw it.
			target = target.Recalculate(self.Owner, out _);
			var owner = Owner(target);
			if (!IsCanceling && owner != null && !heldRelationships.HasRelationship(self.Owner.RelationshipWith(owner)))
				ChildActivity?.Cancel(self);

			return TickChild(self);
		}
	}
}
