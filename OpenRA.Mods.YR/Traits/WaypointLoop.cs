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

using System.Collections.Generic;
using OpenRA.Mods.Common.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	/// <summary>
	/// The cells of the moves an actor was given, the first not queued and the others queued after it, and whether a
	/// click on the first has closed them into a loop (docs/design/original-commands.md).
	/// </summary>
	public sealed class WaypointPath
	{
		readonly List<CPos> cells = new();

		public IReadOnlyList<CPos> Cells => cells;

		public bool IsLoop { get; private set; }

		/// <summary>Takes in a move to the cell: one not queued begins a path, a queued one goes on it.</summary>
		public void Moved(CPos cell, bool queued)
		{
			if (!queued)
				Forget();
			else if (IsLoop)
				return;

			cells.Add(cell);
		}

		/// <summary>Whether a queued click on the cell would close the path into a loop: the path's first cell, with at least one after it.</summary>
		public bool Closes(CPos cell, bool queued)
		{
			return queued && !IsLoop && cells.Count >= 2 && cells[0] == cell;
		}

		public void Close()
		{
			IsLoop = cells.Count >= 2;
		}

		/// <summary>Forgets the path, for an order that isn't a move along it.</summary>
		public void Forget()
		{
			cells.Clear();
			IsLoop = false;
		}
	}

	[Desc("The original's waypoint loops: in waypoint mode, a click on the first cell of an actor's path of queued moves",
		"closes the path, and the actor goes round it until it is given another order.")]
	public class WaypointLoopInfo : TraitInfo, Requires<MobileInfo>
	{
		[Desc("The cursor over the first cell of a path that a click would close.")]
		[CursorReference]
		public readonly string Cursor = "move";

		public override object Create(ActorInitializer init) { return new WaypointLoop(this); }
	}

	public class WaypointLoop : IIssueOrder, IResolveOrder, INotifyIdle, INotifyOwnerChanged, ISync
	{
		public const string OrderName = "LoopWaypoints";

		readonly WaypointLoopInfo info;
		readonly WaypointPath path = new();

		// The loop gives the moves again through the engine's own order, which this trait must not take for a new path.
		bool moving;

		public WaypointLoop(WaypointLoopInfo info)
		{
			this.info = info;
		}

		[Sync]
		public bool IsLooping => path.IsLoop;

		public IReadOnlyList<CPos> Cells => path.Cells;

		IEnumerable<IOrderTargeter> IIssueOrder.Orders
		{
			get { yield return new LoopTargeter(this); }
		}

		Order IIssueOrder.IssueOrder(Actor self, IOrderTargeter order, in Target target, bool queued)
		{
			return order.OrderID == OrderName ? new Order(OrderName, self, target, true) : null;
		}

		void IResolveOrder.ResolveOrder(Actor self, Order order)
		{
			if (moving)
				return;

			if (order.OrderString == OrderName)
				path.Close();
			else if (order.OrderString == "Move")
				path.Moved(self.World.Map.Clamp(self.World.Map.CellContaining(order.Target.CenterPosition)), order.Queued);
			else if (!order.Queued && order.OrderString != "SetUnitStance")
				path.Forget();
		}

		void INotifyIdle.TickIdle(Actor self)
		{
			if (!path.IsLoop)
				return;

			moving = true;
			foreach (var cell in path.Cells)
				self.ResolveOrder(new Order("Move", self, Target.FromCell(self.World, cell), true));

			moving = false;
		}

		void INotifyOwnerChanged.OnOwnerChanged(Actor self, Player oldOwner, Player newOwner)
		{
			path.Forget();
		}

		sealed class LoopTargeter : IOrderTargeter
		{
			readonly WaypointLoop loop;

			public LoopTargeter(WaypointLoop loop)
			{
				this.loop = loop;
			}

			public string OrderID => OrderName;

			// Above the engine's move, which a click on the same cell would give otherwise.
			public int OrderPriority => 5;

			public bool IsQueued => true;

			public bool CanTarget(Actor self, in Target target, ref TargetModifiers modifiers, ref string cursor)
			{
				if (target.Type != TargetType.Terrain)
					return false;

				var cell = self.World.Map.Clamp(self.World.Map.CellContaining(target.CenterPosition));
				if (!loop.path.Closes(cell, modifiers.HasModifier(TargetModifiers.ForceQueue)))
					return false;

				cursor = loop.info.Cursor;
				return true;
			}

			public bool TargetOverridesSelection(Actor self, in Target target, List<Actor> actorsAt, CPos xy, TargetModifiers modifiers)
			{
				return true;
			}
		}
	}
}
