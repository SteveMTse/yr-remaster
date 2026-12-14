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
using System.Linq;
using OpenRA.Mods.Common;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.RA2.Traits;
using OpenRA.Mods.YR.Activities;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Launches the actors it spawns as missiles. Each shot of its spawner armament launches one missile aboard, which",
		"flies to where the shot was aimed and fires the shot's weapon there, with the launcher's firepower at the launch.",
		"The spawner armament's weapon has no projectile, so it fires nothing itself; its report sounds as each missile",
		"is launched, before it rests and tilts on the rail. A launched missile leaves the launcher for good. Each place",
		"aboard is rebuilt RespawnTicks after it empties, on its own timer. Its missiles need the BallisticMissile and",
		"BaseSpawnerChild traits.")]
	public class MissileSpawnerParentInfo : BaseSpawnerParentInfo, Requires<BodyOrientationInfo>
	{
		[Desc("Where each missile starts its flight, relative to the launcher's body. The first missile starts from the",
			"first offset, and so on, starting over when there are more missiles than offsets.")]
		public readonly WVec[] LaunchOffsets = { WVec.Zero };

		[GrantedConditionReference]
		[Desc("The condition to grant while at least one missile is aboard, also while the trait is disabled, which leaves",
			"its missiles aboard. An armament that pauses without it must also pause on whatever disables the trait, or it",
			"fires shots that launch nothing.")]
		public readonly string LoadedCondition = null;

		[GrantedConditionReference]
		[Desc("The condition to grant from each launch until the missile leaves the rail, once it has rested and tilted.")]
		public readonly string LaunchingCondition = null;

		public override void RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			base.RulesetLoaded(rules, ai);

			if (Actors.Length == 0)
				throw new YamlException($"{ai.Name} needs at least one missile in {nameof(Actors)}.");

			if (SpawnAllAtOnce)
				throw new YamlException($"{ai.Name} rebuilds each missile on its own timer, so it can't use {nameof(SpawnAllAtOnce)}.");

			foreach (var armament in ai.TraitInfos<ArmamentInfo>())
			{
				if (!ArmamentNames.Contains(armament.Name))
					continue;

				// Its missiles fire its warheads; a projectile would hit the target a second time.
				if (rules.Weapons.TryGetValue(armament.Weapon.ToLowerInvariant(), out var weapon) && weapon.Projectile != null)
					throw new YamlException($"{ai.Name} launches missiles with {armament.Weapon}, which can't have a projectile.");
			}

			// A misspelt name would leave the launcher loading missiles that it never launches.
			ArmamentNamesCheck.Require(ai, ArmamentNames, nameof(ArmamentNames));

			foreach (var name in Actors)
			{
				if (!rules.Actors.TryGetValue(name.ToLowerInvariant(), out var missile))
					throw new YamlException($"{ai.Name} launches {name}, which isn't an actor.");

				if (!missile.HasTraitInfo<BallisticMissileInfo>() || !missile.HasTraitInfo<BaseSpawnerChildInfo>())
					throw new YamlException($"{ai.Name} launches {name}, which needs the BallisticMissile and BaseSpawnerChild traits.");
			}
		}

		public override object Create(ActorInitializer init) { return new MissileSpawnerParent(init, this); }
	}

	public class MissileSpawnerParent : BaseSpawnerParent, INotifyAttack, ITick
	{
		readonly MissileSpawnerParentInfo info;

		// The ticks left until each empty place aboard is rebuilt; 0 while it is loaded.
		readonly int[] rebuildTicks;

		// The world tick in which each place's last launched missile leaves the rail, 0 when none is on it, and the
		// launching condition the place holds until then.
		readonly int[] leavingTicks;
		readonly int[] launchingTokens;

		BodyOrientation body;
		IFirepowerModifier[] firepowerModifiers;
		int[] reloadModifierValues;
		int loadedToken = Actor.InvalidConditionToken;

		// The timers decide when missiles are rebuilt and when the launcher may move again, so a game that went out of
		// step shows here first.
		[Sync]
		public int TimersHash
		{
			get
			{
				var hash = 0;
				for (var i = 0; i < rebuildTicks.Length; i++)
					hash = (hash * 31 + rebuildTicks[i]) * 31 + leavingTicks[i];

				return hash;
			}
		}

		public MissileSpawnerParent(ActorInitializer init, MissileSpawnerParentInfo info)
			: base(init, info)
		{
			this.info = info;
			rebuildTicks = new int[info.Actors.Length];
			leavingTicks = new int[info.Actors.Length];
			launchingTokens = new int[info.Actors.Length];
			for (var i = 0; i < launchingTokens.Length; i++)
				launchingTokens[i] = Actor.InvalidConditionToken;
		}

		protected override void Created(Actor self)
		{
			base.Created(self);
			body = self.Trait<BodyOrientation>();
			firepowerModifiers = self.TraitsImplementing<IFirepowerModifier>().ToArray();
			reloadModifierValues = new int[reloadModifiers.Length];

			var initialCount = Info.InitialActorCount == -1 ? Info.Actors.Length : Info.InitialActorCount;
			for (var i = 0; i < initialCount; i++)
				Replenish(self, ChildEntries[i]);
		}

		public override void Replenish(Actor self, BaseSpawnerChildEntry entry)
		{
			base.Replenish(self, entry);
			SetLoaded(self, true);
		}

		void INotifyAttack.PreparingAttack(Actor self, in Target target, Armament a, Barrel barrel) { }

		void INotifyAttack.Attacking(Actor self, in Target target, Armament a, Barrel barrel)
		{
			if (IsTraitDisabled || target.Type == TargetType.Invalid || !Info.ArmamentNames.Contains(a.Info.Name))
				return;

			var index = FirstLoaded();
			if (index < 0)
				return;

			// A missile in flight is no longer the launcher's: the launcher's death, capture or removal must not reach it,
			// and its place aboard is free for the next one.
			var entry = ChildEntries[index];
			var missile = entry.Actor;
			entry.SpawnerChild.LinkParent(missile, null, null);
			entry.Actor = null;
			entry.SpawnerChild = null;
			SetLoaded(self, FirstLoaded() >= 0);
			StartLaunching(self, index, missile);

			// The engine's armament sounds a weapon's report only as it fires the weapon's projectile, and this weapon
			// has none: the launch is the shot.
			if (a.Weapon.Report != null && a.Weapon.Report.Length > 0)
				Game.Sound.Play(SoundType.World, a.Weapon.Report, self.World, self.CenterPosition);

			var offset = info.LaunchOffsets[index % info.LaunchOffsets.Length];
			var position = self.CenterPosition + body.LocalToWorld(offset.Rotate(body.QuantizeOrientation(self.Orientation)));
			var facing = self.Orientation.Yaw;
			var targetPosition = target.CenterPosition;
			var weapon = a.Weapon;
			var damageModifiers = new int[firepowerModifiers.Length];
			for (var i = 0; i < damageModifiers.Length; i++)
				damageModifiers[i] = firepowerModifiers[i].GetFirepowerModifier();

			// Actors join the world only at the end of a tick. The missile has left the launcher already, so it is launched
			// even if the launcher dies in this tick.
			self.World.AddFrameEndTask(w =>
			{
				missile.Trait<IPositionable>().SetCenterPosition(missile, position);
				missile.Trait<IFacing>().Facing = facing;
				missile.QueueActivity(new BallisticFlight(missile, targetPosition, self, weapon, damageModifiers));
				w.Add(missile);
			});
		}

		void ITick.Tick(Actor self)
		{
			// A disabled spawner must still let its launcher move once the missiles it launched have left the rail.
			TickLaunching(self);

			if (IsTraitDisabled)
				return;

			// A place aboard empties by a launch, but also when an owner change kills the children, so each place notices
			// for itself that it is empty and starts its own timer.
			var loaded = false;
			for (var i = 0; i < ChildEntries.Length; i++)
			{
				var entry = ChildEntries[i];
				if (entry.IsValid)
				{
					// A place filled some other way must not keep an old countdown.
					rebuildTicks[i] = 0;
					loaded = true;
					continue;
				}

				if (Info.NoRegeneration)
					continue;

				if (rebuildTicks[i] == 0)
					rebuildTicks[i] = Math.Max(RebuildDelay(), 1);
				else if (--rebuildTicks[i] == 0)
				{
					Replenish(self, entry);
					loaded = true;
				}
			}

			SetLoaded(self, loaded);
		}

		void StartLaunching(Actor self, int index, Actor missile)
		{
			if (string.IsNullOrEmpty(info.LaunchingCondition))
				return;

			// The missile joins the world at the end of this tick, rests and tilts, and first moves in the tick after.
			// The world ticks every actor's activities before any trait, so the missile has moved by the time this trait
			// frees the place in that tick, and the launcher's own activities, which the condition holds, run on only in
			// the next. A countdown would free it a tick early, or two, depending on whether the launch came among the
			// activities or among the traits.
			var flight = missile.Info.TraitInfo<BallisticMissileInfo>();
			leavingTicks[index] = self.World.WorldTick + flight.RestTicks + flight.TiltTicks + 1;

			// A place launched again before its last missile left keeps its condition, and waits for the new one.
			if (launchingTokens[index] == Actor.InvalidConditionToken)
				launchingTokens[index] = self.GrantCondition(info.LaunchingCondition);
		}

		void TickLaunching(Actor self)
		{
			for (var i = 0; i < leavingTicks.Length; i++)
			{
				if (leavingTicks[i] == 0 || self.World.WorldTick < leavingTicks[i])
					continue;

				leavingTicks[i] = 0;
				launchingTokens[i] = self.RevokeCondition(launchingTokens[i]);
			}
		}

		int RebuildDelay()
		{
			for (var i = 0; i < reloadModifiers.Length; i++)
				reloadModifierValues[i] = reloadModifiers[i].GetReloadModifier();

			return Util.ApplyPercentageModifiers(Info.RespawnTicks, reloadModifierValues);
		}

		void SetLoaded(Actor self, bool loaded)
		{
			if (string.IsNullOrEmpty(info.LoadedCondition))
				return;

			if (loaded && loadedToken == Actor.InvalidConditionToken)
				loadedToken = self.GrantCondition(info.LoadedCondition);
			else if (!loaded && loadedToken != Actor.InvalidConditionToken)
				loadedToken = self.RevokeCondition(loadedToken);
		}

		int FirstLoaded()
		{
			for (var i = 0; i < ChildEntries.Length; i++)
				if (ChildEntries[i].IsValid)
					return i;

			return -1;
		}
	}
}
