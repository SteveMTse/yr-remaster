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
using OpenRA.Mods.Common;
using OpenRA.Mods.Common.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("A missile fired from a launcher along an arc. It occupies no cells and is turned by nothing but its flight.")]
	public class BallisticMissileInfo : TraitInfo, IPositionableInfo, IFacingInfo, IRulesetLoaded
	{
		static readonly IReadOnlyDictionary<CPos, SubCell> NoCells = new Dictionary<CPos, SubCell>();

		[Desc("Ticks the missile stays where it was fired from before it tilts towards its launch pitch.")]
		public readonly int RestTicks = 0;

		[Desc("Ticks the missile takes to turn from InitialPitch to LaunchPitch. Zero skips the tilt stage.")]
		public readonly int TiltTicks = 0;

		[Desc("The pitch the missile is held at while it rests aboard its launcher.")]
		public readonly WAngle InitialPitch = WAngle.Zero;

		[Desc("The pitch the missile flies up at once it starts to move: from level up to just short of straight up. The",
			"default is half a right angle, midway between the two.")]
		public readonly WAngle LaunchPitch = new(128);

		[Desc("World units per tick added to the missile's speed over the ground on every tick of its flight.")]
		public readonly int Acceleration = 10;

		[Desc("The missile's top speed over the ground, in world units per tick: the arc's climb and fall come on top",
			"of it.")]
		public readonly int Speed = 300;

		public void RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			if (RestTicks < 0)
				throw new YamlException($"{ai.Name}: RestTicks must not be negative, but was {RestTicks}.");

			if (TiltTicks < 0)
				throw new YamlException($"{ai.Name}: TiltTicks must not be negative, but was {TiltTicks}.");

			if (Acceleration <= 0)
				throw new YamlException($"{ai.Name}: Acceleration must be positive, but was {Acceleration}.");

			if (Speed <= 0)
				throw new YamlException($"{ai.Name}: Speed must be positive, but was {Speed}.");

			// BallisticArc's arc rises from its launch and falls on the target, which no other pitch can do.
			if (LaunchPitch.Angle >= 256)
				throw new YamlException($"{ai.Name}: LaunchPitch must point between level and straight up, but was {LaunchPitch}.");
		}

		public override object Create(ActorInitializer init) => new BallisticMissile(init, this);

		public IReadOnlyDictionary<CPos, SubCell> OccupiedCells(ActorInfo info, CPos location, SubCell subCell = SubCell.Any) =>
			NoCells;

		bool IOccupySpaceInfo.SharesCell => false;

		// A missile is never produced into a cell: its launcher places it where it fires from.
		public bool CanEnterCell(World world, Actor self, CPos cell, SubCell subCell = SubCell.FullCell,
			Actor ignoreActor = null, BlockedByActor check = BlockedByActor.All) => true;

		public WAngle GetInitialFacing() => WAngle.Zero;
	}

	public class BallisticMissile : IPositionable, IFacing, ISync, INotifyCreated, INotifyAddedToWorld,
		INotifyRemovedFromWorld
	{
		static readonly (CPos Cell, SubCell SubCell)[] NoCells = Array.Empty<(CPos, SubCell)>();

		public readonly BallisticMissileInfo Info;

		readonly Actor self;
		INotifyCenterPositionChanged[] notifyCenterPositionChanged;

		[Sync]
		public WPos CenterPosition { get; private set; }

		public CPos TopLeft => self.World.Map.CellContaining(CenterPosition);

		public WAngle Facing
		{
			get => Orientation.Yaw;
			set => Orientation = Orientation.WithYaw(value);
		}

		public WAngle Pitch
		{
			get => Orientation.Pitch;
			set => Orientation = Orientation.WithPitch(value);
		}

		[Sync]
		public WRot Orientation { get; set; }

		// Nothing turns a missile but its flight.
		public WAngle TurnSpeed => WAngle.Zero;

		public BallisticMissile(ActorInitializer init, BallisticMissileInfo info)
		{
			Info = info;
			self = init.Self;

			var centerPositionInit = init.GetOrDefault<CenterPositionInit>();
			var locationInit = init.GetOrDefault<LocationInit>();
			if (locationInit != null || centerPositionInit != null)
			{
				var pos = centerPositionInit?.Value ?? self.World.Map.CenterOfCell(locationInit.Value);
				SetPosition(self, pos);
			}

			var facing = init.GetValue<FacingInit, WAngle>(info.GetInitialFacing());

			// The rest pitch is set here so that even the missile's first frame in the world shows it.
			Orientation = new WRot(WAngle.Zero, info.InitialPitch, facing);
		}

		public (CPos Cell, SubCell SubCell)[] OccupiedCells() => NoCells;

		public bool CanExistInCell(CPos cell) => true;

		public bool IsLeavingCell(CPos location, SubCell subCell = SubCell.Any) => false;

		public bool CanEnterCell(CPos cell, Actor ignoreActor = null, BlockedByActor check = BlockedByActor.All) => true;

		public SubCell GetValidSubCell(SubCell preferred = SubCell.Any) => SubCell.Invalid;

		public SubCell GetAvailableSubCell(CPos location, SubCell preferredSubCell = SubCell.Any,
			Actor ignoreActor = null, BlockedByActor check = BlockedByActor.All) => SubCell.Invalid;

		public void SetPosition(Actor self, CPos cell, SubCell subCell = SubCell.Any) =>
			SetPosition(self, self.World.Map.CenterOfCell(cell) + new WVec(0, 0, CenterPosition.Z));

		public void SetCenterPosition(Actor self, WPos pos) => SetPosition(self, pos);

		public void SetPosition(Actor self, WPos pos)
		{
			CenterPosition = pos;

			if (!self.IsInWorld)
				return;

			self.World.UpdateMaps(self, this);
			foreach (var n in notifyCenterPositionChanged)
				n.CenterPositionChanged(self, 0, 0);
		}

		void INotifyCreated.Created(Actor self)
		{
			notifyCenterPositionChanged = self.TraitsImplementing<INotifyCenterPositionChanged>().ToArray();
		}

		void INotifyAddedToWorld.AddedToWorld(Actor self) => self.World.AddToMaps(self, this);

		void INotifyRemovedFromWorld.RemovedFromWorld(Actor self) => self.World.RemoveFromMaps(self, this);
	}
}
