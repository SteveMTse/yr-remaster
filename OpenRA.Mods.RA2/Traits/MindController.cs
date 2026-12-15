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
using OpenRA.Mods.Common.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.RA2.Traits
{
	[Desc("This actor can mind control other actors.")]
	public sealed class MindControllerInfo : PausableConditionalTraitInfo, Requires<ArmamentInfo>, Requires<HealthInfo>
	{
		[Desc("Name of the armaments that grant this condition.")]
		public readonly HashSet<string> ArmamentNames = new() { "primary" };

		[Desc("Up to how many units can this unit control?",
			"Use 0 or negative numbers for infinite.")]
		public readonly int Capacity = 1;

		[Desc("If the capacity is reached, discard the oldest mind controlled unit and control the new one",
			"If false, controlling new units is forbidden after capacity is reached.")]
		public readonly bool DiscardOldest = true;

		[Desc("Condition to grant to self when controlling actors. Can stack up by the number of enslaved actors. " +
			"You can use this to forbid firing of the dummy MC weapon. Leave it out if nothing needs the count.")]
		[GrantedConditionReference]
		public readonly string ControllingCondition = null;

		[Desc("The sound played when the unit is mindcontrolled.")]
		public readonly string[] Sounds = Array.Empty<string>();

		public override object Create(ActorInitializer init) { return new MindController(this); }
	}

	public sealed class MindController : PausableConditionalTrait<MindControllerInfo>, INotifyAttack, INotifyKilled, INotifyActorDisposing, INotifyOwnerChanged
	{
		readonly List<Actor> slaves = new();

		readonly Stack<int> controllingTokens = new();

		public IEnumerable<Actor> Slaves => slaves;

		public MindController(MindControllerInfo info)
			: base(info) { }

		void StackControllingCondition(Actor self, string condition)
		{
			if (string.IsNullOrEmpty(condition))
				return;

			controllingTokens.Push(self.GrantCondition(condition));
		}

		void UnstackControllingCondition(Actor self, string condition)
		{
			if (string.IsNullOrEmpty(condition))
				return;

			self.RevokeCondition(controllingTokens.Pop());
		}

		public void UnlinkSlave(Actor self, Actor slave)
		{
			if (slaves.Remove(slave))
				UnstackControllingCondition(self, Info.ControllingCondition);
		}

		void INotifyAttack.PreparingAttack(Actor self, in Target target, Armament a, Barrel barrel) { }

		void INotifyAttack.Attacking(Actor self, in Target target, Armament a, Barrel barrel)
		{
			if (IsTraitDisabled || IsTraitPaused)
				return;

			if (!Info.ArmamentNames.Contains(a.Info.Name))
				return;

			if (target.Actor == null || !target.IsValidFor(self))
				return;

			// A unit freed or taken earlier in the tick keeps its owner until the frame's end, but is already on the side
			// that change gives it (D-063).
			var mindControllable = target.Actor.TraitOrDefault<MindControllable>();
			var side = mindControllable?.PendingOwner ?? target.Actor.Owner;
			if (self.Owner.RelationshipWith(side) == PlayerRelationship.Ally)
				return;

			if (mindControllable == null)
			{
				throw new InvalidOperationException(
					$"`{self.Info.Name}` tried to mindcontrol `{target.Actor.Info.Name}`, but the latter does not have the necessary trait!");
			}

			if (mindControllable.IsTraitDisabled || mindControllable.IsTraitPaused)
				return;

			if (Info.Capacity > 0 && !Info.DiscardOldest && slaves.Count >= Info.Capacity)
				return;

			slaves.Add(target.Actor);
			StackControllingCondition(self, Info.ControllingCondition);
			mindControllable.LinkMaster(target.Actor, self);

			if (Info.Sounds.Length != 0)
				Game.Sound.Play(SoundType.World, Info.Sounds.Random(self.World.SharedRandom), self.CenterPosition);

			if (Info.Capacity > 0 && Info.DiscardOldest && slaves.Count > Info.Capacity)
				slaves[0].Trait<MindControllable>().RevokeMindControl(slaves[0]);
		}

		void ReleaseSlaves(Actor self)
		{
			foreach (var s in slaves)
			{
				if (s.IsDead || s.Disposed)
					continue;

				// A unit that left this controller earlier in the tick stays on the list until the frame's end, and
				// freeing it again would send it from whoever has it now back to its creator.
				var mindControllable = s.Trait<MindControllable>();
				if (mindControllable.Master == self)
					mindControllable.RevokeMindControl(s);
			}

			slaves.Clear();
			while (controllingTokens.Count != 0)
				UnstackControllingCondition(self, Info.ControllingCondition);
		}

		void INotifyKilled.Killed(Actor self, AttackInfo e)
		{
			ReleaseSlaves(self);
		}

		void INotifyActorDisposing.Disposing(Actor self)
		{
			ReleaseSlaves(self);
		}

		// Units held for the old owner would otherwise answer to a master that now fights for another side.
		void INotifyOwnerChanged.OnOwnerChanged(Actor self, Player oldOwner, Player newOwner)
		{
			ReleaseSlaves(self);
		}

		protected override void TraitDisabled(Actor self)
		{
			ReleaseSlaves(self);
		}
	}
}
