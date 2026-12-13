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
using OpenRA.Activities;
using OpenRA.GameRules;
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Activities
{
	// Carries a missile from where its launcher fired it to the target position, along BallisticArc's arc.
	public class BallisticFlight : Activity
	{
		readonly BallisticMissile ballisticMissile;
		readonly Actor launcher;
		readonly WeaponInfo weapon;
		readonly int[] damageModifiers;

		// Fixed when the launcher fired it, so a missile in flight does not chase anything.
		readonly WPos target;

		WPos source;
		WAngle launchFacing;
		WAngle targetFacing;
		int total;
		int speed;
		int travelled;
		int tick;

		public BallisticFlight(Actor self, WPos target, Actor launcher, WeaponInfo weapon, int[] damageModifiers)
		{
			ballisticMissile = self.Trait<BallisticMissile>();
			this.target = target;
			this.launcher = launcher;
			this.weapon = weapon;
			this.damageModifiers = damageModifiers;

			// A missile in the air cannot be stopped.
			IsInterruptible = false;
		}

		protected override void OnFirstRun(Actor self)
		{
			// The missile does not move while it rests or tilts, so this is one end of its arc.
			source = ballisticMissile.CenterPosition;
			total = Math.Max(1, (target - source).HorizontalLength);

			launchFacing = ballisticMissile.Facing;

			var direction = target - source;

			// A target straight above or below has no yaw to turn to.
			targetFacing = direction.HorizontalLength != 0 ? direction.Yaw : launchFacing;
		}

		public override bool Tick(Actor self)
		{
			var info = ballisticMissile.Info;
			tick++;

			if (tick <= info.RestTicks + info.TiltTicks)
			{
				Aim();
				return false;
			}

			// The tilt stage turns to the target's facing; setting it again here also covers TiltTicks == 0.
			ballisticMissile.Facing = targetFacing;

			speed = Math.Min(info.Speed, speed + info.Acceleration);
			travelled = Math.Min(total, travelled + speed);

			ballisticMissile.SetPosition(self, BallisticArc.Position(source, target, info.LaunchPitch, travelled, total));
			ballisticMissile.Pitch = BallisticArc.Pitch(source, target, info.LaunchPitch, travelled, total);

			if (travelled < total)
				return false;

			// The impact waits for the end of the frame so that the missile's own warheads do not hit it,
			// nor anti-air shoot down a missile that has already hit. Its own warheads would kill it and set
			// off its death weapon; a missile shot down earlier in this tick burst in the air instead, and IsDead
			// covers an actor killed but not yet disposed when the task runs.
			self.World.AddFrameEndTask(w =>
			{
				if (self.IsDead)
					return;

				w.Remove(self);

				var args = new WarheadArgs
				{
					Weapon = weapon,
					DamageModifiers = damageModifiers,
					Source = source,
					SourceActor = FiredBy(self),
					WeaponTarget = Target.FromPos(target),
					ImpactPosition = target,
					ImpactOrientation = ballisticMissile.Orientation,
				};

				weapon.Impact(Target.FromPos(target), args);
				self.Dispose();
			});

			return true;
		}

		// Holds the missile still while it rests, then turns its pitch and facing to the target over TiltTicks ticks.
		void Aim()
		{
			var info = ballisticMissile.Info;

			if (tick <= info.RestTicks)
				return;

			var step = tick - info.RestTicks;

			// WAngle.Lerp takes the short way round.
			ballisticMissile.Pitch = WAngle.Lerp(info.InitialPitch, info.LaunchPitch, step, info.TiltTicks);
			ballisticMissile.Facing = WAngle.Lerp(launchFacing, targetFacing, step, info.TiltTicks);
		}

		// While its launcher lives and still owns the missile, the missile fires through it: the launcher earns the
		// experience for the kills and the victims strike back at it. Otherwise the missile shoots itself.
		Actor FiredBy(Actor self) => !launcher.IsDead && launcher.Owner == self.Owner ? launcher : self;
	}
}
