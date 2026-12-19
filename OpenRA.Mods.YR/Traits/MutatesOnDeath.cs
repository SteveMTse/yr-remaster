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

using System.Linq;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Effects;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Turns the actor, killed by one of the death types, into another actor for its killer's owner once an animation",
		"has played where it died: the genetic mutator's work (D-091). The new actor stands on the dead one's sub-cell if",
		"it is free, else on another of its cell, else on the nearest cell within range where it may stand.")]
	public sealed class MutatesOnDeathInfo : ConditionalTraitInfo
	{
		[ActorReference]
		[FieldLoader.Require]
		[Desc("The actor that the mutation makes. It must be mobile and share cells, as a soldier does.")]
		public readonly string Actor = null;

		[FieldLoader.Require]
		[Desc("The death types that mutate the actor.")]
		public readonly BitSet<DamageType> DeathTypes = default;

		[FieldLoader.Require]
		[Desc("The image of the mutation's animation.")]
		public readonly string Image = null;

		[SequenceReference(nameof(Image))]
		[Desc("The mutation's animation.")]
		public readonly string Sequence = "idle";

		[PaletteReference(nameof(IsPlayerPalette))]
		[Desc("The animation's palette, which the killer's owner's name completes when IsPlayerPalette is set.")]
		public readonly string Palette = "player";

		[Desc("Whether Palette is a player palette.")]
		public readonly bool IsPlayerPalette = true;

		[Desc("How far from the dead actor's cell, in cells, the new actor may stand when that cell has no free sub-cell.")]
		public readonly int SearchRange = 2;

		/// <summary>The locomotor of the actor the mutation makes, which says where it may stand.</summary>
		public LocomotorInfo ActorLocomotor { get; private set; }

		public override object Create(ActorInitializer init) { return new MutatesOnDeath(this); }

		public override void RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			if (!rules.Actors.TryGetValue(Actor.ToLowerInvariant(), out var actor))
				throw new YamlException($"{ai.Name}: MutatesOnDeath's Actor '{Actor}' is no actor of the rules.");

			var mobile = actor.TraitInfoOrDefault<MobileInfo>();
			if (mobile == null)
				throw new YamlException($"{ai.Name}: MutatesOnDeath's Actor '{Actor}' isn't mobile.");

			// The world holds the locomotors that units name.
			var locomotor = rules.Actors[SystemActors.World].TraitInfos<LocomotorInfo>().FirstOrDefault(l => l.Name == mobile.Locomotor);
			if (locomotor == null)
				throw new YamlException($"{ai.Name}: MutatesOnDeath's Actor '{Actor}' has no locomotor '{mobile.Locomotor}'.");

			if (!locomotor.SharesCell)
				throw new YamlException($"{ai.Name}: MutatesOnDeath's Actor '{Actor}' doesn't share cells.");

			if (SearchRange < 0)
				throw new YamlException($"{ai.Name}: MutatesOnDeath's SearchRange is less than none.");

			ActorLocomotor = locomotor;
			base.RulesetLoaded(rules, ai);
		}
	}

	public sealed class MutatesOnDeath : ConditionalTrait<MutatesOnDeathInfo>, INotifyKilled
	{
		IFacing facing;

		public MutatesOnDeath(MutatesOnDeathInfo info)
			: base(info) { }

		protected override void Created(Actor self)
		{
			facing = self.TraitOrDefault<IFacing>();
			base.Created(self);
		}

		void INotifyKilled.Killed(Actor self, AttackInfo e)
		{
			// A passenger killed with its carrier isn't in the world, and no brute rises where it boarded.
			if (!self.IsInWorld || IsTraitDisabled || e.Attacker == null || !e.Damage.DamageTypes.Overlaps(Info.DeathTypes))
				return;

			// The soldier's cell is the one it stands in or, moving, the one it enters, as the engine's own spawning on
			// death has it. An actor that fills its cell holds no sub-cell of it, so the new soldier takes any free one.
			var cell = self.Location;
			var subCell = SubCell.Any;
			foreach (var (occupiedCell, occupiedSubCell) in self.OccupiesSpace.OccupiedCells())
			{
				if (occupiedCell == cell && occupiedSubCell != SubCell.FullCell)
				{
					subCell = occupiedSubCell;
					break;
				}
			}

			var owner = e.Attacker.Owner;
			var position = self.CenterPosition;
			var victimFacing = facing?.Facing ?? WAngle.Zero;
			self.World.AddFrameEndTask(w => w.Add(new MutationEffect(w, Info, owner, position, cell, subCell, victimFacing)));
		}
	}
}
