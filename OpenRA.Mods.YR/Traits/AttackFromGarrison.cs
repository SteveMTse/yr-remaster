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
using OpenRA.Graphics;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.Common.Traits.Render;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("The soldiers inside this building fire their Armaments from it, one after another",
		"(docs/design/civilian-garrisons.md). The engine's AttackGarrisoned fires them all at once.")]
	public class AttackFromGarrisonInfo : AttackFollowInfo, Requires<CargoInfo>
	{
		[Desc("Where the soldiers fire from, in local coordinates, each from the offset of his place in the garrison.",
			"The places beyond the last offset start again with the first.")]
		public readonly WVec[] PortOffsets = { WVec.Zero };

		[PaletteReference]
		[Desc("Palette of the soldiers' muzzle flashes, which their Garrisoner names.")]
		public readonly string MuzzlePalette = "effect";

		public override object Create(ActorInitializer init) { return new AttackFromGarrison(init.Self, this); }
	}

	public class AttackFromGarrison : AttackFollow, INotifyPassengerEntered, INotifyPassengerExited, IRender
	{
		sealed class Shooter
		{
			public readonly Actor Actor;
			public readonly Armament[] Armaments;
			public readonly IFacing Facing;
			public readonly IPositionable Positionable;
			public readonly GarrisonerInfo Garrisoner;

			public Shooter(Actor actor, string[] armaments)
			{
				Actor = actor;
				Armaments = actor.TraitsImplementing<Armament>().Where(a => armaments.Contains(a.Info.Name)).ToArray();
				Facing = actor.Trait<IFacing>();
				Positionable = actor.Trait<IPositionable>();
				Garrisoner = actor.Info.TraitInfo<GarrisonerInfo>();
			}
		}

		readonly AttackFromGarrisonInfo info;
		readonly GarrisonTurns turns = new();
		readonly List<Shooter> shooters = new();
		readonly List<Armament> armaments = new();
		readonly List<AnimationWithOffset> muzzles = new();
		BodyOrientation orientation;

		/// <summary>Whose turn it is, which the sync check compares across players.</summary>
		[Sync]
		public int NextShooter => turns.Next;

		/// <summary>Ticks until the next shot, which the sync check compares across players.</summary>
		[Sync]
		public int NextShot => turns.Wait;

		public AttackFromGarrison(Actor self, AttackFromGarrisonInfo info)
			: base(self, info)
		{
			this.info = info;
		}

		protected override void Created(Actor self)
		{
			orientation = self.Trait<BodyOrientation>();
			base.Created(self);
		}

		protected override Func<IEnumerable<Armament>> InitializeGetArmaments(Actor self)
		{
			return () => armaments;
		}

		void INotifyPassengerEntered.OnPassengerEntered(Actor self, Actor passenger)
		{
			var shooter = new Shooter(passenger, info.Armaments);
			shooters.Add(shooter);
			armaments.AddRange(shooter.Armaments);
		}

		void INotifyPassengerExited.OnPassengerExited(Actor self, Actor passenger)
		{
			var place = shooters.FindIndex(shooter => shooter.Actor == passenger);
			foreach (var armament in shooters[place].Armaments)
				armaments.Remove(armament);

			shooters.RemoveAt(place);
			turns.Left(place, shooters.Count);
		}

		public override void DoAttack(Actor self, in Target target)
		{
			if (turns.Wait > 0 || !CanAttack(self, target))
				return;

			// One whose weapon can't hurt the target, or is still reloading since it is slower than the others', is
			// passed over.
			for (var i = 0; i < shooters.Count; i++)
				if (Fire(self, (turns.Next + i) % shooters.Count, target))
					return;
		}

		bool Fire(Actor self, int place, in Target target)
		{
			var shooter = shooters[place];
			var offset = orientation.LocalToWorld(info.PortOffsets[place % info.PortOffsets.Length]
				.Rotate(orientation.QuantizeOrientation(self.Orientation)));

			var yaw = (GetTargetPosition(self.CenterPosition, target) - self.CenterPosition).Yaw;
			shooter.Facing.Facing = yaw;
			shooter.Positionable.SetCenterPosition(shooter.Actor, self.CenterPosition + offset);

			foreach (var armament in shooter.Armaments)
			{
				if (!armament.CheckFire(shooter.Actor, facing, target))
					continue;

				// A burst that has ended is full again.
				turns.Fired(place, shooters.Count, armament.FireDelay, armament.Burst == armament.Weapon.Burst);
				if (shooter.Garrisoner.MuzzleImage != null)
					ShowMuzzleFlash(self, shooter.Garrisoner, offset);

				return true;
			}

			return false;
		}

		void ShowMuzzleFlash(Actor self, GarrisonerInfo garrisoner, WVec offset)
		{
			var animation = new Animation(self.World, garrisoner.MuzzleImage);
			var muzzle = new AnimationWithOffset(animation, () => offset, () => false,
				position => RenderUtils.ZOffsetFromCenter(self, position, 1024));

			muzzles.Add(muzzle);
			animation.PlayThen(garrisoner.MuzzleSequence, () => muzzles.Remove(muzzle));
		}

		IEnumerable<IRenderable> IRender.Render(Actor self, WorldRenderer wr)
		{
			if (muzzles.Count == 0)
				yield break;

			var palette = wr.Palette(info.MuzzlePalette);
			foreach (var muzzle in muzzles)
				foreach (var renderable in muzzle.Render(self, palette))
					yield return renderable;
		}

		IEnumerable<Rectangle> IRender.ScreenBounds(Actor self, WorldRenderer wr)
		{
			// Muzzle flashes don't contribute to the building's bounds.
			yield break;
		}

		protected override void Tick(Actor self)
		{
			turns.Tick();
			base.Tick(self);

			// A flash that has played removes itself.
			for (var i = muzzles.Count - 1; i >= 0; i--)
				muzzles[i].Animation.Tick();
		}
	}
}
